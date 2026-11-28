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
        return AIResult(data=fallback(), mode="heuristic", model="heuristic-rules-v1")

    def text(self, system, user, temperature=0.6) -> tuple[str, str, str]:  # noqa: ARG002
        return "", "heuristic", "heuristic-rules-v1"

    def embed(self, texts: list[str]) -> tuple[list[list[float]], str]:
        return [hashing_embedding(t) for t in texts], "heuristic"


class LLMProvider(BaseProvider):
    name = "openai"

    def __init__(self) -> None:
        from openai import OpenAI

        kwargs: dict[str, Any] = {"api_key": settings.openai_api_key, "timeout": settings.ai_timeout_seconds}
        if settings.openai_base_url:
            kwargs["base_url"] = settings.openai_base_url
        self._client = OpenAI(**kwargs)

    def _fallback_result(self, fallback, error: str) -> AIResult:
        try:
            data = fallback()
        except Exception as exc:  # pragma: no cover
            logger.exception("heuristic fallback failed: %s", exc)
            data = {}
        return AIResult(data=data, mode="heuristic", model="heuristic-rules-v1", error=error)

    def structured(self, system, user, fallback, temperature=0.2) -> AIResult:
        try:
            resp = self._client.chat.completions.create(
                model=settings.openai_model,
                temperature=temperature,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            )
            content = resp.choices[0].message.content or ""
            data = parse_json_loose(content)
            if not data:
                return self._fallback_result(fallback, "model returned no parseable JSON")
            return AIResult(data=data, mode="llm", model=settings.openai_model)
        except Exception as exc:
            logger.warning("LLM structured call failed, using heuristics: %s", exc)
            return self._fallback_result(fallback, str(exc)[:400])

    def text(self, system, user, temperature=0.6) -> tuple[str, str, str]:
        try:
            resp = self._client.chat.completions.create(
                model=settings.openai_model,
                temperature=temperature,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            )
            content = (resp.choices[0].message.content or "").strip()
            if content:
                return content, "llm", settings.openai_model
            return "", "heuristic", "heuristic-rules-v1"
        except Exception as exc:
            logger.warning("LLM text call failed: %s", exc)
            return "", "heuristic", "heuristic-rules-v1"

    def embed(self, texts: list[str]) -> tuple[list[list[float]], str]:
        try:
            out: list[list[float]] = []
            batch = 64
            for i in range(0, len(texts), batch):
                chunk = [t[:8000] if t else " " for t in texts[i : i + batch]]
                resp = self._client.embeddings.create(model=settings.openai_embedding_model, input=chunk)
                out.extend([list(d.embedding) for d in resp.data])
            return out, "llm"
        except Exception as exc:
            logger.warning("Embedding call failed, using local hashing embeddings: %s", exc)
            return [hashing_embedding(t) for t in texts], "heuristic"


_provider: BaseProvider | None = None


def get_provider() -> BaseProvider:
    global _provider
    if _provider is not None:
        return _provider
    if settings.llm_configured:
        try:
            _provider = LLMProvider()
            logger.info("AI provider: OpenAI (%s)", settings.openai_model)
            return _provider
        except Exception as exc:  # pragma: no cover
            logger.error("Failed to initialise OpenAI provider: %s", exc)
    if not settings.allow_heuristic_ai_fallback:
        raise RuntimeError("No AI provider configured and heuristic fallback is disabled")
    _provider = HeuristicProvider()
    logger.info("AI provider: deterministic heuristics (no OPENAI_API_KEY configured)")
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
