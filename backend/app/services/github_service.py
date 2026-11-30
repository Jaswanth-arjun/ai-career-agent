"""GitHub OAuth, repository sync and project intelligence.

Security notes
--------------
* Tokens are stored encrypted (Fernet) and never returned to the client.
* Files that look like secrets (.env, *.pem, id_rsa, credentials.json ...) are
  never requested, even if present in the tree.
* Downloaded file contents are treated as untrusted text. Nothing is executed.
"""
from __future__ import annotations

import base64
import logging
import re
import time
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlencode

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import decrypt_secret
from app.core.timeutils import ensure_utc, utc_or_min
from app.models import CandidateProfile, GitHubAccount, ProjectIntelligence, Repository
from app.services.ai.guard import sanitize_external
from app.services.ai.prompts import PROJECT_SCHEMA, PROJECT_SYSTEM, project_prompt
from app.services.ai.provider import embed_text, get_provider
from app.services.text import (
    content_hash,
    extract_skills,
    extract_urls,
    normalize_whitespace,
    skill_category,
    strip_html,
    truncate,
)

logger = logging.getLogger(__name__)

GITHUB_API = "https://api.github.com"
OAUTH_AUTHORIZE = "https://github.com/login/oauth/authorize"
OAUTH_TOKEN = "https://github.com/login/oauth/access_token"

SECRET_FILE_PATTERNS = re.compile(
    r"(^\.env|\.env$|\.env\.|\.pem$|\.key$|\.p12$|\.pfx$|id_rsa|id_ed25519|credentials\.json|"
    r"secrets?\.(json|ya?ml|toml)|\.npmrc$|\.netrc$|service-account.*\.json$)",
    re.IGNORECASE,
)

# Every repository on the account is catalogued; only evidence gathering and
# analysis are bounded per run (each detail fetch costs several API calls).
MAX_SYNC_REPOS = 1000
MAX_DETAIL_REPOS = 40
DETAIL_LIMIT_WITHOUT_TOKEN = 10
DETAIL_REFRESH_HOURS = 24
MAX_ANALYZED_REPOS = 40
MAX_FILE_BYTES = 200_000

DEP_FILES = [
    "package.json",
    "requirements.txt",
    "Pipfile",
    "pyproject.toml",
    "pom.xml",
    "build.gradle",
    "build.gradle.kts",
    "pubspec.yaml",
    "composer.json",
    "go.mod",
    "Cargo.toml",
    "Gemfile",
    "Dockerfile",
    "docker-compose.yml",
]


class GitHubError(RuntimeError):
    pass


def build_authorize_url(state: str) -> str:
    params = {
        "client_id": settings.github_client_id,
        "redirect_uri": settings.github_redirect_uri,
        "scope": "read:user public_repo",
        "state": state,
        "allow_signup": "true",
    }
    return f"{OAUTH_AUTHORIZE}?{urlencode(params)}"


def exchange_code(code: str) -> dict[str, Any]:
    if not settings.github_oauth_configured:
        raise GitHubError("GitHub OAuth is not configured on this server")
    with httpx.Client(timeout=30, headers={"Accept": "application/json"}) as client:
        resp = client.post(
            OAUTH_TOKEN,
            data={
                "client_id": settings.github_client_id,
                "client_secret": settings.github_client_secret,
                "code": code,
                "redirect_uri": settings.github_redirect_uri,
            },
            headers={"Accept": "application/json"},
        )
    if resp.status_code != 200:
        raise GitHubError(f"GitHub token exchange failed (HTTP {resp.status_code})")
    data = resp.json()
    if "error" in data:
        raise GitHubError(f"GitHub OAuth error: {data.get('error_description') or data['error']}")
    return data


class GitHubClient:
    def __init__(self, token: str | None = None) -> None:
        self.token = token or settings.github_api_token or None
        self._client = httpx.Client(
            base_url=GITHUB_API,
            timeout=settings.http_timeout_seconds,
            headers={
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": settings.discovery_user_agent,
                **({"Authorization": f"Bearer {self.token}"} if self.token else {}),
            },
        )

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> GitHubClient:
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()

    @property
    def authenticated(self) -> bool:
        return bool(self.token)

    def get(self, path: str, params: dict | None = None, raw: bool = False) -> Any:
        try:
            resp = self._client.get(path, params=params, headers={"Accept": "application/vnd.github.raw"} if raw else None)
        except httpx.HTTPError as exc:
            raise GitHubError(f"GitHub request failed: {exc}") from exc
        if resp.status_code == 404:
            return None
        if resp.status_code == 403 and "rate limit" in resp.text.lower():
            raise GitHubError(
                "GitHub API rate limit reached. Connect a GitHub account or set GITHUB_API_TOKEN to raise the limit."
            )
        if resp.status_code >= 400:
            raise GitHubError(f"GitHub API error {resp.status_code} for {path}")
        return resp.text if raw else resp.json()

    def paginated_count(self, path: str, params: dict | None = None) -> int:
        """Count items cheaply using the Link header's last page."""
        try:
            resp = self._client.get(path, params={**(params or {}), "per_page": 1})
        except httpx.HTTPError:
            return 0
        if resp.status_code >= 400:
            return 0
        link = resp.headers.get("link", "")
        m = re.search(r'[?&]page=(\d+)>; rel="last"', link)
        if m:
            return int(m.group(1))
        try:
            data = resp.json()
            return len(data) if isinstance(data, list) else 0
        except Exception:
            return 0

    def user(self) -> dict[str, Any]:
        data = self.get("/user")
        if not isinstance(data, dict):
            raise GitHubError("Could not read GitHub account")
        return data

    def list_repos(self, login: str | None = None) -> list[dict[str, Any]]:
        """List every repository the account can see (all pages, not just the first)."""
        authenticated_self = login is None and self.authenticated
        path = "/user/repos" if authenticated_self else f"/users/{login}/repos"
        repos: list[dict[str, Any]] = []
        page = 1
        per_page = 100
        while len(repos) < MAX_SYNC_REPOS and page <= 100:
            params: dict[str, Any] = {"per_page": per_page, "page": page, "sort": "pushed"}
            if authenticated_self:
                # Own, collaborator and organisation repositories in one listing.
                params["affiliation"] = "owner,collaborator,organization_member"
            data = self.get(path, params=params)
            if not data:
                break
            repos.extend(data)
            if len(data) < per_page:
                break
            page += 1
        return repos[:MAX_SYNC_REPOS]

    def languages(self, full_name: str) -> dict[str, int]:
        data = self.get(f"/repos/{full_name}/languages")
        return data if isinstance(data, dict) else {}

    def readme(self, full_name: str) -> str:
        text = self.get(f"/repos/{full_name}/readme", raw=True)
        return normalize_whitespace(strip_html(str(text)))[:8000] if text else ""

    def file_text(self, full_name: str, path: str) -> str | None:
        if SECRET_FILE_PATTERNS.search(path):
            return None
        data = self.get(f"/repos/{full_name}/contents/{path}")
        if not isinstance(data, dict) or data.get("encoding") != "base64":
            return None
        if data.get("size", 0) > MAX_FILE_BYTES:
            return None
        try:
            raw = base64.b64decode(data.get("content", "")).decode("utf-8", errors="ignore")
        except Exception:
            return None
        return raw

    def root_tree(self, full_name: str) -> list[str]:
        data = self.get(f"/repos/{full_name}/contents")
        if not isinstance(data, list):
            return []
        out = []
        for item in data[:80]:
            name = str(item.get("name") or "")
            if SECRET_FILE_PATTERNS.search(name):
                continue
            suffix = "/" if item.get("type") == "dir" else ""
            out.append(f"{name}{suffix}")
        return out

    def releases(self, full_name: str) -> list[dict[str, Any]]:
        data = self.get(f"/repos/{full_name}/releases", params={"per_page": 3})
        if not isinstance(data, list):
            return []
        return [
            {"name": r.get("name") or r.get("tag_name"), "published_at": r.get("published_at"), "url": r.get("html_url")}
            for r in data
        ]

    def user_commit_count(self, full_name: str, login: str) -> int:
        try:
            resp = self._client.get(f"/repos/{full_name}/commits", params={"author": login, "per_page": 100})
            if resp.status_code >= 400:
                return 0
            return len(resp.json())
        except Exception:
            return 0


def parse_dependencies(filename: str, content: str) -> list[str]:
    deps: list[str] = []
    try:
        if filename == "package.json":
            import json

            data = json.loads(content)
            for key in ("dependencies", "devDependencies", "peerDependencies"):
                deps.extend(list((data.get(key) or {}).keys()))
        elif filename in {"requirements.txt", "Pipfile"}:
            for line in content.splitlines():
                line = line.strip()
                if not line or line.startswith("#") or line.startswith("-"):
                    continue
                name = re.split(r"[=<>!\[;]", line)[0].strip()
                if name:
                    deps.append(name)
        elif filename == "pyproject.toml":
            for m in re.finditer(r'^\s*"?([A-Za-z0-9_.\-]+)"?\s*[=><~]', content, re.MULTILINE):
                deps.append(m.group(1))
        elif filename == "pom.xml":
            for m in re.finditer(r"<artifactId>([^<]+)</artifactId>", content):
                deps.append(m.group(1))
        elif filename.startswith("build.gradle"):
            for m in re.finditer(r"(?:implementation|api|compile)\s*[\"']([^:\"']+):([^:\"']+)", content):
                deps.append(m.group(2))
        elif filename == "pubspec.yaml":
            section = False
            for line in content.splitlines():
                if re.match(r"^\s*(dependencies|dev_dependencies):", line):
                    section = True
                    continue
                if section and re.match(r"^\S", line):
                    section = False
                if section:
                    m = re.match(r"^\s{2}([A-Za-z0-9_]+):", line)
                    if m:
                        deps.append(m.group(1))
        elif filename == "composer.json":
            import json

            data = json.loads(content)
            deps.extend(list((data.get("require") or {}).keys()))
        elif filename == "go.mod":
            for m in re.finditer(r"^\s*([\w.\-]+\/[\w.\-/]+)\s+v", content, re.MULTILINE):
                deps.append(m.group(1))
        elif filename == "Cargo.toml":
            for m in re.finditer(r"^([A-Za-z0-9_\-]+)\s*=", content, re.MULTILINE):
                deps.append(m.group(1))
    except Exception:
        pass
    clean: list[str] = []
    for d in deps:
        d = d.strip()
        if d and d not in clean and len(d) < 80:
            clean.append(d)
    return clean[:60]


def ownership_type(repo: dict[str, Any], login: str) -> str:
    owner = (repo.get("owner") or {}).get("login", "")
    if repo.get("fork"):
        return "forked"
    if owner.lower() == (login or "").lower():
        return "owner"
    return "team_contributor"


def sync_repositories(
    db: Session,
    account: GitHubAccount,
    limit: int | None = None,
    deadline: float | None = None,
) -> dict[str, Any]:
    """Sync every repository on the account, plus full evidence for a batch.

    Pass 1 catalogues *all* repositories from the listing payload (name,
    description, language, stars, dates). Pass 2 fetches the expensive evidence
    (README, dependency files, file tree, counters) for repositories that do not
    have it yet, bounded by ``limit`` and ``deadline`` so an interactive request
    (onboarding) cannot hang on GitHub. ``deadline`` is ``time.monotonic()``.
    """
    token = decrypt_secret(account.access_token_encrypted)
    detail_limit = limit or (MAX_DETAIL_REPOS if token else DETAIL_LIMIT_WITHOUT_TOKEN)
    stats: dict[str, Any] = {
        "fetched": 0,
        "total": 0,
        "created": 0,
        "updated": 0,
        "detail_synced": 0,
        "detail_pending": 0,
        "analyzed": 0,
        "errors": [],
        "truncated": False,
    }
    with GitHubClient(token) as client:
        try:
            repos = client.list_repos(account.login if not token else None)
        except GitHubError as exc:
            account.sync_status = "error"
            account.sync_error = str(exc)[:1000]
            db.flush()
            raise
        stats["fetched"] = len(repos)
        repos.sort(key=lambda r: (r.get("stargazers_count", 0), r.get("pushed_at") or ""), reverse=True)
        selected = repos

        for repo_data in selected:
            if deadline is not None and time.monotonic() > deadline:
                stats["truncated"] = True
                break
            try:
                full_name = repo_data.get("full_name", "")
                existing = db.execute(
                    select(Repository).where(
                        Repository.github_account_id == account.id,
                        Repository.repo_id == str(repo_data.get("id")),
                    )
                ).scalar_one_or_none()
                repo = existing or Repository(github_account_id=account.id, repo_id=str(repo_data.get("id")))
                _apply_repo_metadata(repo, repo_data, account.login)
                metadata = dict(repo.evidence or {})
                metadata["metadata_synced_at"] = datetime.now(timezone.utc).isoformat()
                repo.evidence = metadata
                if existing:
                    stats["updated"] += 1
                else:
                    db.add(repo)
                    stats["created"] += 1
                db.flush()

                # Full evidence costs several API calls per repository, so it runs
                # for a bounded batch per sync; the rest stay catalogued until the
                # next sync picks them up.
                if repo.is_excluded or not needs_detail(repo):
                    continue
                if stats["detail_synced"] >= detail_limit:
                    continue
                if deadline is not None and deadline - time.monotonic() < 6:
                    stats["truncated"] = True
                    break
                try:
                    detail = _sync_repo_detail(client, repo, account.login, deadline)
                except GitHubError as exc:
                    stats["errors"].append(f"{full_name}: {str(exc)[:200]}")
                    if "rate limit" in str(exc).lower():
                        stats["truncated"] = True
                        break
                    continue
                stats["detail_synced"] += 1
                if detail.get("truncated"):
                    stats["truncated"] = True
            except GitHubError as exc:
                stats["errors"].append(f"{repo_data.get('full_name')}: {str(exc)[:200]}")
                continue
            except Exception as exc:  # pragma: no cover
                logger.exception("repo sync failed for %s", repo_data.get("full_name"))
                stats["errors"].append(f"{repo_data.get('full_name')}: {str(exc)[:200]}")
                continue

        db.flush()
        stats["total"] = len(selected)
        stored = db.execute(
            select(Repository).where(Repository.github_account_id == account.id)
        ).scalars().all()
        stats["detail_pending"] = len(
            [r for r in stored if not r.is_excluded and needs_detail(r)]
        )
        account.last_synced_at = datetime.now(timezone.utc)
        account.sync_status = "ok" if not stats["errors"] else "partial"
        account.sync_error = "; ".join(stats["errors"][:3])[:1000]
        db.flush()
    return stats


def needs_detail(repo: Repository) -> bool:
    """Whether full evidence should be (re)fetched for this repository."""
    evidence = repo.evidence or {}
    stamp = evidence.get("detail_synced_at")
    if not stamp:
        # Rows synced before detail tracking already hold their evidence.
        return not (repo.readme_excerpt or repo.structure or repo.dependencies)
    try:
        synced = ensure_utc(datetime.fromisoformat(str(stamp).replace("Z", "+00:00")))
    except (TypeError, ValueError):
        return True
    age = (datetime.now(timezone.utc) - synced).total_seconds() if synced else 0
    return age > DETAIL_REFRESH_HOURS * 3600


def _sync_repo_detail(
    client: GitHubClient,
    repo: Repository,
    login: str,
    deadline: float | None,
) -> dict[str, Any]:
    """Fetch README, languages, dependency files, tree and counters for one repo."""
    full_name = repo.full_name
    langs = client.languages(full_name)
    repo.languages = {k: int(v) for k, v in (langs or {}).items()}
    if not repo.language and repo.languages:
        repo.language = max(repo.languages, key=repo.languages.get)
    repo.readme_excerpt = client.readme(full_name)
    repo.structure = client.root_tree(full_name)

    deps: list[str] = []
    for dep_file in DEP_FILES:
        if dep_file in (repo.structure or []):
            content = client.file_text(full_name, dep_file)
            if content:
                deps.extend(parse_dependencies(dep_file, content))
    repo.dependencies = list(dict.fromkeys(deps))[:60]
    repo.releases = client.releases(full_name)

    remaining = None if deadline is None else deadline - time.monotonic()
    if remaining is not None and remaining <= 8:
        return {"truncated": True}
    repo.pr_count = client.paginated_count(f"/repos/{full_name}/pulls", {"state": "all"})
    repo.issue_count = client.paginated_count(f"/repos/{full_name}/issues", {"state": "all"})
    repo.commit_count = client.paginated_count(f"/repos/{full_name}/commits")
    if not repo.is_fork:
        repo.user_commit_count = client.user_commit_count(full_name, login)

    evidence = dict(repo.evidence or {})
    evidence.update(
        {
            "languages_api": list((langs or {}).keys()),
            "structure_sampled": len(repo.structure or []),
            "dependency_files_found": [f for f in DEP_FILES if f in (repo.structure or [])],
            "readme_present": bool(repo.readme_excerpt),
            "secret_files_skipped": True,
            "detail_synced_at": datetime.now(timezone.utc).isoformat(),
        }
    )
    repo.evidence = evidence
    return {"ok": True}


def _apply_repo_metadata(repo: Repository, data: dict[str, Any], login: str) -> None:
    repo.name = str(data.get("name") or "")[:200]
    repo.full_name = str(data.get("full_name") or "")[:300]
    repo.description = str(data.get("description") or "")[:2000]
    repo.html_url = str(data.get("html_url") or "")[:600]
    repo.homepage = str(data.get("homepage") or "")[:600]
    repo.demo_url = repo.homepage if repo.homepage.startswith("http") else ""
    repo.language = str(data.get("language") or "")[:80]
    repo.topics = [str(t)[:60] for t in (data.get("topics") or [])][:20]
    repo.stars = int(data.get("stargazers_count") or 0)
    repo.forks = int(data.get("forks_count") or 0)
    repo.watchers = int(data.get("watchers_count") or 0)
    repo.open_issues = int(data.get("open_issues_count") or 0)
    repo.size_kb = int(data.get("size") or 0)
    repo.is_fork = bool(data.get("fork"))
    repo.is_archived = bool(data.get("archived"))
    repo.is_private = bool(data.get("private"))
    repo.default_branch = str(data.get("default_branch") or "main")[:120]
    repo.owner_login = str((data.get("owner") or {}).get("login") or "")[:200]
    repo.ownership_type = ownership_type(data, login)
    pushed = data.get("pushed_at")
    if pushed:
        try:
            repo.last_pushed_at = datetime.fromisoformat(pushed.replace("Z", "+00:00"))
        except ValueError:
            repo.last_pushed_at = None


def heuristic_project_intel(repo: Repository) -> dict[str, Any]:
    text = " ".join(
        filter(
            None,
            [
                repo.name,
                repo.description,
                repo.readme_excerpt,
                " ".join((repo.languages or {}).keys()),
                " ".join(repo.dependencies or []),
                " ".join(repo.topics or []),
            ],
        )
    )
    technologies = list(dict.fromkeys([*(repo.languages or {}).keys(), *extract_skills(text)]))[:25]

    readme = repo.readme_excerpt or ""
    paragraphs = [p.strip() for p in re.split(r"\n{2,}", readme) if len(p.strip()) > 40]
    purpose = paragraphs[0][:800] if paragraphs else (repo.description or "")
    features = [
        line.strip(" -*•").strip()
        for line in readme.split("\n")
        if re.match(r"^\s*[-*•]\s+\S", line) and 8 < len(line.strip()) < 200
    ][:10]

    verified = [f"Primary language: {repo.language}"] if repo.language else []
    if repo.languages:
        verified.append("Languages detected via GitHub API: " + ", ".join(list(repo.languages)[:6]))
    if repo.dependencies:
        verified.append("Declared dependencies: " + ", ".join(repo.dependencies[:8]))
    if repo.structure:
        verified.append(f"Repository tree sampled ({len(repo.structure)} top-level entries)")
    if repo.readme_excerpt:
        verified.append("README present and readable")

    unverified: list[str] = []
    if readme:
        unverified.append("Feature claims in README were not individually verified against source code")
    if repo.is_fork:
        unverified.append("Forked repository: original authorship belongs to the upstream project")

    contributions: list[str] = []
    if repo.ownership_type == "owner":
        contributions.append(f"Owns the repository; primary language {repo.language or 'unspecified'}")
        if repo.user_commit_count:
            contributions.append(f"{repo.user_commit_count} commits authored by the account (capped sample)")
    elif repo.ownership_type == "forked":
        contributions.append("Fork of an upstream project; individual contributions are not verifiable from metadata alone")
    else:
        contributions.append("Collaborator on a repository owned by another account")

    quality = 0.0
    quality += 18 if repo.description else 0
    quality += 20 if repo.readme_excerpt else 0
    quality += 12 if repo.language else 0
    quality += 10 if len(repo.languages or {}) > 1 else 0
    quality += 8 if repo.dependencies else 0
    quality += 8 if repo.demo_url else 0
    quality += 6 if (repo.stars or 0) > 0 else 0
    pushed_at = ensure_utc(repo.last_pushed_at)
    quality += 8 if pushed_at and (datetime.now(timezone.utc) - pushed_at).days < 400 else 0
    quality += 5 if (repo.structure or []) else 0
    quality += 5 if not repo.is_fork else 0

    return {
        "project_name": repo.name,
        "description": repo.description or (paragraphs[0][:400] if paragraphs else ""),
        "purpose": purpose,
        "technologies": technologies,
        "architecture": _guess_architecture(repo),
        "features": features,
        "technical_contributions": contributions,
        "business_relevance": _business_relevance(technologies),
        "verified_claims": verified,
        "unverified_claims": unverified,
        "quality_score": round(min(quality, 100), 1),
        "relevance_score": 0.0,
    }


def _guess_architecture(repo: Repository) -> str:
    structure = " ".join(repo.structure or []).lower()
    deps = " ".join(repo.dependencies or []).lower()
    bits: list[str] = []
    if any(k in deps for k in ("react", "vue", "svelte", "next")):
        bits.append("frontend SPA")
    if any(k in deps for k in ("express", "fastapi", "flask", "django", "spring-boot", "spring")):
        bits.append("HTTP backend service")
    if any(k in structure for k in ("dockerfile", "docker-compose")):
        bits.append("containerised deployment")
    if any(k in deps for k in ("pg", "postgres", "mysql", "sqlite", "mongo", "sequelize", "sqlalchemy", "hibernate")):
        bits.append("persistent datastore")
    if any(k in deps for k in ("openai", "langchain", "transformers", "torch", "tensorflow")):
        bits.append("AI/ML component")
    if not bits:
        return "Single-service repository; architecture inferred from file tree only."
    return " + ".join(bits).capitalize() + " (inferred from dependencies and file tree)."


def _business_relevance(technologies: list[str]) -> str:
    joined = " ".join(technologies).lower()
    if any(k in joined for k in ("llm", "openai", "langchain", "rag", "ai agents")):
        return "Directly relevant to AI product teams building LLM-powered features."
    if any(k in joined for k in ("react", "spring boot", "node.js", "rest api", "fastapi")):
        return "Relevant to full-stack product engineering roles."
    if any(k in joined for k in ("pandas", "sql", "data analysis")):
        return "Relevant to data-oriented engineering and analytics roles."
    return "General software engineering relevance."


def analyze_repository(db: Session, repo: Repository, profile: CandidateProfile | None) -> ProjectIntelligence | None:
    heuristic = heuristic_project_intel(repo)
    provider = get_provider()
    meta = (
        f"name={repo.name}\nfull_name={repo.full_name}\ndescription={repo.description}\n"
        f"language={repo.language}\nlanguages={repo.languages}\nstars={repo.stars}\nforks={repo.forks}\n"
        f"is_fork={repo.is_fork}\nowner={repo.owner_login}\nownership={repo.ownership_type}\n"
        f"topics={repo.topics}\nhomepage={repo.homepage}\nlast_pushed={repo.last_pushed_at}\n"
        f"user_commits={repo.user_commit_count}"
    )
    result = provider.structured(
        system=PROJECT_SYSTEM,
        user=project_prompt(
            meta=meta,
            readme=sanitize_external(repo.readme_excerpt or "", 6000),
            deps=", ".join(repo.dependencies or []),
            file_tree="\n".join(repo.structure or []),
        ),
        fallback=lambda: heuristic,
        temperature=0.2,
    )
    data = result.data if result.is_llm and result.data else heuristic
    merged = {**heuristic, **{k: v for k, v in data.items() if v not in (None, "", [], {})}}
    merged["verified_claims"] = list(heuristic["verified_claims"])
    merged["unverified_claims"] = list(dict.fromkeys([*(heuristic["unverified_claims"]), *(data.get("unverified_claims") or [])]))

    intel = repo.intelligence
    if intel is None:
        intel = ProjectIntelligence(repository_id=repo.id, user_id=profile.user_id if profile else "")
        db.add(intel)

    intel.project_name = str(merged.get("project_name") or repo.name)[:300]
    intel.description = str(merged.get("description") or "")[:4000]
    intel.purpose = str(merged.get("purpose") or "")[:4000]
    intel.technologies = [str(t)[:60] for t in (merged.get("technologies") or [])][:30]
    intel.architecture = str(merged.get("architecture") or "")[:2000]
    intel.features = [str(f)[:300] for f in (merged.get("features") or [])][:15]
    intel.technical_contributions = [str(c)[:400] for c in (merged.get("technical_contributions") or [])][:10]
    intel.business_relevance = str(merged.get("business_relevance") or "")[:1000]
    intel.verified_claims = [str(c)[:400] for c in merged.get("verified_claims") or []][:15]
    intel.unverified_claims = [str(c)[:400] for c in merged.get("unverified_claims") or []][:15]
    intel.ownership_type = repo.ownership_type
    try:
        intel.quality_score = float(merged.get("quality_score") or heuristic["quality_score"])
    except (TypeError, ValueError):
        intel.quality_score = heuristic["quality_score"]
    intel.ai_mode = result.mode
    intel.evidence = [
        {"type": "github_api", "detail": "repository metadata", "url": repo.html_url},
        {"type": "readme", "detail": "README content", "url": f"{repo.html_url}#readme"},
    ]
    if profile:
        profile_skills = {s.name.lower() for s in profile.skills}
        overlap = [t for t in intel.technologies if t.lower() in profile_skills]
        intel.relevance_score = round(min(100, 40 + 12 * len(overlap)), 1) if overlap else 30.0
    vector, _ = embed_text(
        " ".join([intel.project_name, intel.description, intel.purpose, " ".join(intel.technologies), " ".join(intel.features)])
    )
    intel.embedding = vector
    repo.analyzed_at = datetime.now(timezone.utc)
    repo.analysis_status = "analyzed"
    db.flush()
    return intel


def analyze_all_repositories(
    db: Session,
    account: GitHubAccount,
    profile: CandidateProfile,
    limit: int = MAX_ANALYZED_REPOS,
) -> dict[str, Any]:
    stats = {"analyzed": 0, "failed": 0}
    # Only repositories whose evidence has been fetched can be analysed honestly.
    repos = [r for r in account.repositories if not r.is_excluded and not needs_detail(r)]
    repos.sort(key=lambda r: ((r.stars or 0), utc_or_min(r.last_pushed_at)), reverse=True)
    for repo in repos[:limit]:
        try:
            analyze_repository(db, repo, profile)
            stats["analyzed"] += 1
        except Exception as exc:  # pragma: no cover
            logger.exception("analysis failed for %s", repo.full_name)
            repo.analysis_status = "error"
            stats["failed"] += 1
    db.flush()
    return stats


def connect_account(db: Session, user, token_data: dict[str, Any]) -> GitHubAccount:
    token = token_data.get("access_token", "")
    with GitHubClient(token) as client:
        gh_user = client.user()
    login = str(gh_user.get("login") or "")
    account = user.github_account
    if account is None:
        account = GitHubAccount(user_id=user.id, login=login)
        db.add(account)
    account.login = login
    account.github_user_id = str(gh_user.get("id") or "")
    account.avatar_url = str(gh_user.get("avatar_url") or "")[:600]
    account.profile_url = str(gh_user.get("html_url") or "")[:600]
    account.bio = truncate(str(gh_user.get("bio") or ""), 1000)
    account.company = str(gh_user.get("company") or "")[:200]
    account.location = str(gh_user.get("location") or "")[:200]
    account.public_repos = int(gh_user.get("public_repos") or 0)
    account.followers = int(gh_user.get("followers") or 0)
    account.access_token_encrypted = token_data.get("_encrypted")
    account.scopes = str(token_data.get("scope") or "")[:400]
    account.connected_at = datetime.now(timezone.utc)
    account.sync_status = "connected"
    db.flush()
    return account


def disconnect_account(db: Session, account: GitHubAccount) -> None:
    db.delete(account)
    db.flush()
