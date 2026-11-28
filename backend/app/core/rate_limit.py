"""Lightweight sliding-window rate limiting.

In-memory by default (single process / local dev). Set REDIS_URL to share the
budget across workers in production — the Redis path is used automatically when
the dependency is importable and the URL is reachable.
"""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status

from app.core.config import settings

_lock = threading.Lock()
_windows: dict[str, deque[float]] = defaultdict(deque)
_redis_client = None
_redis_checked = False


def _get_redis():
    global _redis_client, _redis_checked
    if _redis_checked:
        return _redis_client
    _redis_checked = True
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


def _client_key(request: Request, bucket: str) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    ip = forwarded.split(",")[0].strip() if forwarded else (request.client.host if request.client else "unknown")
    return f"rl:{bucket}:{ip}"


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
