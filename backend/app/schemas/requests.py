"""Request schemas. Response shapes live in app/services/serializers.py."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, EmailStr, Field, field_validator


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=200)

    @field_validator("password")
    @classmethod
    def _password_strength(cls, v: str) -> str:
        if v.isdigit() or v.isalpha():
            raise ValueError("Password must mix letters and numbers")
        return v


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class ProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, max_length=200)
    headline: str | None = Field(default=None, max_length=400)
    summary: str | None = Field(default=None, max_length=4000)
    about: str | None = Field(default=None, max_length=8000)
    location: str | None = Field(default=None, max_length=200)
    country: str | None = Field(default=None, max_length=120)
    linkedin_url: str | None = Field(default=None, max_length=500)
    portfolio_url: str | None = Field(default=None, max_length=500)
    public_email: str | None = Field(default=None, max_length=320)
    phone: str | None = Field(default=None, max_length=60)
    graduation_year: int | None = Field(default=None, ge=1980, le=2040)
    years_experience: float | None = Field(default=None, ge=0, le=60)
    seniority: str | None = Field(default=None, max_length=60)
    career_goal: str | None = Field(default=None, max_length=2000)
    availability: str | None = Field(default=None, max_length=120)
    preferred_roles: list[str] | None = None
    preferred_locations: list[str] | None = None
    employment_types: list[str] | None = None
    professional_interests: list[str] | None = None
    languages: list[str] | None = None
    achievements: list[str] | None = None


class LinkedInRequest(BaseModel):
    linkedin_url: str = Field(min_length=8, max_length=500)


class LinkedInScanRequest(BaseModel):
    linkedin_url: str | None = Field(default=None, max_length=500)
    # LinkedIn's session cookie value (li_at). Stored encrypted, never returned.
    session_cookie: str | None = Field(default=None, max_length=4000)


class LinkedInTextRequest(BaseModel):
    text: str = Field(min_length=20, max_length=200_000)
    linkedin_url: str | None = Field(default=None, max_length=500)


class ManualProfileRequest(BaseModel):
    full_name: str = Field(min_length=1, max_length=200)
    headline: str = Field(default="", max_length=400)
    email: str = Field(default="", max_length=320)
    phone: str = Field(default="", max_length=60)
    location: str = Field(default="", max_length=200)
    summary: str = Field(default="", max_length=4000)
    linkedin_url: str = Field(default="", max_length=500)
    github_url: str = Field(default="", max_length=500)
    portfolio_url: str = Field(default="", max_length=500)
    graduation_year: int | None = Field(default=None, ge=1980, le=2040)
    years_experience: float = Field(default=0, ge=0, le=60)
    skills: list[str] = Field(default_factory=list)
    preferred_roles: list[str] = Field(default_factory=list)
    preferred_locations: list[str] = Field(default_factory=list)
    employment_types: list[str] = Field(default_factory=list)
    professional_interests: list[str] = Field(default_factory=list)
    education: list[dict[str, Any]] = Field(default_factory=list)
    experiences: list[dict[str, Any]] = Field(default_factory=list)
    projects: list[dict[str, Any]] = Field(default_factory=list)


class PreferencesRequest(BaseModel):
    preferred_roles: list[str] = Field(default_factory=list, max_length=20)
    preferred_locations: list[str] = Field(default_factory=list, max_length=20)
    employment_types: list[str] = Field(default_factory=list, max_length=10)
    min_match_score: int = Field(default=50, ge=0, le=100)
    remote_only: bool = False
    career_goal: str | None = Field(default=None, max_length=2000)


class SkillInput(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    category: str = Field(default="general", max_length=60)
    proficiency: str = Field(default="working", max_length=30)


class SkillsReplaceRequest(BaseModel):
    skills: list[SkillInput] = Field(default_factory=list, max_length=200)


class EmailGenerateRequest(BaseModel):
    startup_id: str
    founder_id: str | None = None
    job_id: str | None = None
    mode: Literal["job_opening", "founder_outreach"] | None = None
    regenerate: bool = False


class EmailUpdateRequest(BaseModel):
    subject: str | None = Field(default=None, max_length=400)
    body: str | None = Field(default=None, max_length=20000)
    recipient_email: str | None = Field(default=None, max_length=320)


class BatchApproveRequest(BaseModel):
    draft_ids: list[str] = Field(min_length=1, max_length=50)


class SettingsUpdate(BaseModel):
    discovery_frequency: Literal["daily", "weekly", "manual"] | None = None
    min_match_score: int | None = Field(default=None, ge=0, le=100)
    preferred_locations: list[str] | None = None
    preferred_roles: list[str] | None = None
    employment_types: list[str] | None = None
    remote_only: bool | None = None
    notify_high_match: bool | None = None
    notify_new_jobs: bool | None = None
    notify_email_ready: bool | None = None
    notify_replies: bool | None = None
    notify_email_channel: bool | None = None
    auto_generate_emails: bool | None = None
    auto_send_outreach: bool | None = None
    auto_generate_min_score: int | None = Field(default=None, ge=0, le=100)
    email_signature: str | None = Field(default=None, max_length=1000)
    timezone: str | None = Field(default=None, max_length=64)
    daily_scan_hour: int | None = Field(default=None, ge=0, le=23)
    daily_email_limit: int | None = Field(default=None, ge=1, le=100)
    llm_temperature: float | None = Field(default=None, ge=0, le=1.5)
    weights_job: dict[str, float] | None = None
    weights_fit: dict[str, float] | None = None


class MatchStatusRequest(BaseModel):
    status: Literal["new", "saved", "dismissed", "contacted"]


class FounderContactRequest(BaseModel):
    email: str = Field(min_length=5, max_length=320)
    source_url: str = Field(default="", max_length=800)
    confirm_public: bool = True


class SuppressionRequest(BaseModel):
    email: str = Field(min_length=5, max_length=320)
    reason: str = Field(default="manual opt-out", max_length=200)


class ManualStartupRequest(BaseModel):
    name: str = Field(min_length=2, max_length=300)
    website: str = Field(default="", max_length=600)
    industry: str = Field(default="", max_length=160)
    description: str = Field(default="", max_length=4000)
    location: str = Field(default="", max_length=240)
    careers_url: str = Field(default="", max_length=800)
    research_now: bool = True


class DiscoveryTriggerRequest(BaseModel):
    research_limit: int = Field(default=8, ge=1, le=40)
    global_run: bool = False
