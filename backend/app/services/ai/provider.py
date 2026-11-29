"""AI provider abstraction.

Two implementations behind one interface:

* ``LLMProvider``       — OpenAI chat completions + embeddings (used when
                          ``OPENAI_API_KEY`` is configured).
* ``HeuristicProvider`` — deterministic, offline, rule-based extraction. Every
                          result it produces is tagged ``ai_mode="heuristic"``
                          so the UI never presents it as model output.

If the LLM call fails, the provider falls back to heuristics and records that
in the result metadata rather than fabricating success.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Callable

from app.core.config import settings
from app.services.ai.guard import parse_json_loose
from app.services.text import hashing_embedding

logger = logging.getLogger(__name__)


@dataclass
class AIResult:
    data: dict[str, Any]
    mode: str = "heuristic"  # "llm" | "heuristic"
    model: str = ""
    error: str = ""
    meta: dict[str, Any] = field(default_factory=dict)

    @property
    def is_llm(self) -> bool:
        return self.mode == "llm"


# Process-local provider usage counters. They let operators (and the live
# validation harnesses) report how many calls actually reached the provider and
# how often the deterministic fallback was used, instead of guessing.
_ai_stats: dict[str, int] = {
    "chat_attempts": 0,
    "chat_successes": 0,
    "chat_failures": 0,
    "structured_llm": 0,
    "structured_fallback": 0,
    "text_llm": 0,
    "text_fallback": 0,
    "embed_calls": 0,
    "embed_fallback": 0,
    "prompt_tokens": 0,
    "completion_tokens": 0,
}


def ai_call_stats() -> dict[str, int]:
    """Snapshot of provider usage since process start (or last reset)."""
    return dict(_ai_stats)


def reset_ai_call_stats() -> None:
    for key in _ai_stats:
        _ai_stats[key] = 0


class BaseProvider:
    name = "base"

    def structured(
        self,
        system: str,
        user: str,
        fallback: Callable[[], dict[str, Any]],
        temperature: float = 0.2,
    ) -> AIResult:
        raise NotImplementedError

    def text(self, system: str, user: str, temperature: float = 0.6) -> tuple[str, str, str]:
        raise NotImplementedError

    def embed(self, texts: list[str]) -> tuple[list[list[float]], str]:
        raise NotImplementedError


class HeuristicProvider(BaseProvider):
    name = "heuristic"

    def structured(self, system, user, fallback, temperature=0.2) -> AIResult:  # noqa: ARG002
        _ai_stats["structured_fallback"] += 1
        return AIResult(data=fallback(), mode="heuristic", model="heuristic-rules-v1")

    def text(self, system, user, temperature=0.6) -> tuple[str, str, str]:  # noqa: ARG002
        _ai_stats["text_fallback"] += 1
        return "", "heuristic", "heuristic-rules-v1"

    def embed(self, texts: list[str]) -> tuple[list[list[float]], str]:
        _ai_stats["embed_fallback"] += 1
        return [hashing_embedding(t) for t in texts], "heuristic"


class LLMProvider(BaseProvider):
    """Any OpenAI-compatible endpoint (Bynara by default, OpenAI as fallback)."""

    name = "llm"

    def __init__(self) -> None:
        from openai import OpenAI

        self.name = settings.ai_provider
        self.model = settings.ai_model
        kwargs: dict[str, Any] = {"api_key": settings.ai_api_key, "timeout": settings.ai_timeout_seconds}
        if settings.ai_base_url:
            kwargs["base_url"] = settings.ai_base_url
        self._client = OpenAI(**kwargs)

    def _fallback_result(self, fallback, error: str) -> AIResult:
        try:
            data = fallback()
        except Exception as exc:  # pragma: no cover
            logger.exception("heuristic fallback failed: %s", exc)
            data = {}
        return AIResult(data=data, mode="heuristic", model="heuristic-rules-v1", error=error)

    def _chat(self, system: str, user: str, temperature: float, json_mode: bool):
        kwargs: dict[str, Any] = {
            "model": self.model,
            "temperature": temperature,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        _ai_stats["chat_attempts"] += 1
        try:
            resp = self._client.chat.completions.create(**kwargs)
        except Exception:
            _ai_stats["chat_failures"] += 1
            raise
        _ai_stats["chat_successes"] += 1
        usage = getattr(resp, "usage", None)
        if usage is not None:
            _ai_stats["prompt_tokens"] += int(getattr(usage, "prompt_tokens", 0) or 0)
            _ai_stats["completion_tokens"] += int(getattr(usage, "completion_tokens", 0) or 0)
        return resp

    def structured(self, system, user, fallback, temperature=0.2) -> AIResult:
        try:
            try:
                resp = self._chat(system, user, temperature, json_mode=True)
            except Exception as exc:
                # Some OpenAI-compatible gateways reject response_format; retry
                # once without it rather than losing the model entirely.
                text = str(exc).lower()
                if "response_format" in text or "json_object" in text or "unsupported" in text:
                    resp = self._chat(system, user, temperature, json_mode=False)
                else:
                    raise
            content = resp.choices[0].message.content or ""
            data = parse_json_loose(content)
            if not data:
                _ai_stats["structured_fallback"] += 1
                return self._fallback_result(fallback, "model returned no parseable JSON")
            _ai_stats["structured_llm"] += 1
            return AIResult(data=data, mode="llm", model=self.model)
        except Exception as exc:
            logger.warning("LLM structured call failed, using heuristics: %s", exc)
            _ai_stats["structured_fallback"] += 1
            return self._fallback_result(fallback, str(exc)[:400])

    def text(self, system, user, temperature=0.6) -> tuple[str, str, str]:
        try:
            resp = self._chat(system, user, temperature, json_mode=False)
            content = (resp.choices[0].message.content or "").strip()
            if content:
                _ai_stats["text_llm"] += 1
                return content, "llm", self.model
            _ai_stats["text_fallback"] += 1
            return "", "heuristic", "heuristic-rules-v1"
        except Exception as exc:
            logger.warning("LLM text call failed: %s", exc)
            _ai_stats["text_fallback"] += 1
            return "", "heuristic", "heuristic-rules-v1"

    def embed(self, texts: list[str]) -> tuple[list[list[float]], str]:
        if not settings.ai_embeddings_available:
            # Never degrade quietly: say once, and note what to set to fix it.
            global _embedding_warning_emitted
            if not _embedding_warning_emitted:
                logger.warning(
                    "Embeddings: local feature hashing in use (%s). Matching still "
                    "works, but vectors are not model embeddings.",
                    settings.ai_embeddings_mode,
                )
                _embedding_warning_emitted = True
            _ai_stats["embed_fallback"] += 1
            return [hashing_embedding(t) for t in texts], "heuristic"
        try:
            out: list[list[float]] = []
            batch = 64
            for i in range(0, len(texts), batch):
                chunk = [t[:8000] if t else " " for t in texts[i : i + batch]]
                resp = self._client.embeddings.create(model=settings.ai_embedding_model, input=chunk)
                _ai_stats["embed_calls"] += 1
                out.extend([list(d.embedding) for d in resp.data])
            return out, "llm"
        except Exception as exc:
            logger.warning("Embedding call failed, using local hashing embeddings: %s", exc)
            _ai_stats["embed_fallback"] += 1
            return [hashing_embedding(t) for t in texts], "heuristic"


_provider: BaseProvider | None = None
_embedding_warning_emitted = False


def get_provider() -> BaseProvider:
    global _provider
    if _provider is not None:
        return _provider
    if settings.llm_configured:
        try:
            _provider = LLMProvider()
            logger.info("AI provider: %s (%s) via %s", settings.ai_provider, settings.ai_model, settings.ai_base_url or "default endpoint")
            logger.info("Embeddings: %s", settings.ai_embeddings_mode)
            return _provider
        except Exception as exc:  # pragma: no cover
            logger.error("Failed to initialise %s provider: %s", settings.ai_provider, exc)
    if not settings.allow_heuristic_ai_fallback:
        raise RuntimeError("No AI provider configured and heuristic fallback is disabled")
    _provider = HeuristicProvider()
    logger.info("AI provider: deterministic heuristics (no BYNARA_API_KEY or OPENAI_API_KEY configured)")
    return _provider


def reset_provider() -> None:
    global _provider
    _provider = None


def ai_mode() -> str:
    return "llm" if settings.llm_configured else "heuristic"


def embed_texts(texts: list[str]) -> tuple[list[list[float]], str]:
    if not texts:
        return [], ai_mode()
    return get_provider().embed(texts)


def embed_text(text: str) -> tuple[list[float] | None, str]:
    vecs, mode = embed_texts([text or " "])
    return (vecs[0] if vecs else None), mode
