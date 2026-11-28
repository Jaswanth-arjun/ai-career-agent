# CORE_FEATURE_AUDIT

_Date: 2026-11-28. This audit is based on reading the code and then **executing**
it: `pytest`, live connector calls against public APIs, two real discovery runs,
a live Celery Beat + worker run, a schema-vs-models comparison and the running
API. No row below is marked working from code inspection alone._

## Method

1. Read the backend services, models, routes, workers and the frontend client.
2. Ran the backend test suite.
3. Ran `scripts/source_healthcheck.py` (every connector, real network).
4. Ran `scripts/run_live_discovery.py` twice (full pipeline, real network).
5. Ran `scripts/celery_scheduler_live_verify.py` (Beat + worker + live discovery
   against an isolated database).
6. Ran `scripts/schema_drift.py` (ORM models vs live database columns).
7. Booted the API (`uvicorn`) and exercised `/api/auth/*`, `/api/dashboard/*`,
   `/api/startups`, `/api/matches`.

## Feature status

| # | Feature | Existing implementation | Missing / broken (found this pass) | Required fixes applied | Test status |
| --- | --- | --- | --- | --- | --- |
| 1 | Automatic startup discovery | 11 connector families in `services/discovery/sources.py` (Greenhouse, Lever, Ashby, HN "Who is hiring", Product Hunt, TechCrunch, GitHub, Remotive, Arbeitnow, YC Algolia, Brave Search) | Nothing missing at the connector level; the *persistence* path was broken (see #12) | â€” | **Live: 16/16 configured sources returned data or a valid empty result** |
| 2 | Y Combinator directory | Algolia connector, disabled by default | Key rotates; source off unless `YC_ALGOLIA_API_KEY` is set | Documented; not re-tested today (needs a current key) | **Implemented; waits for key** |
| 3 | Product Hunt | Public Atom feed + optional GraphQL token | â€” | â€” | **Live: 15 products** |
| 4 | TechCrunch RSS | Funding/launch-only parser | Current feed window contained no matching headline | â€” | **Live: 0 companies (correctly not fabricated)** |
| 5 | GitHub discovery | Public repository search, organizations preferred | Results are noisy (personal repos, OSS projects) | Marked `unverified`; never described as hiring | **Live: 9 organizations** |
| 6 | Search API | Brave Search connector | Requires `BRAVE_SEARCH_API_KEY` | Reports `skipped / not configured` | **Live: skipped, honest** |
| 7 | Website validation | `research_startup` fetches homepage, resolves ATS â†’ real domain | â€” | â€” | **Live: 5 websites researched, 1 failure recorded** |
| 8 | Job discovery | ATS APIs + aggregators + HN announcements | â€” | Stale postings closed when absent from the board response | **Live: 249 jobs discovered, 0 created / 249 updated (dedupe)** |
| 9 | Job verification | `status=verified_active`, `verification_method=ats_api`, `last_verified_at`, `source_url` | â€” | â€” | **Live: 274 verified_active rows in DB** |
| 10 | Four startup hiring states | `ACTIVE_JOB_FOUND` / `HIRING_SIGNAL_FOUND` / `NO_PUBLIC_OPENING_FOUND` / `VERIFICATION_REQUIRED` | A model-field refactor had renamed two states and broken 2 tests | Restored the four required values; kept the new evidence log | **Unit + live verified** |
| 11 | Opening-check evidence | `opening_checks` field + `record_opening_check()` existed | **Wired to nothing** â€” no check was ever recorded | Wired into homepage, careers-page and ATS check paths with source, URL, outcome, timestamp | **3 new tests; live: 10 companies with recorded checks** |
| 12 | Persistence of discovered data | `upsert_startup` / `upsert_job` | **Every live upsert failed**: `no such column: startup_companies.opening_checks` â€” models had 26 columns that no migration created | Two migrations added; drift guard test + diagnostic script | **Fixed; live run then created 4 and updated 108 companies** |
| 13 | Hidden opportunity detection | `potential_fit` scoring, contributions, evidence, disclaimer | â€” | â€” | **Live: 98 `potential_fit` matches persisted** |
| 14 | Candidate-specific matching | Resume/LinkedIn/GitHub/skills/projects + hybrid weights | â€” | â€” | **Scenario G test + 164 startup / 228 job matches for the live user** |
| 15 | Founder discovery | Team/about pages, verbatim-name guard, public-email-only rule | â€” | â€” | **Live: 20 founders found in one run; 80 in DB; 0 guessed emails** |
| 16 | Personalized email generation | Two modes, banned phrases, grounding, approval gate | â€” | â€” | **10 drafts in DB (9 draft, 1 approved), 1 with a verified recipient** |
| 17 | Mandatory approval before send | Server rejects send unless `approved` | â€” | â€” | **Tests cover approve/send/reject** |
| 18 | Daily scheduling | Celery Beat, 08:00 `Asia/Kolkata` | Prior "scheduler verified" evidence ran with `ENABLE_LIVE_DISCOVERY=false`, so no external work happened | Added live-mode verification driver; proven below | **Live: Beat fired every 10 s; worker ran real discovery** |
| 19 | Discovery run record | id, start/finish, duration, counters, source summary, errors | Interrupted runs stayed `running` forever | `scripts/repair_stuck_runs.py` | **Verified; 2 orphan runs closed** |
| 20 | Duplicate prevention | Domain/slug company upsert, `(source, external_id)` job upsert, email dedupe key | â€” | â€” | **Live: second run created 0 companies, 0 jobs** |
| 21 | Multi-user isolation | User-scoped tables and route ownership checks | â€” | â€” | **Tests (`test_isolation`, Scenario G)** |
| 22 | Test-config determinism | `conftest.py` env setup | Tests inherited the developer's `.env`, so 3 OAuth tests flipped to "configured" | Provider credentials cleared explicitly in `conftest.py` | **126 passed** |
| 23 | PostgreSQL + pgvector | Portable column types, migrations | Not executed here (no PostgreSQL server) | â€” | **Migration applies on SQLite; Postgres unverified** |

## Bugs found and fixed in this pass

1. **Schema drift broke every live write.** `startup_companies.opening_checks`,
   26 columns in total across `startup_companies`, `founders`, `email_drafts`,
   `candidate_startup_matches` and `candidate_job_matches` existed in the models
   but in no migration. A live run failed in 65 s with
   `sqlite3.OperationalError: no such column: startup_companies.opening_checks`.
   Fixed by migrations `9b1f2c7d4a55` and `4e8a1f6c2d90`. The suite never caught
   this because `conftest.py` builds tables with `Base.metadata.create_all`,
   which cannot detect a missing migration â€” `tests/test_migrations.py` now
   applies the real chain to a fresh database and compares every column.
2. **`record_opening_check` was dead code.** The evidence log existed but nothing
   called it, so a `NO_PUBLIC_OPENING_FOUND` verdict had no supporting record.
   Now every homepage, careers-page and ATS check appends
   `{source, url, outcome, checked_at}`.
3. **A half-applied status rename.** The in-progress refactor introduced
   `PUBLIC_HIRING_SIGNAL_FOUND` / `VERIFICATION_INCOMPLETE` and dropped the four
   values the brief specifies, failing 2 tests. The brief's four names are now
   canonical (the newer names remain as aliases), and `refresh_hiring_status`
   treats `checked=True` as a completed successful check unless the caller
   reports an unparsable result.
4. **Scheduling evidence was overstated.** `celery_worker_verify` and
   `celery_beat_verify` forced `ENABLE_LIVE_DISCOVERY=false`, producing 1.3 ms
   "completed" runs with `sources_checked=0`. Scheduling was proven; discovery
   through the scheduler was not. `CELERY_VERIFY_LIVE_DISCOVERY=1` and
   `scripts/celery_scheduler_live_verify.py` now prove the real path.
5. **Tests depended on local secrets.** With a developer `.env` present, three
   OAuth tests failed. `conftest.py` now clears provider credentials.
6. **Orphaned `running` runs.** A killed process left rows at `running`.
   `scripts/repair_stuck_runs.py` closes them (the housekeeping task did this
   only after two hours).

## Remaining limitations (honest)

- **Founder emails: 0 of 80.** Team pages publish no personal addresses. Nothing
  is guessed, so those drafts keep an empty recipient and cannot be approved or
  sent. One live draft does have a verified recipient.
- **Brave Search is not connected.** `BRAVE_SEARCH_API_KEY` is unset; the source
  reports `skipped`, which is the correct behaviour.
- **YC directory is off by default** because its public Algolia key rotates.
- **TechCrunch returned 0 companies** on today's feed window. The connector is
  real; it refuses to invent companies from unrelated headlines.
- **A known website-resolution weakness:** for Greenhouse boards the "company
  domain" inference can pick a CDN host (e.g. `b.stripecdn.com`, HTTP 403) when
  the board page links it most often. That only affects enrichment, never the
  verified ATS job data.
- **PostgreSQL is running; pgvector is the blocker.** The `career` role and
  `career_agent` database were provisioned, but PostgreSQL 18 on this machine
  does not have the `vector` extension, so the PostgreSQL migration/embedding
  columns cannot be created yet. Local development remains on SQLite; production
  configuration refuses SQLite and requires Redis/PostgreSQL.
- **Redis, Docker, real GitHub OAuth and real Gmail sending were not executed**
  (no daemon/credentials). The Celery filesystem broker was used instead.

## Test status

- Backend: **126 passed** (`python -m pytest -q`).
- Alembic: chain applies cleanly to head `4e8a1f6c2d90`; models and database
  match (0 differences).
- Frontend: TypeScript + Vite production build succeeds (1668 modules).
- Live connectors: 16 reachable sources, 0 failures, 1 skipped (Brave).
- Live discovery: run `74091a01` â€” 604 s, 17 sources, 0 failed, 112 companies
  (0 created / 112 updated), 249 jobs (0 created / 249 updated), research 5 ok
  / 1 failed / 20 founders, matching 142 startup + 222 job matches.
- Live scheduler: run `e9f355db` â€” Beat fired every 10 s, worker executed a real
  run (2 sources, 1 company created, 25 jobs) in 67 s.
