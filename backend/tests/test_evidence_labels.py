"""Evidence labelling: a listing page is not the company's website."""
from __future__ import annotations

from app.core.config import settings
from app.services.research import _is_listing_domain


def test_aggregator_domains_are_listing_pages():
    for domain in [
        "arbeitnow.com",
        "www.arbeitnow.com",
        "remotive.com",
        "www.producthunt.com",
        "www.ycombinator.com",
        "techcrunch.com",
        "workatastartup.com",
    ]:
        assert _is_listing_domain(domain) is True, domain


def test_real_company_domains_are_not_listing_pages():
    for domain in ["stripe.com", "cortexrobot.ai", "munito.ai", "remindkro.in"]:
        assert _is_listing_domain(domain) is False, domain


def test_bynara_embeddings_are_reported_not_silent(monkeypatch):
    monkeypatch.setattr(settings, "bynara_api_key", "k", raising=False)
    monkeypatch.setattr(settings, "openai_api_key", "", raising=False)

    monkeypatch.setattr(settings, "bynara_embedding_model", "", raising=False)
    assert settings.ai_embeddings_available is False
    assert "BYNARA_EMBEDDING_MODEL" in settings.ai_embeddings_mode

    monkeypatch.setattr(settings, "bynara_embedding_model", "text-embedding-3-small", raising=False)
    assert settings.ai_embeddings_available is True
    assert settings.ai_embeddings_mode == "remote:text-embedding-3-small"
