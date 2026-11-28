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
| Backend tests | ✅ 77 passed |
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
77 passed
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

### Live smoke test (SQLite, live public APIs)

- Registered a fresh account and completed onboarding.
- Connected the public GitHub account `Jaswanth-arjun`; 39 skills were inferred
  from repository languages/dependencies and marked verified.
- Ran discovery; the run completed in 280 s and collected **85 companies / 275
  jobs** from Greenhouse, Lever, Ashby, HN and aggregators. Failed board tokens
  were reported explicitly (7 sources failed).
- Matching produced **73 startup fits and 203 job matches**; 1 notification and
  1 auto-generated draft were created.
- Dashboard, Startups, Matches, Jobs, Profile and Settings pages rendered live
  data with no console errors.
- Opened a startup detail page that previously returned 500 — fixed (see below).
- Added a publicly-listed test contact to one startup, generated an LLM draft,
  verified the recipient gate, then approved it in the UI. `Send via Gmail`
  appeared only after approval; nothing was sent.

### Bugs found and fixed during the live smoke test

1. **Startup detail 500** — job matches were serialised with the startup-match
   serialiser. Now uses `job_match_out`; covered by a regression test.
2. **108 s Celery stall** — `queue_discovery` waited through Redis retries before
   falling back to a thread. Added a 0.4 s TCP broker probe, so the API returns
   immediately and falls back cleanly.
3. **Timezone drift** — SQLite returns naive datetimes; the API emitted them
   without an offset, so browsers in IST showed “6h ago” for fresh data.
   Normalised through `app/core/timeutils.py` across serialisers and routes.
4. **Malformed HN company names** — prose questions beginning with a capital and
   containing a pipe were accepted as company names. Added a plausibility filter
   and purged the bad records from the local dev database.
5. **GitHub skills lacked provenance** — GitHub-derived skills did not add
   `github` to `profile.data_sources`. Fixed in `detect_skills_from_github`.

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
2. **YC Algolia key is stale** (403). The source is disabled by default; set a
   current key and `ENABLE_SOURCE_YC_DIRECTORY=true` to enable it.
3. **Founder email coverage is intentionally low.** Most startups publish no
   public address; the Founder Contacts UI supports adding a personally verified
   one with a source URL.
4. **Docker not executed.** Compose, Dockerfiles and healthchecks are authored;
   the sandbox has no Docker daemon. `docker compose config` was not run.
5. **Real OAuth flows not exercised** (GitHub/Gmail) because no client secrets
   were available. Public GitHub mode and simulated Gmail sending were tested.
6. **Email writing quality in heuristic mode** is intentionally plain. With an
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
