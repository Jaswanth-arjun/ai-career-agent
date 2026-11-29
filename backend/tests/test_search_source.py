"""Search connector: job ads and articles are not startups."""
from __future__ import annotations

from app.services.discovery import sources


def test_search_results_skip_job_pages_and_articles(monkeypatch):
    payload = {
        "web": {
            "results": [
                {
                    "title": "Full-Stack Software Engineering Intern",
                    "url": "https://www.fluix.ai/careers/software-engineering-intern",
                    "description": "Join our team",
                },
                {
                    "title": "Top AI Startup Internships 2027",
                    "url": "https://simplify.jobs/l/top-internships",
                    "description": "A list",
                },
                {
                    "title": "Cortea AI",
                    "url": "https://cortea.ai",
                    "description": "AI agents for manufacturers",
                },
            ]
        }
    }
    monkeypatch.setattr(sources, "http_get_json", lambda *a, **k: payload)
    monkeypatch.setattr(sources.settings, "brave_search_api_key", "test-key", raising=False)

    result = sources.fetch_search_api(limit=5)

    assert [c.name for c in result.companies] == ["Cortea AI"]
    assert result.companies[0].website == "https://cortea.ai"
