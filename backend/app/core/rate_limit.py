"""Lightweight sliding-window rate limiting.

In-memory by default (single process / local dev). Set REDIS_URL to share the
budget across workers in production — the Redis path is used automatically when
the dependency is importable and the URL is reachable.
"""
from __future__ import annotations

import ipaddress
import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status

from app.core.config import settings

_lock = threading.Lock()
_windows: dict[str, deque[float]] = defaultdict(deque)
_redis_client = None
_last_redis_check = 0.0
_REDIS_RETRY_SECONDS = 30.0


def _get_redis():
    global _redis_client, _last_redis_check
    if _redis_client is not None:
        return _redis_client
    now = time.monotonic()
    if _last_redis_check and (now - _last_redis_check) < _REDIS_RETRY_SECONDS:
        return None
    _last_redis_check = now
    if not settings.redis_url or settings.redis_url.startswith("memory"):
        return None
    try:
        import redis

        client = redis.Redis.from_url(settings.redis_url, socket_connect_timeout=1, socket_timeout=1)
        client.ping()
        _redis_client = client
    except Exception:
        _redis_client = None
    return _redis_client


def ping_redis() -> bool:
    """Return True when Redis is configured and responds to PING."""
    global _redis_client
    client = _get_redis()
    if client is None:
        return False
    try:
        return bool(client.ping())
    except Exception:
        _redis_client = None
        return False


def _is_trusted_proxy(host: str, trusted_spec: str) -> bool:
    if not host or not trusted_spec.strip():
        return False
    tokens = [token.strip() for token in trusted_spec.split(",") if token.strip()]
    if "*" in tokens:
        return True
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        return host in tokens
    for token in tokens:
        try:
            if "/" in token:
                if addr in ipaddress.ip_network(token, strict=False):
                    return True
            elif addr == ipaddress.ip_address(token):
                return True
        except ValueError:
            if host == token:
                return True
    return False


def extract_client_ip(request: Request) -> str:
    """Resolve the client IP, honoring X-Forwarded-For only from trusted proxies."""
    peer = request.client.host if request.client else ""
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded and _is_trusted_proxy(peer, settings.trusted_proxies):
        hops = [part.strip() for part in forwarded.split(",") if part.strip()]
        # Walk right-to-left so spoofed leading entries cannot bypass rate limits.
        for hop in reversed(hops):
            if not _is_trusted_proxy(hop, settings.trusted_proxies):
                return hop
        if hops:
            return hops[0]
    return peer or "unknown"


def _client_key(request: Request, bucket: str) -> str:
    return f"rl:{bucket}:{extract_client_ip(request)}"


def check_rate_limit(request: Request, bucket: str, limit: int, window_seconds: int = 60) -> None:
    client = _get_redis()
    key = _client_key(request, bucket)
    now = time.time()
    if client is not None:
        try:
            pipe = client.pipeline()
            pipe.zremrangebyscore(key, 0, now - window_seconds)
            pipe.zadd(key, {f"{now}:{id(request)}": now})
            pipe.zcard(key)
            pipe.expire(key, window_seconds + 1)
            _, _, count, _ = pipe.execute()
            if int(count) > limit:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Rate limit exceeded ({limit}/{window_seconds}s). Try again shortly.",
                )
            return
        except HTTPException:
            raise
        except Exception:
            pass  # fall through to in-memory

    with _lock:
        window = _windows[key]
        while window and window[0] <= now - window_seconds:
            window.popleft()
        if len(window) >= limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Rate limit exceeded ({limit}/{window_seconds}s). Try again shortly.",
            )
        window.append(now)
        if len(_windows) > 5000:
            for k in list(_windows)[:1000]:
                if not _windows[k]:
                    _windows.pop(k, None)


def reset_rate_limits() -> None:
    """Test helper."""
    with _lock:
        _windows.clear()
