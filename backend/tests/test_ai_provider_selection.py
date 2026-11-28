"""Provider selection: Bynara first, OpenAI second, heuristics last."""
from __future__ import annotations

import pytest

from app.core.config import settings


@pytest.fixture
def keys(monkeypatch):
    def _set(bynara: str, openai: str):
        monkeypatch.setattr(settings, "bynara_api_key", bynara, raising=False)
        monkeypatch.setattr(settings, "openai_api_key", openai, raising=False)
        return settings

    return _set


def test_bynara_wins_when_both_keys_present(keys):
    cfg = keys("bynara-key", "openai-key")
    assert cfg.ai_provider == "bynara"
    assert cfg.ai_api_key == "bynara-key"
    assert cfg.ai_base_url == cfg.bynara_base_url == "https://coarena.ai/api/v1"
    assert cfg.ai_model == cfg.bynara_model == "gpt-6-luna"
    assert cfg.llm_configured is True


def test_openai_used_when_only_openai_key(keys):
    cfg = keys("", "openai-key")
    assert cfg.ai_provider == "openai"
    assert cfg.ai_model == cfg.openai_model
    assert cfg.ai_embeddings_available is True


def test_no_keys_means_heuristics(keys):
    cfg = keys("", "")
    assert cfg.ai_provider == "heuristic"
    assert cfg.llm_configured is False


def test_bynara_keeps_embeddings_local(keys):
    cfg = keys("bynara-key", "")
    assert cfg.ai_embeddings_available is False


def test_bynara_embedding_falls_back_to_hashing(monkeypatch):
    """The active provider serves chat only, so vectors must not call OpenAI."""
    from app.services.ai import provider as provider_module

    monkeypatch.setattr(settings, "bynara_api_key", "bynara-key", raising=False)
    monkeypatch.setattr(settings, "openai_api_key", "", raising=False)
    # A client that would blow up if the embeddings route were called.
    fake = provider_module.LLMProvider.__new__(provider_module.LLMProvider)
    fake.model = settings.ai_model
    fake.name = "bynara"
    vectors, mode = fake.embed(["hello world"])
    assert mode == "heuristic"
    assert len(vectors) == 1 and len(vectors[0]) == settings.embedding_dim
