# CORE_FEATURE_AUDIT

_Date: 2026-11-28. Scope: the actual backend, frontend, database schema, APIs,
sources, workers and tests in this repository._

## Method

1. Read every backend service, model, route and worker module, plus the frontend
   API integration.
2. Ran the existing test suite (`pytest`).
3. Ran every discovery connector live via `scripts/source_healthcheck.py`.
4. Ran two real discovery jobs (`scripts/run_live_discovery.py`), a research
   pass, founder discovery, and email generation.
5. Started/stopped/restarted a real Celery worker and Beat process over a
   filesystem broker (Redis is not installed in this environment).
6. Queried the database for persisted evidence.

## Feature status

| # | Feature | Existing implementation | Missing before this pass | Bugs / limitations | Required fixes applied | Test status |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Automatic startup discovery | Greenhouse, Lever, Ashby, HN, Remotive, Arbeitnow, YC | Product Hunt, TechCrunch, GitHub, search API | RSS/Atom content type was rejected; research picked no-website entries first | Added 4 real connectors; fixed content-type handling; prioritised website-bearing companies | **Implemented + live tested** |
| 2 | YC directory | Algolia connector existed | Key blank, source disabled | Public Algolia key rotates | Live-tested with current YC front-end key; 50 YC companies retrieved; default stays disabled until key supplied | **Implemented, live tested, credential-rotating** |
| 3 | Product Hunt | None | Entire connector | None | Public Atom feed + optional GraphQL token; 30 products retrieved | **Implemented + live tested** |
| 4 | TechCrunch | None | Entire connector | Current feed had no funding/launch headline matching the conservative parser | RSS connector with funding/launch-only extraction; returns 0 rather than inventing companies | **Implemented; 0 records on this feed** |
| 5 | GitHub discovery | GitHub used for candidate repos only | Startup/org discovery | Personal repos are noisy | Public org search with homepage preference; 16 orgs retrieved | **Implemented + live tested** |
| 6 | Search API | None | Entire connector | No key | Brave Search connector; reports `not configured` without `BRAVE_SEARCH_API_KEY` | **Implemented, blocked by key** |
| 7 | Website validation | `research_startup` fetched homepages | Explicit verification flag, ATS→company-site resolution | Research queue wasted slots on no-website entries | Added `website_verified`, external-domain inference from ATS/product pages, website-first queue | **Implemented + live tested** |
| 8 | Job discovery | ATS APIs, HN announcements | Stale-job closure, startup-level hiring state | Old jobs stayed active forever | Added stale-job closure and `ACTIVE_JOB_FOUND` / `HIRING_SIGNAL_FOUND` / `NO_PUBLIC_OPENING_FOUND` / `VERIFICATION_REQUIRED` | **Implemented + live tested** |
| 9 | Job verification | `last_verified_at`, `verification_method`, source URL | None | Aggregator and ATS states were not distinguished enough | `verified_source` vs `verified_live`; official ATS marks `verified_live` | **Implemented + live tested** |
| 10 | Hidden opportunity detection | `potential_fit` scoring, contributions, evidence | Startup status needed to be honest | Some potential fits were `VERIFICATION_REQUIRED` rather than checked | 16 `NO_PUBLIC_OPENING_FOUND` after research; 92 potential-fit matches for the test candidate | **Implemented + live tested** |
| 11 | Candidate-specific matching | Resume/LinkedIn/GitHub/skills/projects/preferences; hybrid weights | Two-user score differentiation test | None | Added Scenario G test proving different rankings for different profiles | **Implemented + tested** |
| 12 | Founder discovery | About/team pages, LLM + heuristic, public emails only | Link discovery from homepage, hallucination guard | LLM could invent names; emails could be misattributed | Names must appear verbatim in fetched text; email only if it co-occurs with the person; per-person source URL | **Implemented + live tested (40 founders)** |
| 13 | Personalized email generation | Two modes, banned phrases, project/company grounding, approval gate | None | Heuristic wording is plain | 5 founder-outreach drafts generated with distinct company/product/project evidence | **Implemented + live tested** |
| 14 | Mandatory approval | Server rejects send unless status is `approved` | None | None | `send` now rejects any non-approved draft; `can_send` reflects approval | **Implemented + tested** |
| 15 | Daily monitoring | Celery Beat daily 08:00 Asia/Kolkata | Runtime proof | Redis unavailable in sandbox | Added filesystem-broker worker/Beat verification; real tasks executed before and after restart | **Implemented + verified at runtime** |
| 16 | Discovery run record | run id, start/finish, stats, source summary, errors | Explicit source/company/job counters | Old counters were implicit | Added explicit counters and serialized them | **Implemented + live verified** |
| 17 | Duplicate prevention | Domain/slug upsert, job source+external id, email dedupe key | Explicit two-source test | None | Run 2: 2 new companies, 164 updated, 0 new jobs, 249 updated; duplicate test passes | **Implemented + tested** |
| 18 | Multi-user isolation | Every user-scoped table/route checks ownership | None | None | Scenario G + existing isolation tests | **Implemented + tested** |
| 19 | Prompt-injection defence | Sanitisation before prompts/DB | None | None | Used across discovery, research, founders, resume, emails | **Implemented + tested** |
| 20 | PostgreSQL + pgvector | Portable types + Alembic migrations | Not executed here | No PostgreSQL/Docker in sandbox | Migration applies cleanly on SQLite; Postgres path documented but not runtime-verified | **Migration ready; runtime blocked** |

## Bugs found and fixed

1. **Atom/RSS rejected.** `http_get_text` only accepted `html`/`text`, so Product
   Hunt and TechCrunch failed with “Unsupported content type”. Fixed to accept
   `xml`, `atom`, `rss`.
2. **Research starvation.** The research queue selected no-website Product Hunt
   entries first, so six companies “failed” before real websites were reached.
   Now companies with websites are prioritised.
3. **New companies lost their first source URL.** `StartupSource` was inserted
   before the company id was assigned. Added a flush before source recording.
4. **ATS boards were treated as company websites.** Research now infers the
   company domain from job-board outbound links before enriching.
5. **Stale jobs remained active.** ATS fetches now close postings missing from
   the current board response.
6. **LLM founder hallucination risk.** Names are only accepted if they appear
   verbatim in fetched page text; emails only when they co-occur with the name.
7. **Founder relationship staleness.** New founders are appended to
   `company.founders`, fixing empty results after creation.
8. **SQLite lock during batch scripts.** Batch email generation now runs while
   the API is stopped; the API itself remains the only writer in normal use.

## Remaining limitations (honest)

- **0 founder email addresses** were found across 40 founders. Most startup team
  pages publish no personal email. No address was guessed. Drafts remain
  `draft` with an empty recipient and cannot be approved/sent.
- **Brave Search** is implemented but disabled until `BRAVE_SEARCH_API_KEY` is
  set. It is reported as `not configured`, not “connected”.
- **YC Algolia key** rotates. The live test used the key published by
  ycombinator.com on 2026-11-28; default configuration keeps the source disabled.
- **TechCrunch** returned 0 funding/launch headlines on the current feed. The
  connector is real; a different feed window should return records.
- **GitHub discovery is noisy**: some results are open-source projects rather
  than companies. They are marked `unverified` and are not described as hiring.
- **PostgreSQL, Redis, Docker, real GitHub OAuth and real Gmail sending** were
  not executable in this sandbox. SQLite + filesystem Celery broker were used
  instead. The Postgres migration path is present but not runtime-verified.
- **`leverdemo`** is a demo board whose posting titles are not useful company
  names. It is retained only as a connector smoke test.

## Test status

- Backend: **95 passed** (`pytest -q`).
- Frontend: TypeScript + Vite production build succeeds.
- Alembic: `122f0d06dc57` applies cleanly; `alembic check` reports no drift.
- Live discovery: **18 sources checked, 0 failures, 1 skipped (Brave)**.
- Live worker/Beat: **5 scheduled runs before restart, 6 after restart**.
