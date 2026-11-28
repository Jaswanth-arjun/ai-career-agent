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
  Ashby, Hacker News “Who is hiring”, Product Hunt (public feed or GraphQL),
  TechCrunch RSS, GitHub public search, Remotive, Arbeitnow and the YC directory.
  Brave Search is supported as an opt-in keyed source.
- **Website validation** before a company is treated as live: ATS boards,
  company homepages and job pages are fetched and recorded with source URLs.
- **Startup-level hiring state** — `ACTIVE_JOB_FOUND`, `HIRING_SIGNAL_FOUND`,
  `NO_PUBLIC_OPENING_FOUND` or `VERIFICATION_REQUIRED` — separate from the
  per-job status, so a potential fit can never masquerade as a vacancy.
- **Candidate intelligence** from resume PDF/DOCX/TXT, manual entry, LinkedIn PDF
  exports (never scraping) and public GitHub repositories.
- **Hybrid matching** — skills, project evidence, experience/eligibility, role,
  semantic similarity and location, with interpretable sub-scores and an
  explanation for every match.
- **Verified vacancy vs announcement vs potential fit** is stored and displayed
  as three distinct states.
- **Founder discovery** from public team/about pages, with email addresses only
  accepted when publicly listed or explicitly verified by the user.
- **Two email modes** — job-opening and founder-outreach — validated for banned
  generic phrases, placeholders, project grounding and a clear call to action.
- **Mandatory approval** enforced server-side before any send; suppression list
  and duplicate prevention are always applied.
- **Gmail OAuth sending**, with reply detection. A clearly-labelled simulation
  mode exists for local testing and is off by default.
- **Multi-user with strict isolation** — every profile, match, draft, audit entry
  and suppression record is scoped to the owning account.
- **Prompt-injection defence** for all external text (web pages, READMEs, job
  descriptions, PDFs) before it reaches a model.
- **Daily scheduling** via Celery Beat at 08:00 Asia/Kolkata, with a background
  thread fallback when Redis/Celery is unavailable.
- **Deterministic offline mode** when no `OPENAI_API_KEY` is configured: local
  feature-hashing embeddings, rule-based extraction and email writing, all
  flagged as `heuristic`. Nothing is presented as model output when it is not.

---

## Architecture

```
React + Vite + Tailwind (frontend/)
        │  /api (axios, JWT bearer)
        ▼
FastAPI (backend/app)
  ├── api/routes/*          auth, profile, github, startups, jobs, matches,
  │                         founders, emails, gmail, dashboard, settings, admin
  ├── services/*            discovery, research, matching, emails, gmail,
  │                         github, profile, resume/linkedin parsing, pipeline
  ├── models/*              29 SQLAlchemy models
  ├── workers/*             Celery app, tasks + Beat schedule
  └── core/*                config, security, rate limits, time utils
        │
        ├── PostgreSQL + pgvector (production)  /  SQLite (local dev)
        └── Redis + Celery (worker + beat)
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

# SQLite is the default; no database server needed.
cp ../.env.example ../.env        # optional — every value has a working default
alembic upgrade head
uvicorn app.main:app --reload --port 8000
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
```

Real worker/Beat verification without Redis (Windows requires
`pip install -r requirements-dev.txt` for `pywin32`):

```bash
python -m scripts.celery_worker_verify   # separate terminal
python -m scripts.celery_beat_verify     # separate terminal
```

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
| `OPENAI_API_KEY` | Enables LLM extraction, matching explanations and email writing |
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
- Experience scoring reads the posting’s stated requirement and student
  eligibility signals.
- Semantic similarity uses embeddings (OpenAI or local hashing fallback).
- Weights are user-overridable in Settings; every result stores the weights and
  sub-scores used.

Scores are clamped to 0–100 and shown with confidence and supporting evidence.
An LLM never invents a score; it may only rewrite the explanation when an API key
is configured.

---

## Data provenance and honesty rules

| Claim | How it is established |
| --- | --- |
| Verified vacancy | Fetched live from an ATS/public job API; `status=verified_active` |
| Hiring announcement | Hacker News “Who is hiring” or similar; `status=hiring_announcement` |
| Potential fit | Company-level inference with **no** published vacancy; explicitly labelled |
| Verified email | Listed publicly (`public_listed`) or confirmed by the user (`user_verified`) |
| Funding / launches | Only stored when found in fetched source text; otherwise left empty |

- LinkedIn is never scraped or automated. Only a user-provided URL probe and the
  user’s own PDF export are used.
- Emails are never pattern-guessed (`first.last@…` is not generated).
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
├── backend/
│   ├── alembic/                migrations (portable custom types)
│   ├── app/
│   │   ├── api/routes/         13 route modules
│   │   ├── core/               config, security, rate limiting, time utils
│   │   ├── db/                 base types + session
│   │   ├── models/             29 models
│   │   ├── schemas/            request validation
│   │   ├── services/           discovery, research, matching, emails, gmail…
│   │   ├── workers/            Celery app + tasks
│   │   └── main.py             app factory, middleware, health
│   ├── tests/                  95 tests
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/         layout, UI primitives, match cards
│   │   ├── context/            auth, theme, toasts
│   │   ├── hooks/              data loading
│   │   ├── lib/                API client, types, formatting
│   │   └── pages/              16 pages incl. onboarding
│   ├── Dockerfile
│   └── nginx.conf
├── docker-compose.yml
├── .env.example
└── DEVELOPMENT_STATUS.md
```

---

## API surface

All endpoints are under `/api`. Authentication uses a bearer token (also set as
an HTTP-only cookie on login). Main groups:

- `/auth` — register, login, logout, me
- `/profile` — read/update, resume, LinkedIn URL + PDF, skills, preferences, analysis, onboarding
- `/github` — status, OAuth connect/callback, public connect, repositories, analysis, sync, disconnect
- `/startups` — list/filter, detail, discover, manual add, research, save, founders, jobs
- `/jobs` — verified openings, filters, detail, discover
- `/matches` — startup fits, job matches, hidden opportunities, recalculate, status, save
- `/founders` — list, detail, verified email, suppress
- `/emails` — generate, list, detail, edit, approve, batch approve, send, reject, delete, logs
- `/gmail` — status, connect/callback, disconnect, reply check
- `/dashboard` — overview, daily opportunities, notifications, activity
- `/settings` — preferences, integrations, suppression list, account deletion
- `/notifications` — list, mark read
- `/admin` — runs, integrations, stats, audit (admin only)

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
- Founder email discovery only stores what is publicly listed. In the live run,
  43 founders were found and **0 public emails**; no address was guessed, so
  those drafts remain unsendable until a user adds a personally verified one.
- `Docker` was authored but could not be executed in the development sandbox
  (no Docker daemon); local SQLite mode is fully exercised. The same applies to
  PostgreSQL/pgvector runtime validation.
- Real Gmail delivery requires Google OAuth credentials; local tests use the
  explicit simulation mode.

See [`CORE_FEATURE_AUDIT.md`](CORE_FEATURE_AUDIT.md),
[`SOURCE_INTEGRATION_STATUS.md`](SOURCE_INTEGRATION_STATUS.md) and
[`TEST_REPORT.md`](TEST_REPORT.md) for the audit, live source results and test
evidence. [`DEVELOPMENT_STATUS.md`](DEVELOPMENT_STATUS.md) tracks the build state.
