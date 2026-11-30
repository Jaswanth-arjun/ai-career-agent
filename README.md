# AI Career Agent

An end-to-end workspace for early-career candidates: it discovers startups from
public sources, builds a candidate profile from resumes / LinkedIn exports /
public GitHub, scores fit with an interpretable hybrid model, finds founders and
public contact details, and drafts personalised outreach that **never sends
without explicit human approval**.

Built to be honest by construction: no LinkedIn scraping, no guessed email
addresses, no fabricated startups or funding, and every score is labelled a fit
indicator rather than a probability of being hired.

---

## Highlights

- **Startup discovery** from credential-free public APIs: Greenhouse, Lever,
  Ashby, Hacker News â€œWho is hiringâ€, Product Hunt (public feed or GraphQL),
  TechCrunch RSS, GitHub public search, Remotive, Arbeitnow and the YC directory.
  Brave Search is supported as an opt-in keyed source.
- **Website validation** before a company is treated as live: ATS boards,
  company homepages and job pages are fetched and recorded with source URLs.
- **Startup-level hiring state** â€” `ACTIVE_JOB_FOUND`, `HIRING_SIGNAL_FOUND`,
  `NO_PUBLIC_OPENING_FOUND` or `VERIFICATION_REQUIRED` â€” separate from the
  per-job status, so a potential fit can never masquerade as a vacancy.
- **Candidate intelligence** from resume PDF/DOCX/TXT, manual entry, LinkedIn PDF
  exports, the official LinkedIn data export ZIP or pasted profile text (never
  scraping) and public GitHub repositories.
- **Hybrid matching** â€” skills, project evidence, experience/eligibility, role,
  semantic similarity and location, with interpretable sub-scores and an
  explanation for every match.
- **Verified vacancy vs announcement vs potential fit** is stored and displayed
  as three distinct states.
- **Founder discovery** from public team/about pages, with email addresses only
  accepted when publicly listed or explicitly verified by the user.
- **Two email modes** â€” job-opening and founder-outreach â€” validated for banned
  generic phrases, placeholders, project grounding and a clear call to action.
- **Mandatory approval** enforced server-side before any send; suppression list
  and duplicate prevention are always applied.
- **Gmail OAuth sending**, with reply detection. A clearly-labelled simulation
  mode exists for local testing and is off by default.
- **Multi-user with strict isolation** â€” every profile, match, draft, audit entry
  and suppression record is scoped to the owning account.
- **Prompt-injection defence** for all external text (web pages, READMEs, job
  descriptions, PDFs) before it reaches a model.
- **Daily scheduling** via Celery Beat at 08:00 Asia/Kolkata, with a background
  thread fallback when Redis/Celery is unavailable.
- **LLM provider: Bynara** (`BYNARA_API_KEY`, OpenAI-compatible at
  `https://coarena.ai/api/v1`, model `gpt-6-luna`). When the Bynara key is set it
  is used instead of OpenAI; `OPENAI_API_KEY` remains a fallback.
- **Deterministic offline mode** when neither key is configured: local
  feature-hashing embeddings, rule-based extraction and email writing, all
  flagged as `heuristic`. Nothing is presented as model output when it is not.

---

## Architecture

```
React + Vite + Tailwind (frontend/)
        â”‚  /api (axios, JWT bearer)
        â–¼
FastAPI (backend/app)
  â”œâ”€â”€ api/routes/*          auth, profile, github, startups, jobs, matches,
  â”‚                         founders, emails, gmail, dashboard, settings, admin
  â”œâ”€â”€ services/*            discovery, research, matching, emails, gmail,
  â”‚                         github, profile, resume/linkedin parsing, pipeline
  â”œâ”€â”€ models/*              29 SQLAlchemy models
  â”œâ”€â”€ workers/*             Celery app, tasks + Beat schedule
  â””â”€â”€ core/*                config, security, rate limits, time utils
        â”‚
        â”œâ”€â”€ PostgreSQL + pgvector (production)  /  SQLite (local dev)
        â””â”€â”€ Redis + Celery (worker + beat)
```

The database layer is portable: `GUID`, `JSONType` and `EmbeddingType` compile
to native PostgreSQL types (`uuid`, `jsonb`, `vector`) and to text/JSON on
SQLite. Semantic similarity uses pgvector on PostgreSQL and an exact Python
cosine scan elsewhere, so behaviour is identical in both environments.

---

## Quick start (local, no Docker)

### Backend

```bash
cd backend
python -m venv ../.venv
# Windows: ..\.venv\Scripts\activate
# macOS/Linux: source ../.venv/bin/activate
pip install -r requirements.txt

# PostgreSQL (local service). Create the role/database once:
#   CREATE ROLE career LOGIN PASSWORD 'career';
#   CREATE DATABASE career_agent OWNER career;
# SQLite also works: set DATABASE_URL=sqlite:///./data/career_agent.db
cp ../.env.example ../.env        # optional â€” every value has a working default
alembic upgrade head              # on a DB already created by init_db: alembic stamp head
# Move existing SQLite data into PostgreSQL:
python -m scripts.copy_to_postgres --source sqlite:///./data/career_agent.db \
    --target postgresql+psycopg://career:career@127.0.0.1:5432/career_agent
uvicorn app.main:app --reload --port 8000

# From the repo root (the command above only works inside backend/):
python serve.py
```

- API docs: <http://localhost:8000/api/docs>
- Health: <http://localhost:8000/api/health>

### Frontend

```bash
cd frontend
npm install
npm run dev
```

- UI: <http://localhost:5173> (Vite proxies `/api` to port 8000)

### Tests

```bash
cd backend
python -m pytest -q
```

The suite uses a throwaway SQLite database, disables live discovery and enables
Gmail simulation; no network or credentials are required.

Live source and pipeline checks (real network, opt-in):

```bash
python -m scripts.source_healthcheck
python -m scripts.run_live_discovery --research-limit 6 --search "AI"
python -m scripts.evidence_query
python -m scripts.schema_drift      # ORM models vs the migrated database
python -m scripts.db_state          # row counts and hiring-status mix
python -m scripts.run_records       # discovery run history
python -m scripts.repair_stuck_runs # close runs left 'running' by a crash
```

Real worker/Beat verification without Redis (Windows requires
`pip install -r requirements-dev.txt` for `pywin32`):

```bash
python -m scripts.celery_worker_verify   # separate terminal
python -m scripts.celery_beat_verify     # separate terminal

# One command: real Beat + worker + live discovery on an isolated database.
python -m scripts.celery_scheduler_live_verify
```

`celery_worker_verify` / `celery_beat_verify` run with live discovery **off** by
default (fast plumbing check). Export `CELERY_VERIFY_LIVE_DISCOVERY=1` to let a
scheduled run perform real network discovery.

---

## Docker Compose (PostgreSQL + pgvector, Redis, Celery)

```bash
cp .env.example .env
# set SECRET_KEY (and any API keys you have)
docker compose up --build
```

Services: `db` (pgvector), `redis`, `backend` (runs Alembic on start), `worker`,
`beat`, `frontend` (nginx). UI at <http://localhost:5173>, API at
<http://localhost:8000>.

---

## Configuration

Everything is environment-driven; see [`.env.example`](.env.example) for the full
list. The most important values:

| Variable | Purpose |
| --- | --- |
| `SECRET_KEY` | JWT signing **and** derivation of the OAuth token-vault key |
| `ENCRYPTION_KEY` | Optional separate key for encrypted OAuth tokens |
| `DATABASE_URL` | `sqlite:///...` locally, `postgresql+psycopg://...` in production |
| `BYNARA_API_KEY` | Preferred LLM: extraction, matching explanations and email writing |
| `BYNARA_BASE_URL` | Defaults to `https://coarena.ai/api/v1` |
| `BYNARA_MODEL` | Defaults to `gpt-6-luna` |
| `BYNARA_EMBEDDING_MODEL` | Optional; empty means local feature-hashing vectors (reported by the API) |
| `OPENAI_API_KEY` | Fallback LLM, used only when `BYNARA_API_KEY` is empty |", "allowMultiple
| `GITHUB_CLIENT_ID/SECRET` | Enables GitHub OAuth (public-username mode needs neither) |
| `GOOGLE_CLIENT_ID/SECRET` | Enables Gmail OAuth sending and reply detection |
| `GMAIL_SIMULATION` | Local-only simulated sends, tagged and never presented as real |
| `ENABLE_LIVE_DISCOVERY` | Turn public-source discovery on/off |
| `GREENHOUSE_BOARDS`, `LEVER_COMPANIES`, `ASHBY_ORGS` | Comma-separated public board tokens |

OAuth callbacks:

- GitHub: `http://localhost:8000/api/github/callback`
- Gmail: `http://localhost:8000/api/gmail/callback`

No credential is ever sent to the frontend. Settings endpoints expose only
booleans such as `configured` and `connected`.

---

## How matching works

Each match is a weighted sum of interpretable sub-scores:

```
job match   = 0.25 skills + 0.20 projects + 0.20 experience
            + 0.15 role + 0.10 semantic + 0.10 location
startup fit = 0.25 skills + 0.25 projects + 0.20 product
            + 0.15 contribution + 0.10 experience + 0.05 location
```

- Skills are canonicalised against a ~150-skill taxonomy.
- Projects come only from repositories the candidate actually owns/contributed
  to; forked work is labelled and authorship is not claimed.
- Experience scoring reads the postingâ€™s stated requirement and student
  eligibility signals.
- Semantic similarity uses embeddings (OpenAI or local hashing fallback).
- Weights are user-overridable in Settings; every result stores the weights and
  sub-scores used.

Scores are clamped to 0â€“100 and shown with confidence and supporting evidence.
An LLM never invents a score; it may only rewrite the explanation when an API key
is configured.

---

## Data provenance and honesty rules

| Claim | How it is established |
| --- | --- |
| Verified vacancy | Fetched live from an ATS/public job API; `status=verified_active` |
| Hiring announcement | Hacker News â€œWho is hiringâ€ or similar; `status=hiring_announcement` |
| Potential fit | Company-level inference with **no** published vacancy; explicitly labelled |
| Verified email | Listed publicly (`public_listed`) or confirmed by the user (`user_verified`) |
| Funding / launches | Only stored when found in fetched source text; otherwise left empty |

- LinkedIn is only read from data the user owns: a saved profile URL scanned with
  the userâ€™s own `li_at` session cookie (stored Fernet-encrypted), their official
  data export ZIP, or profile text they paste. Nothing is collected anonymously.
- Emails are never pattern-guessed (`first.last@â€¦` is not generated).
- If a public source fails, the run records the failure; it does not fabricate
  results.
- Simulated sends are tagged `simulated:` and surfaced as simulated in the UI.

---

## Security

- Bcrypt password hashing, JWT access tokens with a rotating `token_version`.
- OAuth access/refresh tokens encrypted at rest with Fernet (key derived from
  `SECRET_KEY` or `ENCRYPTION_KEY`).
- OAuth `state` tokens are signed, short-lived and provider-bound.
- Per-IP rate limiting on auth and API routes.
- Security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`,
  `Permissions-Policy`, HSTS in production).
- Upload validation (size, extension, readable text) and no execution of
  downloaded content.
- Secret-looking repository files (`.env`, keys, credentials) are never
  requested.
- Prompt-injection patterns in external text are neutralised and wrapped in
  explicit `UNTRUSTED_*` blocks.

---

## Project layout

```
ai-career-agent/
â”œâ”€â”€ backend/
â”‚   â”œâ”€â”€ alembic/                migrations (portable custom types)
â”‚   â”œâ”€â”€ app/
â”‚   â”‚   â”œâ”€â”€ api/routes/         13 route modules
â”‚   â”‚   â”œâ”€â”€ core/               config, security, rate limiting, time utils
â”‚   â”‚   â”œâ”€â”€ db/                 base types + session
â”‚   â”‚   â”œâ”€â”€ models/             29 models
â”‚   â”‚   â”œâ”€â”€ schemas/            request validation
â”‚   â”‚   â”œâ”€â”€ services/           discovery, research, matching, emails, gmailâ€¦
â”‚   â”‚   â”œâ”€â”€ workers/            Celery app + tasks
â”‚   â”‚   â””â”€â”€ main.py             app factory, middleware, health
â”‚   â”œâ”€â”€ tests/                  126 tests
â”‚   â”œâ”€â”€ Dockerfile
â”‚   â””â”€â”€ requirements.txt
â”œâ”€â”€ frontend/
â”‚   â”œâ”€â”€ src/
â”‚   â”‚   â”œâ”€â”€ components/         layout, UI primitives, match cards
â”‚   â”‚   â”œâ”€â”€ context/            auth, theme, toasts
â”‚   â”‚   â”œâ”€â”€ hooks/              data loading
â”‚   â”‚   â”œâ”€â”€ lib/                API client, types, formatting
â”‚   â”‚   â””â”€â”€ pages/              16 pages incl. onboarding
â”‚   â”œâ”€â”€ Dockerfile
â”‚   â””â”€â”€ nginx.conf
â”œâ”€â”€ docker-compose.yml
â”œâ”€â”€ .env.example
â””â”€â”€ DEVELOPMENT_STATUS.md
```

---

## API surface

All endpoints are under `/api`. Authentication uses a bearer token (also set as
an HTTP-only cookie on login). Main groups:

- `/auth` â€” register, login, logout, me
- `/profile` â€” read/update, resume, LinkedIn URL + PDF, skills, preferences, analysis, onboarding
- `/github` â€” status, OAuth connect/callback, public connect, repositories, analysis, sync, disconnect
- `/startups` â€” list/filter, detail, discover, manual add, research, save, founders, jobs
- `/jobs` â€” verified openings, filters, detail, discover
- `/matches` â€” startup fits, job matches, hidden opportunities, recalculate, status, save
- `/founders` â€” list, detail, verified email, suppress
- `/emails` â€” generate, list, detail, edit, approve, batch approve, send, reject, delete, logs
- `/gmail` â€” status, connect/callback, disconnect, reply check
- `/dashboard` â€” overview, daily opportunities, notifications, activity
- `/settings` â€” preferences, integrations, suppression list, account deletion
- `/notifications` â€” list, mark read
- `/admin` â€” runs, integrations, stats, audit (admin only)

Full interactive docs at `/api/docs`.

---

## Known limitations

- Default public board tokens can go stale when a company switches ATS; failed
  tokens are reported in the run summary rather than hidden. Extend via `.env`.
- The YC Algolia key rotates. The source is disabled by default; set a current
  `YC_ALGOLIA_API_KEY` and `ENABLE_SOURCE_YC_DIRECTORY=true` to use it. A live
  test on 2026-11-28 retrieved 50 YC companies with the key published by
  ycombinator.com.
- Product Hunt products and GitHub organizations are **discovery signals**, not
  verified companies. They are stored as unverified until a website is checked.
- TechCrunch is parsed conservatively for funding/launch headlines only; a quiet
  news window can legitimately return zero companies.
- Brave Search is implemented but reports `not configured` without
  `BRAVE_SEARCH_API_KEY`.
- Founder email discovery only stores what is publicly listed. In the latest
  live run, 80 founders were found and **0 public emails**; no address was
  guessed, so those drafts remain unsendable until a user adds a personally
  verified one.
- `Docker` was authored but could not be executed in the development sandbox
  (no Docker daemon).
- PostgreSQL **is** exercised (see `FOUNDER_DISCOVERY_AUDIT.md`): migrations,
  30-table data copy, and founder discovery writes were verified against a local
  PostgreSQL 18 server. That server has no pgvector extension, so embeddings run
  in JSONB mode (`PGVECTOR_ENABLED=false`); the `vector` type path is unverified.
- Real Gmail delivery requires Google OAuth credentials; local tests use the
  explicit simulation mode.

See [`CORE_FEATURE_AUDIT.md`](CORE_FEATURE_AUDIT.md),
[`SOURCE_INTEGRATION_STATUS.md`](SOURCE_INTEGRATION_STATUS.md) and
[`PHASE2_ACCEPTANCE_REPORT.md`](PHASE2_ACCEPTANCE_REPORT.md) for the Phase 2 acceptance results and blockers.
[`FOUNDER_DISCOVERY_VALIDATION_REPORT.md`](FOUNDER_DISCOVERY_VALIDATION_REPORT.md) for the 20-startup live founder-discovery validation (two passes, live sources, persisted database evidence).
[`DEVELOPMENT_STATUS.md`](DEVELOPMENT_STATUS.md) tracks the build state.
