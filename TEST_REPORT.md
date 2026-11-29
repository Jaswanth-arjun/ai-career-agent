# TEST REPORT

_Every result below comes from a command executed in this workspace on
2026-11-29. Nothing here is inferred from reading code._

**Database note:** the live runs and API checks in this report ran against SQLite.
PostgreSQL 18 is running and the `career` role/database were provisioned, but the
`vector` (pgvector) extension is missing on this server, so the PostgreSQL
cut-over is blocked. Local development remains on SQLite; production refuses
SQLite by configuration guard. See `PHASE2_ACCEPTANCE_REPORT.md` for the exact
blocker list.

## 1. Automated backend suite

```bash
cd backend
python -m pytest -q
```

```
141 passed in 24.93s
```

| Test file | What it proves |
| --- | --- |
| `test_auth.py` | registration, login, duplicate email, weak passwords, token revocation |
| `test_profile.py` | resume PDF/DOCX/TXT parsing, LinkedIn export parsing, manual profile, preferences |
| `test_github.py` | dependency parsing, ownership, repository sync, public connect, disconnect |
| `test_discovery.py` | idempotent upserts, Greenhouse/Lever payload parsing, failure reporting without fabrication, source registry |
| `test_research.py` | website/ATS resolution, hiring-status transitions, stale-job closure |
| `test_opening_checks.py` *(new)* | a "no openings" verdict requires recorded evidence; a failed fetch must not become "no openings"; the log is capped at 40 |
| `test_migrations.py` *(new)* | `alembic upgrade head` on a fresh database produces every table and column the models declare |
| `test_matching.py` | bounded deterministic scores, project evidence, hidden-opportunity flagging |
| `test_emails.py` | banned phrases, placeholders, verified-recipient gate, mandatory approval, suppression, duplicate prevention, simulated send |
| `test_core_scenarios.py` | acceptance Scenarios Aâ€“G |
| `test_isolation.py` | cross-user 404s, per-account settings and suppression, scoped deletion |
| `test_dashboard.py` | real aggregates, daily opportunities, notifications |
| `test_security.py` | prompt-injection neutralisation, token vault, OAuth state, headers |
| `test_founder_discovery.py` | live-page founder grading, evidence excerpts, no-placeholder `NOT_FOUND`, duplicate prevention, email statuses, advisory/investor and testimonial exclusion, role-phrase/product-title rejection, keep-on-recall-miss and prune-on-evidence-loss |
| `test_ai_provider_selection.py` | Bynara → OpenAI → heuristics selection, local-hash embeddings fallback, measured provider usage counters |

### New regression tests added in this pass

- `test_migrations.py` â€” the failure it guards against actually happened: 26
  model columns had no migration, so every live upsert raised
  `no such column`. `create_all`-based fixtures could never catch it.
- `test_opening_checks.py` â€” three tests for the evidence trail and for the rule
  that a failed check must never be reported as "no public opening found".

## 2. Database migration and schema

```bash
alembic upgrade head      # -> 5f9c2a1b3d70
python -m scripts.schema_drift
```

```
schema matches models
```

Before this pass the same script reported **24** missing columns, and a live
discovery run failed with `no such column: startup_companies.opening_checks`.
Two migrations were added: `9b1f2c7d4a55` (contact/quality/opening-check columns)
and `4e8a1f6c2d90` (job-match role family and location eligibility).

## 3. Acceptance scenarios Aâ€“G

| Scenario | Test | Result |
| --- | --- | --- |
| A. Startup with an active job | `test_scenario_a_active_job_and_job_application_email` | **Pass** â€” job match persisted; email cites the real job title and the candidate's project; approval required; simulated send succeeds |
| B. Startup without a vacancy | `test_scenario_b_no_vacancy_potential_fit_and_founder_email` | **Pass** â€” `potential_fit`, no vacancy claim, company-grounded outreach |
| C. Irrelevant startup | `test_scenario_c_irrelevant_startup_low_score_no_auto_email` | **Pass** â€” score < 40, no email auto-generated |
| D. Duplicate startup | `test_scenario_d_duplicate_startup_and_duplicate_outreach` | **Pass** â€” one canonical company, both source rows retained, one draft, second send blocked |
| E. Unavailable founder email | `test_scenario_e_unavailable_founder_email_db` | **Pass** â€” empty recipient, approval raises, sending disabled |
| F. Daily discovery | `test_scenario_f_scheduler_and_task_wiring` + live run (Â§6) | **Pass** â€” schedule is 08:00 `Asia/Kolkata`; task executed live with real network calls |
| G. Multi-user isolation | `test_scenario_g_candidate_specific_matching_and_isolation` | **Pass** â€” Python profile prefers the Python company, Java profile prefers the Java company; rows isolated |

## 4. Live connector healthcheck

```bash
python -m scripts.source_healthcheck
```

16 sources checked, **0 failures**, 1 skipped.

| Source | OK | Companies | Jobs | Evidence |
| --- | --- | --- | --- | --- |
| greenhouse:stripe | yes | 1 | 10 | "Account Executive, AI Sales", "Abuse Investigator" |
| greenhouse:vercel | yes | 1 | 10 | "Account Executive, Commercial" |
| greenhouse:figma | yes | 1 | 10 | "Account Executive, Enterprise (Bengaluru, India)" |
| greenhouse:airtable | yes | 1 | 7 | "Customer Success Manager (London)" |
| greenhouse:ramp | yes | 1 | 1 | "Copy of Chief Legal Officer" |
| lever:leverdemo | yes | 1 | 10 | demo board, retained as a connector smoke test |
| ashby:ramp | yes | 1 | 10 | "Software Engineer, Android" |
| ashby:openai | yes | 1 | 10 | "Research Engineer", "Researcher, Safety Training" |
| ashby:linear | yes | 1 | 10 | "Senior / Staff Fullstack Engineer" |
| ashby:posthog | yes | 1 | 9 | "AI Research Engineer" |
| hn_who_is_hiring | yes | 9 | 9 | thread `item?id=22665398` |
| product_hunt | yes | 15 | 0 | public Atom feed |
| techcrunch | yes | 0 | 0 | no funding/launch headline in this window |
| github | yes | 9 | 0 | organization search |
| remotive | yes | 12 | 15 | aggregator |
| arbeitnow | yes | 12 | 15 | aggregator |
| search_api (Brave) | **skipped** | 0 | 0 | `BRAVE_SEARCH_API_KEY is not configured` |

## 5. Live end-to-end discovery run

```bash
python -m scripts.run_live_discovery --research-limit 6 --search "AI"
```

Run `74091a01-dcdc-475d-bfa4-139a8a326364` â€” **completed in 604 s**.

| Metric | Value |
| --- | --- |
| Sources checked / failed / skipped | 17 / **0** / 1 (Brave) |
| Companies discovered | 112 |
| Companies created / updated | **0 / 112** (dedupe against existing rows) |
| Jobs discovered | 249 |
| Jobs created / updated | **0 / 249** |
| Research | 5 succeeded, 1 failed, **20 founders found** |
| Matching | 1 user â†’ 142 startup matches, 222 job matches |

The immediately preceding run of the same command (`f42261cb`) is the control
for the migration fix: before the fix a run died in 65 s
(`d47a5f02`, `no such column: startup_companies.opening_checks`); after the fix
the same code path **created 4 and updated 108 companies** before being
interrupted by the 5-minute harness limit, and the completed run above then
found nothing new to create â€” direct duplicate-prevention evidence.

## 6. Live scheduler verification (Beat + worker + real discovery)

```bash
python -m scripts.celery_scheduler_live_verify
```

The driver starts a real Celery worker and real Beat over the filesystem broker
against a throwaway database, with live discovery **enabled** and the source set
narrowed so each run finishes quickly.

```
RESULT: PASS
scheduler_runs: 1
runs_with_real_source_checks: 1
run e9f355db: status=completed sources_checked=2 companies_created=1 jobs_discovered=25 (67 s)

beat:   "Scheduler: Sending due task verification-daily-discovery" (every 10 s)
worker: GET https://boards-api.greenhouse.io/v1/boards/stripe/jobs?content=true 200 OK
```

Why this matters: the earlier worker/Beat scripts forced
`ENABLE_LIVE_DISCOVERY=false`, which produced 1.3 ms "completed" runs with
`sources_checked=0`. Scheduling was proven then; *discovery through the
scheduler* was not. It now is. The production schedule remains
`crontab(hour=8, minute=0)` in `Asia/Kolkata`; the 10-second interval exists only
inside the verification driver.

## 7. Application runtime

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8010
```

| Check | Result |
| --- | --- |
| `GET /api/health` | `{"status":"ok","database":"ok","database_kind":"sqlite","ai_mode":"llm","live_discovery":true}` |
| `GET /api/startups` without a token | `401` |
| `POST /api/auth/register` | `201` |
| `POST /api/auth/login` â†’ `GET /api/dashboard/overview` | `200`; 173 startups, 274 active jobs, latest run `74091a01` |
| `GET /api/startups?hiring_status=ACTIVE_JOB_FOUND` | `200` with real companies |
| `GET /api/matches` for a profile-less account | `200`, zero matches (correct: no profile, no matches) |
| `DELETE /api/settings/account` | `200`; temporary verification account removed, user count back to 1 |

## 8. Frontend

```bash
cd frontend
npm run build
```

```
âœ“ 1668 modules transformed
dist/assets/index-*.js   390.79 kB â”‚ gzip: 112.48 kB
âœ“ built in 4.54s
```

TypeScript check passed. No frontend file was modified in this pass, so the
build was not repeated afterwards.

## 9. Current database state (evidence)

| Metric | Value |
| --- | --- |
| Startups | 173 |
| Startup source rows | 209 |
| Jobs | 290 (274 `verified_active`, 16 `hiring_announcement`) |
| `ACTIVE_JOB_FOUND` / `HIRING_SIGNAL_FOUND` / `NO_PUBLIC_OPENING_FOUND` / `VERIFICATION_REQUIRED` | 55 / 16 / 17 / 85 |
| Founders | 80 â€” **0 with a public email** (`unavailable` for all) |
| Startup matches / job matches | 164 / 228 |
| Opportunity types | 66 `job_match`, 98 `potential_fit` |
| Email drafts | 10 (9 `draft`, 1 `approved`); 1 has a verified recipient |
| Discovery runs | 29 |

## 10. Not executable in this environment

| Item | Reason | Status |
| --- | --- | --- |
| Real Gmail send | no Google OAuth credentials | approval + simulation tested; no real send attempted |
| GitHub OAuth round-trip | no OAuth client in this environment | public-username mode tested |
| Brave Search | `BRAVE_SEARCH_API_KEY` unset | source correctly reports `skipped` |
| YC directory | rotating Algolia key | implemented, disabled by default |
| PostgreSQL runtime | server running and `career` role/db provisioned; pgvector `vector` extension is not installed | migrations + pipeline verified on SQLite; Postgres embedding columns blocked |
| pgvector | `CREATE EXTENSION vector` fails on this PostgreSQL 18 install | blocked until the extension is installed |
| Redis / production Celery broker | no Redis service; Docker Desktop cannot start here | worker/Beat verified with the filesystem broker only |
| Docker Compose | no Docker daemon | authored, not executed |
| Sending real emails during tests | forbidden by design | simulated mode only |
