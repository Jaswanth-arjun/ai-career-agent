# TEST REPORT

_Date: 2026-11-28. All results below come from commands executed in this
workspace. No feature is marked verified from code inspection alone._

## 1. Automated backend suite

Command:

```bash
cd backend
python -m pytest -q
```

Result:

```
95 passed in 19.65s
```

Coverage includes:

- Auth, token revocation, password policy.
- Resume parsing (PDF/DOCX/text), LinkedIn export parsing and source tagging.
- GitHub sync, dependency parsing, project intelligence, public connect.
- Discovery normalisation, idempotent upserts, every connector parser,
  live-discovery switch, source registry, stale-job closure, hiring status.
- Matching scores, persisted startup/job matches, hidden opportunities,
  candidate-specific ranking (Scenario G).
- Email validation, banned phrases, recipient gate, mandatory approval,
  suppression, duplicate prevention, simulated send, audit logs.
- Founder evidence validation: hallucinated names rejected; guessed/co-occurring
  email rules; unavailable email state.
- Multi-user isolation for matches, emails, settings, suppression, deletion.
- Dashboard real aggregates, notifications, activity.
- Prompt-injection neutralisation, token vault, OAuth state, security headers.

## 2. Frontend build

Command:

```bash
cd frontend
npm run build
```

Result: TypeScript check passed and Vite produced a production bundle
(`1668 modules transformed`, ~5 s).

## 3. Scenario A–G acceptance tests

| Scenario | Test | Result |
| --- | --- | --- |
| A. Startup with active job | `test_scenario_a_active_job_and_job_application_email` | **Pass** — job match persisted; draft contains job title, project and company; approval required; simulated send works |
| B. Startup without vacancy | `test_scenario_b_no_vacancy_potential_fit_and_founder_email` | **Pass** — `potential_fit`, no vacancy claim, evidence-backed founder outreach draft |
| C. Irrelevant startup | `test_scenario_c_irrelevant_startup_low_score_no_auto_email` | **Pass** — score < 40; no auto-generated email |
| D. Duplicate startup | `test_scenario_d_duplicate_startup_and_duplicate_outreach` | **Pass** — one canonical company; both source rows retained; one draft; second send blocked |
| E. Unavailable founder email | `test_scenario_e_unavailable_founder_email_db` | **Pass** — draft with empty recipient; approval raises; sending disabled |
| F. Daily discovery | `test_scenario_f_scheduler_and_task_wiring` + live worker/Beat run | **Pass** — Beat schedule is 08:00 Asia/Kolkata; task executed live (see §5) |
| G. Multi-user isolation | `test_scenario_g_candidate_specific_matching_and_isolation` | **Pass** — Python profile prefers Python company; Java profile prefers Java company; rows isolated |

## 4. Live discovery runs

### Run 1 — first real discovery

| Field | Value |
| --- | --- |
| Run ID | `c827edff-0a03-4e7f-a8d3-c0324d8741f2` |
| Sources | 18 checked, 0 failed, 1 skipped |
| Companies | 166 discovered, **104 created**, 62 updated |
| Jobs | 249 discovered, **11 created**, 238 updated |
| Matching | 159 startup matches, 228 job matches |
| Duration | 249 s |

### Run 2 — duplicate and update behaviour

| Field | Value |
| --- | --- |
| Run ID | `ac077b34-02d5-43c5-8be1-f9fb6ea0c52e` |
| Sources | 18 checked, 0 failed, 1 skipped |
| Companies | 166 discovered, **2 created**, 164 updated |
| Jobs | 249 discovered, **0 created**, 249 updated |
| Matching | 155 startup matches, 228 job matches |
| Duration | 305 s |

The second run is direct evidence of duplicate prevention: almost every source
record was matched to an existing canonical company/job rather than inserted.

### Research / founder pass

`research_pending_companies(limit=12)`:

- 10 websites researched successfully, 2 failed.
- 8 founders found during the run.
- A later directed founder pass found 3 founders for Airfordable.
- Current database: **43 founders**, **0 public emails**.

## 5. Real Celery worker + Beat verification

Redis is not installed in this sandbox. We used Celery's filesystem broker
(`scripts/celery_fs_common.py`) and real separate worker/Beat processes.

### Before restart

Beat log:

```
Scheduler: Sending due task verification-daily-discovery
(31 times over ~5 minutes)
```

Worker log:

```
Task app.workers.tasks.daily_discovery_task[...] received
Task ... succeeded: {'run_id': 'e95a13cb-...', 'status': 'completed', ...}
...
```

Database: **5 scheduler runs completed** between 12:11:56 and 12:12:37 UTC,
each with a real `DiscoveryRun` row.

### Stop and restart

Worker and Beat were stopped, then started again. Database after restart:

- **6 new scheduler runs** between 12:14:26 and 12:15:17 UTC.
- Worker log shows each task `received` and `succeeded`.
- Beat log shows the schedule firing every 10 seconds.

The 10-second interval is a verification override; the production schedule is
`crontab(hour=8, minute=0)` in `Asia/Kolkata`.

## 6. Five verified active openings (live evidence)

Selected from ATS-verified companies. Full row data is in the database; the
job URL, source and `last_verified_at` are stored on each job.

| Company | Role | Source | Job URL | Verified at |
| --- | --- | --- | --- | --- |
| Stripe | Account Executive, Enterprise Hunter Japan | Greenhouse | `https://stripe.com/jobs/search?gh_jid=7528816` | 2026-11-28 11:49 UTC |
| Vercel | Head of Solutions Architecture, EMEA | Greenhouse | `https://job-boards.greenhouse.io/vercel/jobs/6111005004` | 2026-11-28 11:49 UTC |
| Figma | Brand Designer, Web | Greenhouse | `https://boards.greenhouse.io/figma/jobs/6216211004` | 2026-11-28 11:49 UTC |
| Airtable | Senior Solutions Consultant | Greenhouse | `https://job-boards.greenhouse.io/airtable/jobs/8938456002` | 2026-11-28 11:49 UTC |
| Ramp / OpenAI / Linear | Multiple engineering roles | Ashby | Board URLs stored on jobs | 2026-11-28 11:49 UTC |

`verification_method = ats_api`, `status = verified_active`,
`hiring_status = ACTIVE_JOB_FOUND`.

## 7. Five no-public-vacancy examples (live evidence)

After website validation, 16 companies were classified
`NO_PUBLIC_OPENING_FOUND`. Examples:

| Company | Website | Source | Evidence |
| --- | --- | --- | --- |
| `ultrametricai` | `https://ultrametric.ai` | GitHub | `website_verified=true`; GitHub repo source URL; no active job found |
| `mmmmingos` | `https://submitmystartup.com` | GitHub | website fetched; no active job |
| `AIPMAndy` | `https://aipmandy.github.io/FreeFound/` | GitHub | website fetched; no active job |
| `25H` | `https://mayenano.arae.cc/` | GitHub | website fetched; no active job |
| `the-penguins-club` | `https://the-penguins-club.github.io/bd-startups/` | GitHub | website fetched; no active job |

Additional YC companies were researched and classified similarly. All five are
marked **potential fit only**; none is described as hiring.

## 8. Hidden opportunities and contributions

The test candidate has 92 `potential_fit` matches. Top examples:

- **Airfordable (47.5)** — payment plans for airline tickets. Relevant project:
  `Portofolio_V5` (React/Tailwind/Supabase). Potential contribution: frontend and
  API work around a booking/payment flow.
- **Cortex AI (36.5)** — embodied-AI workplace robotics data. Relevant project:
  `ATLAS` (FastAPI multi-agent simulation). Contribution: backend APIs and
  simulation/real-time data plumbing.
- **AirCaps AI (36.1)** — speech-to-text/diarization. Relevant project: `ATLAS`
  (Python/FastAPI). Contribution: API and data pipeline work.
- **AiSDR (36.0)** — AI sales agent. Relevant project: `ATLAS` + `ai-agent`.
  Contribution: API integrations and agent tooling.
- **AIPMAndy (35.0, NO_PUBLIC_OPENING_FOUND)** — startup guidance product.
  Shared stack: Python/HTML. Contributions: Python API and web implementation.

Every explanation contains the explicit disclaimer: “No advertised vacancy was
found. This is a potential-fit assessment only — the company is not described as
hiring.”

## 9. Five personalized emails generated

Generated as **drafts only**; none approved or sent.

| Startup | Founder selected | Subject | Recipient | Status |
| --- | --- | --- | --- | --- |
| Airfordable | Ama Marfo (Operations/Finance) | `Portofolio_V5 → Airfordable` | **none** | draft |
| &AI | Ben Herbert (Partner) | `Collaboration Opportunity on AI Workspace Features` | **none** | draft |
| AI Insurance | Julie Bordo (CEO) | `ATLAS → AI Insurance` | **none** | draft |
| AICE | Grégoire Chomette (Co-founder & CEO) | `Collaboration on Autonomous Vehicle Development` | **none** | draft |
| Ailit | Christian Lind (CEO & Co-Founder) | `Exploring synergies with Ailit's Superwagon` | **none** | draft |

Each draft cites the company’s actual product and one or more real GitHub
projects. Examples:

- Airfordable: payment plans for airline tickets + `Portofolio_V5`.
- AI Insurance: insurance workflow automation + `ATLAS`.
- AICE: autonomous underwater vehicles + `ATLAS` multi-agent simulation.
- Ailit: Superwagon battery wagons + `ATLAS`.
- &AI: patent-litigation AI workspace + `ATLAS`.

**Recipient gap:** all 43 founders have `email_verification_status=unavailable`
and no public email. No address was guessed. The drafts therefore have an empty
recipient and cannot pass approval/send. This is the correct behaviour under the
no-guessing rule.

## 10. Scheduler and failure handling

- Failed sources are recorded in `run.errors` and `source_summary`.
- HTTP retries/backoff are implemented in `http_get_json`.
- ATS jobs missing from a later board response are marked `historical`.
- A failed ATS page leaves the company in `VERIFICATION_REQUIRED`, not
  `NO_PUBLIC_OPENING_FOUND`.
- The worker retries `run_discovery_task` on failure (`max_retries=2`).
- `housekeeping_task` closes stale jobs and stuck runs.

## 11. Blocked / not executable here

| Item | Reason | Status |
| --- | --- | --- |
| Brave Search live test | `BRAVE_SEARCH_API_KEY` missing | Implemented, correctly skipped |
| YC by default | Algolia key rotates | Live-tested with current key; disabled by default |
| Real Gmail send | Google OAuth credentials missing | Approval + simulation tested; no real send |
| GitHub OAuth | Client credentials missing | Public-username mode tested |
| PostgreSQL/pgvector runtime | No PostgreSQL/Docker in sandbox | Migration applies on SQLite; Postgres path documented |
| Docker Compose runtime | Docker daemon unavailable | Compose authored, not executed |
| Founder emails | No public emails found | 0/43; drafts blocked from sending |
