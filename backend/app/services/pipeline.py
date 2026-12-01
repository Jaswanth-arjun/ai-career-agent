"""Daily discovery + matching pipeline (used by Celery Beat and manual triggers)."""
from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.timeutils import ensure_utc
from app.models import (
    CandidateStartupMatch,
    DiscoveryRun,
    Founder,
    IntegrationStatus,
    Job,
    StartupCompany,
    User,
)
from app.services.discovery.base import DiscoveredCompany, SourceResult, upsert_job, upsert_startup
from app.services.discovery.sources import (
    fetch_arbeitnow,
    fetch_ashby,
    fetch_github_discovery,
    fetch_greenhouse,
    fetch_hn_hiring,
    fetch_lever,
    fetch_product_hunt,
    fetch_remotive,
    fetch_search_api,
    fetch_techcrunch,
    fetch_yc_directory,
)
from app.services.emails import generate_email
from app.services.founders import discover_founders
from app.services.matching import recalculate_for_user
from app.services.notifications import push_notifications
from app.services.research import fetch_company_jobs, research_startup
from app.services.status import record_opening_check, refresh_hiring_status

logger = logging.getLogger(__name__)

MAX_RESEARCH_PER_RUN = 14
MAX_FOUNDERS_PER_RUN = 16
# How long a founder verdict stays fresh. Matched companies without a published
# address are re-checked after this window so a newly published email is picked
# up instead of being skipped because the company already had founder rows.
# Slightly under a day so a once-daily run always re-checks (two runs a day are
# only a few hours apart and must not double the fetch load).
FOUNDER_RECHECK_HOURS = 20
# Upper bound on drafts produced by one daily run per user; the user's own
# daily_email_limit still caps how many can actually be sent that day.
MAX_AUTO_DRAFTS_PER_USER = 10


def contactable_recipients(company: StartupCompany) -> list[tuple[str | None, str]]:
    """Every published address worth writing to at this startup.

    Verified founder/co-founder emails first, then the company's own published
    mailbox. Nothing is inferred: an address must already be stored with a
    public/user verification status.
    """
    recipients: list[tuple[str | None, str]] = []
    seen: set[str] = set()
    for founder in sorted(company.founders, key=lambda f: (f.seniority_rank, f.name)):
        email = (founder.public_email or "").strip().lower()
        if not email or email in seen:
            continue
        if founder.email_verification_status not in {"public_listed", "user_verified"}:
            continue
        seen.add(email)
        recipients.append((founder.id, email))
    company_email = (company.public_email or "").strip().lower()
    if company_email and "@" in company_email and company_email not in seen:
        recipients.append((None, company_email))
    return recipients


def _has_verified_founder_email(company: StartupCompany) -> bool:
    """True when at least one founder carries a published/verified address."""
    return any(
        (founder.public_email or "").strip()
        and founder.email_verification_status in {"public_listed", "user_verified"}
        for founder in company.founders
    )


def source_registry() -> list[dict[str, Any]]:
    return [
        {
            "name": "greenhouse",
            "label": "Greenhouse job boards",
            "enabled": settings.enable_source_greenhouse,
            "configured": bool(settings.greenhouse_board_list),
            "requires_credentials": False,
            "notes": "Public board API. Tokens configured via GREENHOUSE_BOARDS.",
        },
        {
            "name": "lever",
            "label": "Lever job boards",
            "enabled": settings.enable_source_lever,
            "configured": bool(settings.lever_company_list),
            "requires_credentials": False,
            "notes": "Public postings API. Tokens via LEVER_COMPANIES.",
        },
        {
            "name": "ashby",
            "label": "Ashby job boards",
            "enabled": settings.enable_source_ashby,
            "configured": bool(settings.ashby_org_list),
            "requires_credentials": False,
            "notes": "Public job board API. Orgs via ASHBY_ORGS.",
        },
        {
            "name": "hn_who_is_hiring",
            "label": "Hacker News 'Who is hiring'",
            "enabled": settings.enable_source_hn_hiring,
            "configured": True,
            "requires_credentials": False,
            "notes": "Public hiring announcements — never treated as verified vacancies.",
        },
        {
            "name": "product_hunt",
            "label": "Product Hunt",
            "enabled": settings.enable_source_product_hunt,
            "configured": True,
            "requires_credentials": False,
            "notes": "Public Atom feed by default; set PRODUCT_HUNT_TOKEN for the official GraphQL API.",
        },
        {
            "name": "techcrunch",
            "label": "TechCrunch RSS",
            "enabled": settings.enable_source_techcrunch,
            "configured": True,
            "requires_credentials": False,
            "notes": "Funding and launch signals only; never evidence of hiring.",
        },
        {
            "name": "github",
            "label": "GitHub public search",
            "enabled": settings.enable_source_github,
            "configured": True,
            "requires_credentials": False,
            "notes": "Discovers organizations publishing startup-related code; optional GITHUB_API_TOKEN raises rate limits.",
        },
        {
            "name": "search_api",
            "label": "Brave Search API",
            "enabled": settings.enable_source_search_api,
            "configured": bool(settings.brave_search_api_key),
            "requires_credentials": True,
            "notes": "Set BRAVE_SEARCH_API_KEY to enable. Reports 'not configured' without it.",
        },
        {
            "name": "remotive",
            "label": "Remotive remote jobs",
            "enabled": settings.enable_source_remotive,
            "configured": True,
            "requires_credentials": False,
            "notes": "Aggregator API; listings verified at fetch time.",
        },
        {
            "name": "arbeitnow",
            "label": "Arbeitnow job board",
            "enabled": settings.enable_source_arbeitnow,
            "configured": True,
            "requires_credentials": False,
            "notes": "Aggregator API; listings verified at fetch time.",
        },
        {
            "name": "yc_directory",
            "label": "Y Combinator directory",
            "enabled": settings.enable_source_yc_directory,
            "configured": bool(settings.yc_algolia_app_id and settings.yc_algolia_api_key),
            "requires_credentials": False,
            "notes": "Public YC company index (Algolia).",
        },
    ]


def _update_integration(db: Session, name: str, result: SourceResult | None, state: str, error: str = "", items: int = 0) -> None:
    row = db.execute(select(IntegrationStatus).where(IntegrationStatus.name == name)).scalar_one_or_none()
    now = datetime.now(timezone.utc)
    if row is None:
        row = IntegrationStatus(name=name, category="source")
        db.add(row)
    row.last_attempt_at = now
    row.state = state
    row.last_error = error[:2000]
    row.items_last_run = items
    if state == "ok":
        row.last_success_at = now
    if result:
        row.notes = (result.note or row.notes or "")[:2000]
    db.flush()


def collect_from_sources(db: Session, run: DiscoveryRun, search: str = "") -> dict[str, Any]:
    totals: dict[str, Any] = {
        "sources_checked": 0,
        "sources_ok": 0,
        "sources_failed": 0,
        "sources_skipped": 0,
        "companies_discovered": 0,
        "companies_created": 0,
        "companies_updated": 0,
        "jobs_discovered": 0,
        "jobs_created": 0,
        "jobs_updated": 0,
        "errors": [],
    }
    source_summary: list[dict[str, Any]] = []

    if not settings.enable_live_discovery:
        run.log_excerpt = "Live discovery disabled via ENABLE_LIVE_DISCOVERY=false"
        source_summary.append({"source": "all", "skipped": True, "note": "live discovery disabled"})
        run.source_summary = source_summary
        return totals

    tasks: list[tuple[str, Callable[[], SourceResult]]] = []
    if settings.enable_source_greenhouse:
        for board in settings.greenhouse_board_list[:6]:
            tasks.append((f"greenhouse:{board}", lambda b=board: fetch_greenhouse(b, limit=25)))
    if settings.enable_source_lever:
        for company in settings.lever_company_list[:5]:
            tasks.append((f"lever:{company}", lambda c=company: fetch_lever(c, limit=25)))
    if settings.enable_source_ashby:
        for org in settings.ashby_org_list[:5]:
            tasks.append((f"ashby:{org}", lambda o=org: fetch_ashby(o, limit=25)))
    if settings.enable_source_hn_hiring:
        tasks.append(("hn_who_is_hiring", lambda: fetch_hn_hiring(limit=50)))
    if settings.enable_source_product_hunt:
        tasks.append(("product_hunt", lambda: fetch_product_hunt(limit=30)))
    if settings.enable_source_techcrunch:
        tasks.append(("techcrunch", lambda: fetch_techcrunch(limit=20)))
    if settings.enable_source_github:
        tasks.append(("github", lambda: fetch_github_discovery(limit=20)))
    if settings.enable_source_remotive:
        tasks.append(("remotive", lambda: fetch_remotive(limit=40, search=search)))
    if settings.enable_source_arbeitnow:
        tasks.append(("arbeitnow", lambda: fetch_arbeitnow(limit=40)))
    if settings.enable_source_search_api:
        tasks.append(("search_api", lambda: fetch_search_api(limit=15)))
    if settings.enable_source_yc_directory:
        tasks.append(("yc_directory", lambda: fetch_yc_directory(limit=50, query=search)))

    seen_company_keys: dict[str, StartupCompany] = {}
    touched: dict[str, StartupCompany] = {}
    for name, fn in tasks:
        totals["sources_checked"] += 1
        try:
            result = fn()
        except Exception as exc:  # pragma: no cover
            logger.exception("source %s crashed", name)
            result = SourceResult(source=name, ok=False, error=str(exc)[:300])
        source_summary.append(result.summary())
        base_name = name.split(":")[0]
        if result.ok:
            totals["sources_ok"] += 1
            _update_integration(db, base_name, result, "ok", items=len(result.jobs) + len(result.companies))
        elif result.skipped:
            totals["sources_skipped"] += 1
            _update_integration(db, base_name, result, "not_configured", result.note)
        else:
            totals["sources_failed"] += 1
            totals["errors"].append(f"{name}: {result.error[:240]}")
            _update_integration(db, base_name, result, "error", result.error)

        for company_data in result.companies:
            totals["companies_discovered"] += 1
            try:
                company, created = upsert_startup(db, company_data)
                seen_company_keys[company_data.name.lower()] = company
                touched[company.id] = company
                totals["companies_created" if created else "companies_updated"] += 1
                if result.ok and base_name in {"greenhouse", "lever", "ashby"} and not result.jobs:
                    record_opening_check(
                        company,
                        f"{base_name}_board",
                        company_data.source_url,
                        "no_openings",
                        f"{base_name} board reachable; no active postings returned",
                    )
            except Exception as exc:
                logger.warning("company upsert failed for %s: %s", company_data.name, exc)
                totals["errors"].append(f"company {company_data.name}: {str(exc)[:160]}")

        for job_data in result.jobs:
            totals["jobs_discovered"] += 1
            try:
                startup = seen_company_keys.get(job_data.company_name.lower())
                if startup is None:
                    startup, _ = upsert_startup(
                        db,
                        DiscoveredCompany(
                            name=job_data.company_name,
                            website=job_data.company_website,
                            logo_url=job_data.company_logo,
                            source=job_data.source,
                            source_url=job_data.source_url,
                            ats_type=job_data.company_ats_type,
                            ats_token=job_data.company_ats_token,
                            verified=job_data.status == "verified_active",
                            verification_status="verified_live" if job_data.status == "verified_active" else "unverified",
                        ),
                    )
                    seen_company_keys[job_data.company_name.lower()] = startup
                _, created_job = upsert_job(db, job_data, startup)
                touched[startup.id] = startup
                totals["jobs_created" if created_job else "jobs_updated"] += 1
                if job_data.source == "hn_who_is_hiring":
                    record_opening_check(
                        startup,
                        "hn_who_is_hiring",
                        job_data.source_url,
                        "hiring_signal",
                        "Public Hacker News hiring announcement; not a verified vacancy",
                    )
                elif job_data.source in {"greenhouse", "lever", "ashby"} and job_data.status == "verified_active":
                    record_opening_check(
                        startup,
                        f"{job_data.source}_board",
                        job_data.source_url,
                        "active_job",
                        f"Official {job_data.source} board returned an active posting",
                    )
                elif job_data.source in {"remotive", "arbeitnow", "product_hunt", "github", "search_api", "yc_directory"}:
                    record_opening_check(
                        startup,
                        job_data.source,
                        job_data.source_url,
                        "active_job" if job_data.status == "verified_active" else "page_checked",
                        f"Listing from {job_data.source}",
                    )
            except Exception as exc:
                logger.warning("job upsert failed for %s: %s", job_data.title, exc)
                totals["errors"].append(f"job {job_data.title}: {str(exc)[:160]}")
        db.commit()

    for company in touched.values():
        refresh_hiring_status(db, company)
    db.flush()

    run.sources_checked = totals["sources_checked"]
    run.sources_failed = totals["sources_failed"]
    run.sources_skipped = totals["sources_skipped"]
    run.companies_discovered = totals["companies_discovered"]
    run.companies_created = totals["companies_created"]
    run.companies_updated = totals["companies_updated"]
    run.jobs_discovered = totals["jobs_discovered"]
    run.jobs_created = totals["jobs_created"]
    run.jobs_updated = totals["jobs_updated"]
    run.errors = totals["errors"][:50]
    run.source_summary = source_summary
    db.flush()
    return totals


def _founder_refresh_candidates(
    db: Session, limit: int, exclude_ids: set[str] | None = None
) -> list[StartupCompany]:
    """Matched startups that still have no published founder address.

    Founder discovery used to skip any company that already had founder rows, so
    a startup could be matched every day while its founders stayed email-less.
    Those are exactly the companies the user wants to write to, so they are
    re-checked once the previous verdict is older than ``FOUNDER_RECHECK_HOURS``.
    The best match score across active users sets the priority.
    """
    if limit <= 0:
        return []
    oldest = datetime.now(timezone.utc) - timedelta(hours=FOUNDER_RECHECK_HOURS)
    best_score = (
        select(
            CandidateStartupMatch.startup_id.label("startup_id"),
            func.max(CandidateStartupMatch.score).label("best_score"),
        )
        .join(User, User.id == CandidateStartupMatch.user_id)
        .where(
            User.is_active.is_(True),
            CandidateStartupMatch.status != "dismissed",
        )
        .group_by(CandidateStartupMatch.startup_id)
        .subquery()
    )
    stmt = (
        select(StartupCompany)
        .join(best_score, best_score.c.startup_id == StartupCompany.id)
        .where(
            StartupCompany.is_active.is_(True),
            ~StartupCompany.id.in_(
                select(Founder.startup_id).where(
                    Founder.public_email != "",
                    Founder.email_verification_status.in_(
                        ("public_listed", "user_verified")
                    ),
                )
            ),
            (StartupCompany.founder_checked_at.is_(None))
            | (StartupCompany.founder_checked_at < oldest),
        )
        .order_by(
            best_score.c.best_score.desc(),
            StartupCompany.founder_checked_at.asc().nullsfirst(),
        )
        .limit(limit + len(exclude_ids or ()))
    )
    excluded = exclude_ids or set()
    return [
        company
        for company in db.execute(stmt).scalars()
        if company.id not in excluded
    ][:limit]


def research_pending_companies(db: Session, run: DiscoveryRun, limit: int = MAX_RESEARCH_PER_RUN) -> dict[str, Any]:
    cutoff = datetime.now(timezone.utc) - timedelta(hours=settings.startup_cache_hours)
    stmt = (
        select(StartupCompany)
        .where(
            StartupCompany.is_active.is_(True),
            (StartupCompany.last_researched_at.is_(None)) | (StartupCompany.last_researched_at < cutoff),
        )
        .order_by(
            # Never-researched companies first, newest first, so a startup found in
            # this run is researched (and its founders discovered) immediately
            # instead of waiting behind an old backlog.
            case((StartupCompany.last_researched_at.is_(None), 0), else_=1),
            StartupCompany.created_at.desc(),
            StartupCompany.last_researched_at.asc(),
        )
        .limit(limit)
    )
    companies = list(db.execute(stmt).scalars())
    stats = {"researched": 0, "failed": 0, "jobs_from_ats": 0, "founders": 0}
    researched: list[StartupCompany] = []
    for company in companies:
        try:
            researched.append(company)
            outcome = research_startup(db, company)
            if outcome.get("ok"):
                stats["researched"] += 1
            else:
                stats["failed"] += 1
            if company.ats_type and company.ats_token:
                job_outcome = fetch_company_jobs(db, company)
                stats["jobs_from_ats"] += job_outcome.get("created", 0)
        except Exception as exc:
            logger.exception("research failed for %s", company.name)
            stats["failed"] += 1
        db.commit()

    # Founders for the companies researched just now (so a newly discovered
    # startup is never left without a founder verdict), then the highest-scoring
    # matched companies still missing a published founder address, then a
    # coverage fallback for recent companies with no founders at all.
    queue: list[StartupCompany] = []
    seen_ids: set[str] = set()

    def _enqueue(company: StartupCompany | None) -> None:
        if company is None or company.id in seen_ids:
            return
        seen_ids.add(company.id)
        if _has_verified_founder_email(company):
            return
        queue.append(company)

    for company in researched:
        _enqueue(company)

    if len(queue) < MAX_FOUNDERS_PER_RUN:
        for company in _founder_refresh_candidates(
            db, MAX_FOUNDERS_PER_RUN - len(queue), exclude_ids=seen_ids
        ):
            _enqueue(company)

    if len(queue) < MAX_FOUNDERS_PER_RUN:
        founder_stmt = (
            select(StartupCompany)
            .where(StartupCompany.is_active.is_(True))
            .order_by(StartupCompany.last_researched_at.desc().nullslast())
            .limit(60)
        )
        for company in db.execute(founder_stmt).scalars():
            if len(queue) >= MAX_FOUNDERS_PER_RUN:
                break
            if company.founders:
                continue
            _enqueue(company)

    candidates = queue[:MAX_FOUNDERS_PER_RUN]
    for company in candidates:
        try:
            # A queued company has no verified address and is outside the
            # re-check window, so bypass the 24h discovery cache: the point of
            # this pass is to fetch the page again and pick up a new address.
            outcome = discover_founders(db, company, force=True)
            if outcome.get("ok"):
                stats["founders"] += outcome.get("founders", 0)
        except Exception:
            logger.exception("founder discovery failed for %s", company.name)
        db.commit()
    return stats


def _maybe_auto_send(db: Session, user: User, draft, prefs, daily_cap: int, stats: dict[str, Any]) -> None:
    """Approve and send a pipeline draft when the user opted in."""
    from app.services.emails import approve_email, count_sent_today
    from app.services.gmail import GmailError, send_draft

    if prefs is None or not getattr(prefs, "auto_send_outreach", False):
        return
    if not draft.recipient_email:
        return
    if count_sent_today(db, user.id) >= daily_cap:
        return
    try:
        # Savepoint: a rejected send must not discard this user's other drafts.
        with db.begin_nested():
            approve_email(db, user, draft)
            send_draft(db, user, draft)
        stats["auto_sent"] = stats.get("auto_sent", 0) + 1
    except (ValueError, PermissionError, GmailError) as exc:
        logger.info("auto-send skipped for draft %s: %s", draft.id, exc)


def _auto_draft_for_user(db: Session, user: User, prefs, stats: dict[str, Any]) -> int:
    """Draft outreach to every published address at each new matching startup."""
    from app.models import CandidateStartupMatch, EmailDraft
    from app.services.emails import generate_email

    threshold = prefs.auto_generate_min_score or 70
    daily_cap = (prefs.daily_email_limit if prefs else settings.max_daily_emails) or settings.max_daily_emails
    budget = min(daily_cap, MAX_AUTO_DRAFTS_PER_USER)
    matches = list(
        db.execute(
            select(CandidateStartupMatch)
            .where(
                CandidateStartupMatch.user_id == user.id,
                CandidateStartupMatch.score >= threshold,
                CandidateStartupMatch.status == "new",
            )
            .order_by(CandidateStartupMatch.score.desc())
            .limit(20)
        ).scalars()
    )

    created = 0
    for match in matches:
        if created >= budget:
            break
        company = db.get(StartupCompany, match.startup_id)
        if company is None:
            continue
        for founder_id, email in contactable_recipients(company):
            if created >= budget:
                break
            duplicate = db.execute(
                select(EmailDraft.id).where(
                    EmailDraft.user_id == user.id,
                    EmailDraft.startup_id == company.id,
                    EmailDraft.founder_id == founder_id,
                    EmailDraft.status.in_(("pending_approval", "approved", "sent")),
                )
            ).first()
            if duplicate:
                continue
            try:
                draft = generate_email(
                    db,
                    user,
                    company.id,
                    founder_id=founder_id,
                    mode="founder_outreach",
                    use_company_email=founder_id is None,
                )
            except ValueError:
                continue
            except Exception:
                logger.exception("auto draft failed for %s at %s", user.email, company.name)
                db.rollback()
                break
            if (draft.recipient_email or "").strip().lower() != email:
                # A different mailbox was chosen (e.g. a founder address); do not
                # send the same letter twice to this company.
                if draft.status != "sent":
                    db.delete(draft)
                    db.flush()
                continue
            created += 1
            stats["drafts"] = stats.get("drafts", 0) + 1
            push_notifications(
                db,
                user,
                [
                    {
                        "type": "email_ready",
                        "title": f"Draft ready for {draft.company_name}",
                        "body": draft.subject,
                        "link": f"/email-studio/{draft.id}",
                        "meta": {"draft_id": draft.id, "recipient": draft.recipient_email},
                    }
                ],
            )
            _maybe_auto_send(db, user, draft, prefs, daily_cap, stats)
    return created


def enrich_top_matches_for_user(db: Session, user: User, limit: int = 8) -> int:
    """Ensure the user's top-matched startups have website + founder/email research."""
    from app.core.timeutils import ensure_utc
    from app.models import CandidateStartupMatch

    min_score = (user.settings.min_match_score if user.settings else 40) or 40
    matches = list(
        db.execute(
            select(CandidateStartupMatch)
            .where(
                CandidateStartupMatch.user_id == user.id,
                CandidateStartupMatch.score >= min_score,
                CandidateStartupMatch.status != "dismissed",
            )
            .order_by(CandidateStartupMatch.score.desc())
            .limit(limit * 2)
        ).scalars()
    )
    now = datetime.now(timezone.utc)
    enriched = 0
    for match in matches:
        if enriched >= limit:
            break
        company = db.get(StartupCompany, match.startup_id)
        if company is None:
            continue
        has_email = bool(company.public_email) or _has_verified_founder_email(company)
        checked_at = ensure_utc(company.founder_checked_at)
        checked_recently = checked_at is not None and (
            now - checked_at
        ) < timedelta(hours=FOUNDER_RECHECK_HOURS)
        if (company.website and company.founders and has_email) or checked_recently:
            continue
        try:
            if not company.website or not company.last_researched_at:
                research_startup(db, company)
            # Outside the re-check window, so fetch the pages again instead of
            # returning the 24h discovery cache (which can be a few hours stale).
            discover_founders(db, company, force=True)
            db.commit()
            enriched += 1
        except Exception:
            logger.exception("top-match enrichment failed for %s", company.name)
            db.rollback()
    return enriched


def match_and_draft_for_users(db: Session, run: DiscoveryRun) -> dict[str, Any]:
    users = list(db.execute(select(User).where(User.is_active.is_(True))).scalars())
    stats = {
        "users": 0,
        "startup_matches": 0,
        "job_matches": 0,
        "enriched": 0,
        "drafts": 0,
        "auto_sent": 0,
        "notified": 0,
    }
    for user in users:
        if user.profile is None or not user.profile.skills:
            continue
        stats["users"] += 1
        try:
            outcome = recalculate_for_user(db, user)
            stats["startup_matches"] += outcome.get("startup_matches", 0)
            stats["job_matches"] += outcome.get("job_matches", 0)
            stats["notified"] += outcome.get("notified", 0)
        except Exception:
            logger.exception("matching failed for user %s", user.id)
            db.rollback()
            continue

        if settings.enable_live_discovery:
            stats["enriched"] += enrich_top_matches_for_user(db, user)

        prefs = user.settings
        if prefs and prefs.auto_generate_emails:
            try:
                _auto_draft_for_user(db, user, prefs, stats)
            except Exception:
                logger.exception("auto draft failed for user %s", user.id)
                db.rollback()
        db.commit()
    return stats


def _execute(db: Session, run: DiscoveryRun, research_limit: int, search_override: str = "") -> DiscoveryRun:
    started = time.time()
    run.status = "running"
    run.started_at = datetime.now(timezone.utc)
    db.commit()
    triggered_by = run.triggered_by
    user_id = run.user_id

    stats: dict[str, Any] = {}
    try:
        search = search_override
        if not search and user_id:
            user = db.get(User, user_id)
            if user and user.profile and user.profile.preferred_roles:
                search = user.profile.preferred_roles[0]
        stats["collection"] = collect_from_sources(db, run, search=search)
        if settings.enable_live_discovery:
            stats["research"] = research_pending_companies(db, run, limit=research_limit)
            stats["matching"] = match_and_draft_for_users(db, run)
        else:
            stats["research"] = {"skipped": True, "reason": "live discovery disabled"}
            stats["matching"] = {"skipped": True, "reason": "live discovery disabled"}
        run.status = "completed"
    except Exception as exc:
        logger.exception("discovery run failed")
        run.status = "failed"
        run.errors = [str(exc)[:500]]
    finally:
        run.finished_at = datetime.now(timezone.utc)
        run.duration_seconds = int(time.time() - started)
        run.stats = stats
        run.log_excerpt = (
            f"trigger={triggered_by} duration={run.duration_seconds}s "
            f"sources={stats.get('collection', {}).get('sources_checked', 0)} "
            f"companies_new={stats.get('collection', {}).get('companies_created', 0)} "
            f"companies_updated={stats.get('collection', {}).get('companies_updated', 0)} "
            f"jobs_new={stats.get('collection', {}).get('jobs_created', 0)} "
            f"matches={stats.get('matching', {}).get('startup_matches', 0)}"
        )[:4000]
        db.commit()
    return run


def run_discovery(
    db: Session,
    triggered_by: str = "scheduler",
    user_id: str | None = None,
    research_limit: int = MAX_RESEARCH_PER_RUN,
    search: str = "",
) -> DiscoveryRun:
    """Synchronous full run (used by tests, CLI and Celery)."""
    run = DiscoveryRun(
        run_type="daily" if triggered_by == "scheduler" else "manual",
        status="queued",
        triggered_by=triggered_by,
        user_id=user_id,
        started_at=datetime.now(timezone.utc),
        stats={},
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return _execute(db, run, research_limit, search_override=search)


def queue_discovery(
    db: Session,
    triggered_by: str = "manual",
    user_id: str | None = None,
    research_limit: int = MAX_RESEARCH_PER_RUN,
) -> DiscoveryRun:
    """Create the run row immediately, then process it off the request thread."""
    run = DiscoveryRun(
        run_type="daily" if triggered_by == "scheduler" else "manual",
        status="queued",
        triggered_by=triggered_by,
        user_id=user_id,
        started_at=datetime.now(timezone.utc),
        stats={},
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    _dispatch(run.id, research_limit)
    return run


def _broker_reachable() -> bool:
    """Fast TCP probe so an unavailable Redis never blocks an HTTP request."""
    import socket
    from urllib.parse import urlparse

    try:
        parsed = urlparse(settings.broker_url)
    except Exception:
        return False
    if parsed.scheme not in {"redis", "rediss"}:
        return True
    host = parsed.hostname or "localhost"
    port = parsed.port or 6379
    try:
        with socket.create_connection((host, port), timeout=0.4):
            return True
    except OSError:
        return False


def _dispatch(run_id: str, research_limit: int) -> None:
    if _broker_reachable():
        try:
            from app.workers.tasks import run_discovery_task

            run_discovery_task.delay(run_id, research_limit)
            logger.info("discovery run %s queued on Celery", run_id)
            return
        except Exception as exc:
            logger.info("Celery unavailable (%s); using a background thread", str(exc)[:120])
    else:
        logger.info("Redis broker unreachable; running discovery in a background thread")
    import threading

    threading.Thread(target=execute_run_in_thread, args=(run_id, research_limit), daemon=True).start()


def execute_run_in_thread(run_id: str, research_limit: int = MAX_RESEARCH_PER_RUN) -> None:
    from app.db.session import SessionLocal

    db = SessionLocal()
    try:
        run = db.get(DiscoveryRun, run_id)
        if run is None or run.status not in {"queued", "running"}:
            return
        _execute(db, run, research_limit)
    except Exception:
        logger.exception("background discovery run %s failed", run_id)
        db.rollback()
    finally:
        db.close()


def latest_run(db: Session) -> DiscoveryRun | None:
    return db.execute(select(DiscoveryRun).order_by(DiscoveryRun.started_at.desc()).limit(1)).scalar_one_or_none()
