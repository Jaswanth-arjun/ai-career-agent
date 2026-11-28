# Development Status

_Last updated: 2026-11-28_

## Summary

The application is implemented end-to-end and runs locally on SQLite with no
external credentials. Backend tests pass, the frontend builds, and a live smoke
test exercised registration → onboarding → public GitHub connect → live
discovery → matching → dashboard in a real browser.

| Area | Status |
| --- | --- |
| Backend API (79 routes) | ✅ complete |
| Database models (29 tables) | ✅ complete |
| Alembic migration | ✅ applies cleanly; `alembic check` reports no drift |
| Backend tests | ✅ 95 passed |
| Frontend build | ✅ TypeScript + Vite production build |
| Local smoke test | ✅ registration, onboarding, GitHub, discovery, matches |
| Docker Compose | ⚠️ authored, not executed (no Docker daemon in sandbox) |
| Real Gmail send | ⚠️ implemented; requires Google OAuth credentials |
| Real GitHub OAuth | ⚠️ implemented; public-username mode verified without credentials |
| LLM mode | ⚠️ implemented; deterministic mode exercised without a validated key |

---

## Verified in this build

### Backend

```
$ cd backend && python -m pytest -q
95 passed
```

Coverage highlights:

- `test_auth.py` — registration, login, duplicate email, weak passwords, token
  revocation, cookie issuance.
- `test_profile.py` — resume parsing (PDF/DOCX/text), LinkedIn export parsing
  and source tagging, manual profile, skills replacement, preferences, LinkedIn
  URL validation, analysis endpoint.
- `test_github.py` — dependency parsing, ownership detection, grounded project
  intelligence, repository sync with a fake client, public-connect API flow,
  disconnect.
- `test_discovery.py` — idempotent startup/job upserts, Greenhouse and Lever
  payload parsing, failure reporting, live-discovery switch, source registry,
  HN company-name filtering, pipeline completion.
- `test_matching.py` — bounded deterministic scores, project evidence, hidden
  opportunity flagging, persistence, API filters, save/dismiss.
- `test_emails.py` — banned-phrase cleanup, placeholder removal, verified-recipient
  requirement, mandatory approval, suppression, duplicate prevention, simulated
  send, edit/reject, audit logs.
- `test_isolation.py` — cross-user 404s for matches/emails, per-account settings
  and suppression, scoped account deletion.
- `test_dashboard.py` — real aggregate counts, saved-startup counter, daily
  opportunities, notifications, activity.
- `test_security.py` — prompt-injection neutralisation, control-character
  stripping, untrusted wrappers, loose JSON parsing, token vault round-trip,
  OAuth state binding, auth gates, security headers, validation error shape.

Database:

```
$ alembic upgrade head     # applies 7c4a54a80981_initial_schema
$ alembic check            # No new upgrade operations detected.
```

### Frontend

```
$ cd frontend && npm run build
✓ TypeScript check passed
✓ built in ~5s
```

Pages implemented:

- Login, Register, 3-step Onboarding
- Overview (real stats, profile readiness, top matches, discovery run, integrations)
- My Profile (details, skills with evidence, preferences, resume/LinkedIn upload,
  education/experience, analysis)
- GitHub Intelligence (public connect, OAuth entry point, sync, project evidence)
- Startup Discovery (search/filter/sort/pagination, manual add, save)
- Startup Detail (fit breakdown, evidence projects, jobs, founders, research,
  draft outreach)
- Best Matches (startup + job matches, score filter, save/dismiss, draft email)
- Active Job Openings (filters, detail modal, apply, draft email)
- Hidden Opportunities (potential-fit disclaimer, threshold)
- Founder Contacts (public emails only, verified-email modal, suppress)
- Email Studio (generation form + draft editor, approval, send, reject,
  regenerate, delete, evidence, audit log)
- Sent Emails (status filters, batch approve, reply check, simulated labels)
- Notifications (mark read / all read)
- Settings (preferences, notification toggles, integrations, suppression list,
  account deletion, theme)

Dark mode is the default with a light-mode toggle; loading skeletons, empty and
error states, and toasts are used throughout.

### Live pipeline verification (SQLite, real public APIs)

- Registered a fresh account and completed onboarding.
- Connected the public GitHub account `Jaswanth-arjun`; 39 skills were inferred
  and marked verified.
- Ran a real 18-source discovery job `c827edff-0a03-4e7f-a8d3-c0324d8741f2`
  (249 s): 166 companies discovered, **104 created**, 62 updated; 249 jobs,
  11 created, 238 updated; 159 startup matches and 228 job matches.
- Ran a second identical job `ac077b34-02d5-43c5-8be1-f9fb6ea0c52e` (305 s):
  only **2 companies created** and **0 jobs created**, with 164 companies and
  249 jobs updated. This is direct duplicate-prevention evidence.
- Research/founder passes validated 10+ websites and discovered **43 founders**
  with per-person source URLs. **0 public emails** were found, so no recipient
  was invented.
- Database state: 169 companies — 55 `ACTIVE_JOB_FOUND`, 16
  `HIRING_SIGNAL_FOUND`, 16 `NO_PUBLIC_OPENING_FOUND`, 82
  `VERIFICATION_REQUIRED`.
- Generated five founder-outreach drafts for Airfordable, &AI, AI Insurance,
  AICE and Ailit. Each cites the company's actual product and real GitHub
  projects; all remain `draft` with an empty recipient because no public email
  exists.
- Started a real Celery worker and Beat over a filesystem broker. Beat fired
  every 10 s; the worker executed **5 scheduled discovery runs**, then after
  stopping and restarting both processes, **6 more**, all persisted with
  received/succeeded logs.

See `CORE_FEATURE_AUDIT.md`, `SOURCE_INTEGRATION_STATUS.md` and
`TEST_REPORT.md` for the full evidence.

### Bugs found and fixed during live verification

1. **Atom/RSS content rejected** — the text fetcher only allowed HTML/text, so
   Product Hunt and TechCrunch failed. Fixed; both connectors now parse.
2. **Research starvation** — no-website Product Hunt entries consumed the
   research queue. Queue now prioritises companies with websites.
3. **Lost first source URL** — newly created companies recorded no
   `StartupSource` row. Flush before source insertion fixed it.
4. **ATS board treated as company website** — research now resolves the real
   company domain from job-board links.
5. **Stale jobs stayed active** — ATS fetches now close postings missing from
   the current board response.
6. **Founder hallucination/misattribution risk** — names must appear verbatim
   in fetched text; emails must co-occur with the person.
7. **Founder relationship staleness** — new founders are appended to the
   startup collection.
8. **Startup detail 500** — job matches used the startup-match serialiser; fixed
   with a regression test.
9. **108 s Celery stall** — added a 0.4 s broker probe before dispatch.
10. **Timezone drift** — SQLite-naive timestamps are normalised to UTC ISO.
11. **Malformed HN company names** — prose questions were accepted as company
    names. Added a plausibility filter and purged the bad local records.
12. **GitHub skills lacked provenance** — GitHub-derived skills now add `github`
    to `profile.data_sources`.

---

## Decisions and trade-offs

- **Sync SQLAlchemy 2.0** for simple reuse in FastAPI and Celery.
- **SQLite default** for zero-setup local development, with PostgreSQL +
  pgvector as the documented production path. Custom column types keep both
  behaviourally identical.
- **Deterministic fallback everywhere.** Without `OPENAI_API_KEY`, extraction,
  scoring and email writing use rules; every output is tagged `heuristic`.
- **Public, credential-free sources only.** No LinkedIn automation. No scraping
  behind authentication.
- **Email recipients gated on verification status.** Only `public_listed` or
  `user_verified` addresses become recipients.
- **Server-side approval gate.** `POST /emails/{id}/send` rejects any draft that
  is not `approved`, even though the UI already asks for approval.
- **Timezone handling** is normalised at the API boundary so browsers in IST (or
  any zone) render correct relative times for SQLite-naive values.

---

## Known issues / follow-ups

1. **Default board tokens drift.** Several previously-working Greenhouse/Lever/
   Ashby tokens now return 404. Defaults were reduced to boards that respond;
   extend them in `.env`. Failures are surfaced, not hidden.
2. **YC Algolia key rotates.** The source is disabled by default. A current key
   was published by ycombinator.com on 2026-11-28 and was used for the live test
   (50 companies); it expires 2026-11-29. Supply a fresh key and
   `ENABLE_SOURCE_YC_DIRECTORY=true`.
3. **Brave Search is not configured.** `BRAVE_SEARCH_API_KEY` is missing, so the
   source is reported `not configured` rather than connected.
4. **Founder email coverage is intentionally zero in the live run.** 43 founders
   were discovered; none published a personal email. The Founder Contacts UI
   supports adding a personally verified one with a source URL.
5. **TechCrunch returned 0 companies** on the current feed because no headline
   matched the conservative funding/launch parser. This is a data-window
   limitation, not a fabricated success.
6. **GitHub discovery is noisy.** Some organizations are open-source projects or
   consultancies. They remain `unverified` and are never described as hiring.
7. **Docker and PostgreSQL were not executed.** Compose, Dockerfiles, Alembic and
   pgvector types are authored; the sandbox has no Docker daemon or PostgreSQL.
   `alembic upgrade head` and `alembic check` pass on SQLite.
8. **Real OAuth flows not exercised** (GitHub/Gmail) because no client secrets
   were available. Public GitHub mode and simulated Gmail sending were tested.
9. **Email writing quality in heuristic mode** is intentionally plain. With an
   OpenAI key the LLM path is used, with one deterministic repair pass if the
   validator flags an issue.

---

## How to continue

1. Create `.env` from `.env.example`; set `SECRET_KEY`.
2. For production, point `DATABASE_URL` at PostgreSQL + pgvector and run
   `alembic upgrade head`.
3. Add real credentials to verify OAuth and Gmail delivery:
   - GitHub OAuth app → callback `/api/github/callback`
   - Google OAuth client → callback `/api/gmail/callback`
4. Start Redis and run `celery -A app.workers.celery_app.celery_app worker` and
   `... beat` for scheduled discovery.
5. Run `python -m pytest -q` and `npm run build` after any change.

### Useful commands

```bash
# Backend
cd backend
alembic upgrade head
uvicorn app.main:app --reload --port 8000
python -m pytest -q

# Frontend
cd frontend
npm run dev
npm run build

# Workers
celery -A app.workers.celery_app.celery_app worker --loglevel=info
celery -A app.workers.celery_app.celery_app beat --loglevel=info
```
