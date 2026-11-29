"""Application configuration.

All settings are environment-driven. Nothing secret is ever sent to the client;
the frontend only ever sees boolean "configured" flags computed from these values.
"""
from __future__ import annotations

import os
import secrets
from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]  # backend/
REPO_DIR = BASE_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(REPO_DIR / ".env"), str(BASE_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # ---------- App ----------
    app_name: str = "AI Career Agent"
    environment: str = "development"
    debug: bool = True
    api_prefix: str = "/api"
    frontend_url: str = "http://localhost:5173"
    backend_url: str = "http://localhost:8000"
    secret_key: str = Field(default_factory=lambda: secrets.token_urlsafe(48))
    access_token_expire_minutes: int = 60 * 24 * 7
    cookie_secure: bool = False

    # ---------- Database ----------
    database_url: str = f"sqlite:///{(BASE_DIR / 'data' / 'career_agent.db').as_posix()}"
    db_echo: bool = False

    # ---------- Redis / Celery ----------
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = ""
    celery_result_backend: str = ""
    celery_task_always_eager: bool = False
    daily_scan_hour: int = 8
    daily_scan_minute: int = 0
    scheduler_timezone: str = "Asia/Kolkata"

    # ---------- Security ----------
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    trusted_proxies: str = "127.0.0.1,::1,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16"
    rate_limit_auth_per_minute: int = 10
    rate_limit_api_per_minute: int = 240
    max_upload_mb: int = 10
    encryption_key: str = ""

    # ---------- AI ----------
    openai_api_key: str = ""
    openai_base_url: str = ""
    openai_model: str = "gpt-4o-mini"
    openai_embedding_model: str = "text-embedding-3-small"
    # Bynara (coarena.ai) speaks the OpenAI chat-completions API. When
    # BYNARA_API_KEY is present it is used *instead of* OpenAI.
    bynara_api_key: str = ""
    bynara_base_url: str = "https://coarena.ai/api/v1"
    bynara_model: str = "gpt-6-luna"
    # Bynara serves chat + optional embeddings. Leave empty to use local
    # feature-hashing vectors (reported as such, never silently).
    bynara_embedding_model: str = ""
    embedding_dim: int = 1536
    ai_timeout_seconds: int = 60
    allow_heuristic_ai_fallback: bool = True

    # ---------- GitHub ----------
    github_client_id: str = ""
    github_client_secret: str = ""
    github_redirect_uri: str = "http://localhost:8000/api/github/callback"
    github_api_token: str = ""  # optional PAT for unauthenticated discovery enrichment

    # ---------- Gmail ----------
    google_client_id: str = ""
    google_client_secret: str = ""
    gmail_redirect_uri: str = "http://localhost:8000/api/gmail/callback"
    # gmail.compose permits both creating Gmail drafts and sending messages.
    gmail_send_scope: str = "https://www.googleapis.com/auth/gmail.compose"
    gmail_read_scope: str = "https://www.googleapis.com/auth/gmail.readonly"
    # Local-only: records sends without contacting Google. Disabled by default and
    # every simulated send is tagged so it can never be mistaken for a real one.
    gmail_simulation: bool = False

    # ---------- Discovery sources ----------
    enable_live_discovery: bool = True
    discovery_user_agent: str = "AI-Career-Agent/1.0 (+https://github.com/ai-career-agent)"
    http_timeout_seconds: int = 25
    # Public, credential-free job board tokens. Extend via .env (comma separated).
    # Defaults are tokens that returned live listings during development; boards
    # move between ATS providers, so failed tokens are reported rather than hidden.
    greenhouse_boards: str = "stripe,vercel,figma,airtable,ramp"
    lever_companies: str = "leverdemo"
    ashby_orgs: str = "ramp,openai,linear,posthog"
    enable_source_greenhouse: bool = True
    enable_source_lever: bool = True
    enable_source_ashby: bool = True
    enable_source_hn_hiring: bool = True
    enable_source_remotive: bool = True
    enable_source_arbeitnow: bool = True
    enable_source_yc_directory: bool = False
    # Product Hunt: public Atom feed works without a token. A developer token
    # enables the official GraphQL API instead.
    enable_source_product_hunt: bool = True
    product_hunt_token: str = ""
    product_hunt_feed_url: str = "https://www.producthunt.com/feed"
    # TechCrunch RSS is used only for funding/launch signals, never as proof of hiring.
    enable_source_techcrunch: bool = True
    techcrunch_feed_url: str = "https://techcrunch.com/feed/"
    # GitHub public search discovers organizations that publish startup projects.
    enable_source_github: bool = True
    github_discovery_query: str = "topic:startup stars:>=50"
    # Brave Search API is opt-in; without a key the source reports "not configured".
    enable_source_search_api: bool = True
    brave_search_api_key: str = ""
    search_api_query: str = "AI startup careers software engineering intern"
    # YC directory public Algolia index (published in ycombinator.com front-end).
    # Algolia keys rotate; set a current key and enable the source to use it.
    yc_algolia_app_id: str = "45BWZJ1SGC"
    yc_algolia_api_key: str = ""
    yc_algolia_index: str = "YCCompany_production"
    startup_cache_hours: int = 18
    job_recheck_hours: int = 12
    # Wall-clock budget for the synchronous public-GitHub import during onboarding.
    github_public_sync_seconds: int = 20
    # Embeddings use the pgvector `vector` type when the extension is installed;
    # set false on PostgreSQL servers without it (embeddings become JSONB).
    pgvector_enabled: bool = True

    # ---------- Matching ----------
    match_weights_job: str = "skills=0.25,projects=0.20,experience=0.20,role=0.15,semantic=0.10,location=0.10"
    match_weights_fit: str = "skills=0.25,projects=0.25,product=0.20,contribution=0.15,experience=0.10,location=0.05"
    max_daily_emails: int = 20
    min_email_match_score: int = 55

    @field_validator("database_url")
    @classmethod
    def _normalize_db_url(cls, v: str) -> str:
        if v.startswith("postgres://"):
            return v.replace("postgres://", "postgresql+psycopg://", 1)
        if v.startswith("postgresql://"):
            return v.replace("postgresql://", "postgresql+psycopg://", 1)
        return v

    # ---------- Derived helpers ----------
    @property
    def is_postgres(self) -> bool:
        return self.database_url.startswith("postgresql")

    @property
    def is_production(self) -> bool:
        return self.environment.lower() in {"production", "prod"}

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def broker_url(self) -> str:
        return self.celery_broker_url or self.redis_url

    @property
    def result_backend(self) -> str:
        return self.celery_result_backend or self.redis_url

    @property
    def greenhouse_board_list(self) -> list[str]:
        return [b.strip() for b in self.greenhouse_boards.split(",") if b.strip()]

    @property
    def lever_company_list(self) -> list[str]:
        return [c.strip() for c in self.lever_companies.split(",") if c.strip()]

    @property
    def ashby_org_list(self) -> list[str]:
        return [c.strip() for c in self.ashby_orgs.split(",") if c.strip()]

    @property
    def ai_provider(self) -> str:
        """Which LLM backend is active: bynara, openai, or heuristic."""
        if self.bynara_api_key:
            return "bynara"
        if self.openai_api_key:
            return "openai"
        return "heuristic"

    @property
    def ai_api_key(self) -> str:
        return self.bynara_api_key or self.openai_api_key

    @property
    def ai_base_url(self) -> str:
        return self.bynara_base_url if self.bynara_api_key else self.openai_base_url

    @property
    def ai_model(self) -> str:
        return self.bynara_model if self.bynara_api_key else self.openai_model

    @property
    def ai_embedding_model(self) -> str:
        """Embedding model for the active provider ('' means none configured)."""
        if self.bynara_api_key:
            return self.bynara_embedding_model
        return self.openai_embedding_model

    @property
    def ai_embeddings_available(self) -> bool:
        """True only when remote embeddings are actually configured."""
        return bool(self.ai_api_key) and bool(self.ai_embedding_model)

    @property
    def ai_embeddings_mode(self) -> str:
        """Human-readable embedding mode, surfaced in status endpoints."""
        if self.ai_embeddings_available:
            return f"remote:{self.ai_embedding_model}"
        if self.bynara_api_key:
            return "local-hash (set BYNARA_EMBEDDING_MODEL for remote embeddings)"
        return "local-hash"

    @property
    def llm_configured(self) -> bool:
        return bool(self.ai_api_key)

    @property
    def github_oauth_configured(self) -> bool:
        return bool(self.github_client_id and self.github_client_secret)

    @property
    def gmail_oauth_configured(self) -> bool:
        return bool(self.google_client_id and self.google_client_secret)

    @property
    def fernet_key(self) -> bytes:
        """Deterministic Fernet key derived from SECRET_KEY (or explicit key)."""
        import base64
        import hashlib

        raw = self.encryption_key or self.secret_key
        digest = hashlib.sha256(raw.encode("utf-8")).digest()
        return base64.urlsafe_b64encode(digest)

    def parse_weights(self, raw: str) -> dict[str, float]:
        out: dict[str, float] = {}
        for part in raw.split(","):
            if "=" in part:
                k, v = part.split("=", 1)
                try:
                    out[k.strip()] = float(v)
                except ValueError:
                    continue
        total = sum(out.values()) or 1.0
        return {k: round(v / total, 4) for k, v in out.items()}

    def production_issues(self) -> list[str]:
        """Return reasons production configuration is unsafe. Empty means valid."""
        if not self.is_production:
            return []
        issues: list[str] = []
        if not self.database_url.startswith(("postgresql", "postgres")):
            issues.append(
                "DATABASE_URL must be PostgreSQL in production; SQLite is a local-development fallback only."
            )
        if not self.broker_url.startswith(("redis://", "rediss://")):
            issues.append(
                "CELERY_BROKER_URL/REDIS_URL must point at Redis in production; "
                "the filesystem broker and thread fallback are local-only."
            )
        if not self.secret_key or len(self.secret_key) < 32:
            issues.append("SECRET_KEY must be set to a strong value of at least 32 characters.")
        if not self.cookie_secure:
            issues.append("COOKIE_SECURE must be true in production.")
        if self.debug:
            issues.append("DEBUG must be false in production.")
        return issues

    def enforce_production_requirements(self) -> None:
        issues = self.production_issues()
        if issues:
            raise RuntimeError("Invalid production configuration:\n- " + "\n- ".join(issues))


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    if s.environment == "development" and not os.getenv("SECRET_KEY"):
        # Stable dev key so restarts do not invalidate sessions during local work.
        dev_key_file = BASE_DIR / "data" / ".dev_secret"
        dev_key_file.parent.mkdir(parents=True, exist_ok=True)
        if dev_key_file.exists():
            s.secret_key = dev_key_file.read_text(encoding="utf-8").strip()
        else:
            s.secret_key = secrets.token_urlsafe(48)
            dev_key_file.write_text(s.secret_key, encoding="utf-8")
    return s


settings = get_settings()
