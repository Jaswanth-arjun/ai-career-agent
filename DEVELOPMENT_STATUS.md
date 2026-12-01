# Development Status

_Last updated: 2026-11-29 (20-startup founder-discovery validation)._

## Summary

The pipeline is implemented and was executed end to end today: real connectors
fetched live data, the results were persisted, companies were researched,
founders discovered, candidates matched, and a real Celery Beat + worker run
performed scheduled discovery with live network access. A 20-startup,
two-pass live founder-discovery validation also ran end to end (21 founder /
leadership rows persisted, 0 duplicates on the second pass). The backend suite
passes (141 tests) and the API serves the discovered data.

| Area | Status |
| --- | --- |
| Backend API (74 documented routes) | âœ… running, health OK |
| Database models (30 tables) | âœ… match the migrated schema |
| Alembic migrations | âœ… head `5f9c2a1b3d70`; drift check reports 0 differences |
| Backend tests | âœ… 141 passed |
| Frontend build | âœ… TypeScript + Vite (1668 modules) |
| Live connector healthcheck | âœ… 16 sources, 0 failures, 1 skipped (Brave) |
| Live discovery run | âœ… 604 s, 112 companies deduped, 249 jobs |
| Live scheduler run (Beat + worker) | âœ… real discovery executed |
| Docker Compose | âš ï¸ authored, not executed (no Docker daemon) |
| Real Gmail send | âš ï¸ requires Google OAuth credentials |
| Real GitHub OAuth | âš ï¸ requires client credentials; public mode verified |
| PostgreSQL / pgvector runtime | â›” blocked: `.env` targets Postgres, role `career` missing |

## What changed in this verification pass

1. **Fixed a schema bug that broke every live write.** 26 columns declared in the
   models had no migration, so a real discovery run failed with
   `no such column: startup_companies.opening_checks`. Added migrations
   `9b1f2c7d4a55` and `4e8a1f6c2d90`.
2. **Added a migration guard.** `tests/test_migrations.py` applies the real
   Alembic chain to a fresh database and compares every table and column with the
   models. The previous suite could not catch this because fixtures use
   `create_all`. `scripts/schema_drift.py` does the same check on demand.
3. **Wired the opening-check evidence log.** `record_opening_check()` existed but
   was called nowhere. Homepage, careers-page and ATS checks now record
   `{source, url, outcome, checked_at}`, so a `NO_PUBLIC_OPENING_FOUND` verdict
   has evidence behind it (3 new tests).
4. **Restored the four required hiring states** after an in-progress rename had
   changed two of them and broken 2 tests; the newer names remain as aliases.
5. **Made scheduler verification honest.** `celery_worker_verify` /
   `celery_beat_verify` forced `ENABLE_LIVE_DISCOVERY=false`, so the earlier
   "scheduled runs executed" evidence contained no external work. Added
   `CELERY_VERIFY_LIVE_DISCOVERY=1` and
   `scripts/celery_scheduler_live_verify.py`; it now passes with real HTTP calls.
6. **Isolated the test suite from local secrets.** A presence of a developer
   `.env` flipped three OAuth tests; `conftest.py` now clears provider
   credentials.
7. **Added `scripts/repair_stuck_runs.py`** for runs left `running` by an
   interrupted process (two were closed).

## What changed in the 20-startup founder-validation pass (2026-11-29)

1. **Separated verification axes.** Founders now store identity, designation,
   profile and email grades independently, plus the extraction method
   (`llm`/`heuristic`) and a per-run page-fetch log with HTTP status, error and
   timestamp. Migration `5f9c2a1b3d70`.
2. **Removed false-positive founder sources.** Product titles (`GTM Co-Founder`),
   role phrases (`Thermal Energy Storage Expert`), leading articles (`The GTM`),
   advisors/investors under their own headings, and customer testimonials whose
   byline names another company (`CTO at Agridigital`, `CEO of PCH Mutual RRG`)
   are no longer stored. A model-supplied `byline_company` cannot override the
   deterministic byline parser.
3. **Stopped founder flapping.** A pipeline-owned row is pruned only when the
   fetched pages no longer evidence it; a mere extraction miss (model recall
   variance) keeps the row. This prevented the same person being deleted and
   re-inserted between passes.
4. **Fixed email provenance.** Role mailboxes (`founders@…`, `press@…`) are
   generic: they are stored at company level as `unverified_email`, never as a
   named person's verified address, and a stale pipeline email is cleared on
   re-verification.
5. **Added measured provider usage.** `ai_call_stats()` counts provider chat
   requests, successes/failures, structured LLM vs fallback calls, and token
   usage, so reports state real usage instead of estimates.
6. **Added checkpointing and fresh-process verification.** The validation
   harness writes evidence after every startup, and
   `scripts/founder_persistence_check.py` re-reads every founder row in a new
   process to prove persistence.

## Verified evidence

```
$ python -m pytest -q
141 passed in 24.93s

$ python -m scripts.founder_validation_20
run 75cfff22  completed  364 s  20 startups, 2 passes
13 startups with founders, 21 rows, 9 new / 15 pre-existing / 3 pruned
36 structured LLM calls, 0 fallbacks, 0 errors
pass 2: 0 created, 0 removed, 20/20 ID sets stable

$ python -m scripts.schema_drift
schema matches models

$ python -m scripts.run_live_discovery --research-limit 6 --search "AI"
run 74091a01  completed  604 s  17 sources, 0 failed, 1 skipped
112 companies (0 created / 112 updated) Â· 249 jobs (0 created / 249 updated)
research: 5 ok, 1 failed, 20 founders Â· matching: 142 startup, 222 job matches

$ python -m scripts.celery_scheduler_live_verify
RESULT: PASS â€” Beat fired every 10 s; worker ran a real run
(2 sources, 1 company created, 25 jobs, 67 s)

$ npm run build   (frontend)
âœ“ built in 4.54s
```

Database after the run: 173 startups, 290 jobs, 80 founders, 164 startup
matches, 228 job matches, 10 email drafts.

## Local database / service configuration

PostgreSQL 18 is running on `127.0.0.1:5432`. The `career` role and
`career_agent` database were provisioned with `scripts/provision_postgres.py`.
The PostgreSQL cut-over is still **blocked by pgvector**: this server does not
have the `vector` extension installed, so `CREATE EXTENSION vector` fails and the
PostgreSQL migration cannot create the embedding columns.

Local development therefore remains on SQLite (`DATABASE_URL=sqlite:///./data/career_agent.db`),
which is correct for development. A production start with SQLite is refused by
`settings.enforce_production_requirements()`.

To finish PostgreSQL + pgvector on this machine:

```sql
-- install the pgvector extension for PostgreSQL 18 first, then:
\c career_agent
CREATE EXTENSION IF NOT EXISTS vector;
```

```bash
cd backend && alembic upgrade head
```

Redis is not installed/running, and Docker Desktop cannot be started in this
environment (service requires administrator). The Celery worker/Beat were
verified with the filesystem broker; production Redis remains blocked.

## Known issues / follow-ups

1. **Founder emails depend on what each startup publishes.** The daily pipeline
   now re-checks matched startups and reads personal addresses published on the
   company site or a registry page (YC company descriptions often carry one).
   Startups that publish only a role mailbox or contact form still have no
   personal address; nothing is guessed. The Founder Contacts screen accepts a
   personally verified address.
2. **Brave Search is not configured.** Set `BRAVE_SEARCH_API_KEY` to enable it;
   until then the source reports `skipped`.
3. **YC directory is disabled by default.** Its public Algolia key rotates;
   supply a current one.
4. **Aggregator-sourced companies are labelled too strongly.** A company first
   seen through an Arbeitnow/Remotive listing is stored with
   `verification_status = verified_live`, because the *job* was live at fetch
   time. That over-claims: only the aggregator was verified, not the company
   site. The per-job provenance (`verification_method = aggregator_api`) is
   correct. Fix planned: map aggregator sources to `verified_source` and reserve
   `verified_live` for official ATS boards.
5. **Website inference can pick a CDN.** For Greenhouse boards the "company
   domain" heuristic may select a CDN host (e.g. `b.stripecdn.com`, 403). This
   affects enrichment only, never ATS-verified job data.
6. **TechCrunch produced 0 companies today** (feed window), by design rather than
   by fabrication.
7. **Docker, PostgreSQL, Redis, real GitHub OAuth and real Gmail sending** remain
   unexecuted here; SQLite and Celery's filesystem broker were used instead.
7. **`.env` is now present locally** (it contains real provider keys). Keep it out
   of version control; `.env.example` documents every variable.

## Useful commands

```bash
# Backend
cd backend
alembic upgrade head
uvicorn app.main:app --reload --port 8000
python -m pytest -q

# Diagnostics and live checks
python -m scripts.schema_drift                 # models vs database columns
python -m scripts.db_state                     # row counts and status mix
python -m scripts.run_records                  # discovery run history
python -m scripts.source_healthcheck           # every connector, real network
python -m scripts.run_live_discovery --research-limit 6 --search "AI"
python -m scripts.celery_scheduler_live_verify # Beat + worker + live discovery
python -m scripts.repair_stuck_runs            # close interrupted runs

# Frontend
cd frontend && npm run dev && npm run build
```
