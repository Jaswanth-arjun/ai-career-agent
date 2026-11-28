"""Model registry — importing this module registers all tables on Base.metadata."""
from app.models.candidate import CandidateProfile, CandidateSkill, Certification, Education, Experience
from app.models.email import EmailDraft, EmailLog, GmailAccount
from app.models.github import GitHubAccount, ProjectIntelligence, Repository
from app.models.job import HiringSignal, Job
from app.models.match import CandidateJobMatch, CandidateStartupMatch
from app.models.startup import Founder, FounderContact, StartupCompany, StartupProduct, StartupSource, StartupTechnology
from app.models.system import (
    DismissedMatch,
    DiscoveryRun,
    IntegrationStatus,
    Notification,
    SavedStartup,
)
from app.models.user import AuditLog, SuppressionEntry, User, UserSettings

__all__ = [
    "CandidateJobMatch",
    "CandidateProfile",
    "CandidateSkill",
    "CandidateStartupMatch",
    "Certification",
    "DismissedMatch",
    "DiscoveryRun",
    "Education",
    "EmailDraft",
    "EmailLog",
    "Experience",
    "Founder",
    "FounderContact",
    "GmailAccount",
    "GitHubAccount",
    "HiringSignal",
    "IntegrationStatus",
    "Job",
    "Notification",
    "ProjectIntelligence",
    "Repository",
    "SavedStartup",
    "StartupCompany",
    "StartupProduct",
    "StartupSource",
    "StartupTechnology",
    "SuppressionEntry",
    "User",
    "UserSettings",
]
