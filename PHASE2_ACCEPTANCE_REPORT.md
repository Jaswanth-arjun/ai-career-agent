# PHASE 2 â€” ACCEPTANCE REPORT

_Date: 2026-11-28. Every result below was produced by executing the application,
its tests, or live HTTP endpoints. Blockers are stated explicitly._

## Automated verification

| Check | Result |
| --- | --- |
| Backend tests | **126 passed** (`python -m pytest -q`) |
| Frontend build | **Passed** (TypeScript + Vite) |
| Alembic current | `5f9c2a1b3d70 (head)` — advanced by the founder-discovery validation migration |
| Alembic check | No new upgrade operations detected |
| Live worker/Beat | 5 scheduled runs before restart, 6 after restart |

## Scenario 1 â€” Discover a new startup without a URL

- Input: no company URL, manual discovery run.
- Steps: `scripts.run_live_discovery` â†’ 18 source connectors.
- DB result: run `c827edff-0a03-4e7f-a8d3-c0324d8741f2` created **104 companies**
  and **11 jobs**; the next run created only **2 companies / 0 jobs**.
- Output: Product Hunt, YC, GitHub, Greenhouse, Lever, Ashby, HN, Remotive,
  Arbeitnow records; examples include Spark AI, Ploid, Bolna AI, Unsiloed AI,
  Cortex AI.
- Evidence: `SOURCE_INTEGRATION_STATUS.md`, `DiscoveryRun` rows.
- Result: **Passed**.
- Limitation: TechCrunch feed returned no funding/launch headline on this run.

## Scenario 2 â€” Find a real fresher-friendly software vacancy

Live recommended roles (5):

| Role | Company | Experience | Graduation | Location eligible | URL |
| --- | --- | --- | --- | --- | --- |
| Analytics Engineer Intern | Coinbase | Internship | 2027 compatible | **No (US hybrid)** | coinbase.com/careers/positions/8175471 |
| Applied Data Researcher | Figma | 0â€“1 years | not stated | **No (US)** | boards.greenhouse.io/figma/jobs/6238480004 |
| AI Engineer â€“ FDE (Federal) | Databricks | 0â€“1 years | not stated | **No (US)** | databricks.com/company/careers/open-positions/job?gh_jid=8760167002 |
| AI Engineer â€“ FDE | Databricks | 0â€“1 years | not stated | **No (US)** | databricks.com/company/careers/open-positions/job?gh_jid=8546367002 |
| Forward Deployed Engineer (Intern) | Lyceum | Internship | not stated | **No (Berlin)** | arbeitnow.com/jobs/companies/lyceum/forward-deployed-engineer-intern-berlin-491734 |

- Result: **Partially passed**. The matching engine correctly identifies real
  fresher-friendly software roles and shows location warnings. None of the live
  roles is in Bangalore/Hyderabad/Remote, so none is location-eligible.
- Blocker: current public feeds did not contain an India/remote fresher software
  internship. The controlled test `test_job_relevance...` verifies that a remote
  Bangalore internship is recommended when such a record exists.
- Not claimed: no role is described as fresher-friendly without posting evidence.

## Scenario 3 â€” Reject irrelevant senior or sales vacancies

Examples persisted with `recommendation_status=rejected`:

| Role | Company | Stated experience | Reason stored |
| --- | --- | --- | --- |
| Senior / Staff Fullstack Engineer | Linear | 5+ years | Seniority + 5+ years |
| Senior Backend Engineer (Kotlin) | SumUp | 3+ years | Seniority + 3+ years |
| Account Executive, AI Sales | Stripe | 8+ years | Seniority + non-technical sales |
| Product Manager | Linear | 6+ years | Seniority + non-technical |
| Full-Stack Developer | Fluence | 3+ years | 3+ years, graduation mismatch |

- Result: **Passed**. 353 of 407 job matches are rejected; reasons are stored and
  shown in the UI under â€œRejected (why not)â€.

## Scenario 4 â€” Potential-fit startup without an advertised job

Live hidden opportunities (`quality=moderate`, `min_score=30`):

| Startup | Score | Hiring status | Role | Evidence |
| --- | --- | --- | --- | --- |
| AIPMAndy | 41.6 | NO_PUBLIC_OPENING_FOUND | Data Engineering Intern | `ai-agent`, `ATLAS`, `Telegram-Bot` use Python/HTML; product uses Python/HTML |
| Airfordable | 26.3 | NO_PUBLIC_OPENING_FOUND | Full Stack Developer | Weak tier: company stack is mobile/security; candidate web projects do not directly match |

- Result: **Passed** (AIPMAndy is a genuine moderate potential fit).
- Honest outcome: Airfordable is retained but downgraded to **weak**, not promoted
  artificially. Quality tiers in DB: moderate 10, weak 23, not relevant 154.

## Scenario 5 â€” Explain using actual GitHub evidence

Example AIPMAndy explanation:

- Projects: `ai-agent` (Python/HTML), `ATLAS` (Python/FastAPI/SQLAlchemy),
  `Telegram-Bot` (Python/python-telegram-bot).
- Contributions: Python/HTML stack overlap with AIPMAndyâ€™s product; ATLAS and
  Telegram-Bot provide implementation evidence.
- Disclaimer stored: â€œNo advertised vacancy was found. This is a potential-fit
  assessment only â€” the company is not described as hiring.â€

- Result: **Passed**.

## Scenario 6 â€” Identify a founder through a reliable source

Ailit:

| Founder | Designation | Evidence URL | Verification |
| --- | --- | --- | --- |
| Christian Lind | CEO & Co-Founder | `https://www.ailitrail.com/about/` | VERIFIED / PARTIALLY_VERIFIED grading |
| Emil Tagesson | CTO & Co-Founder | same about page | graded |
| 6 more team members | engineering/leadership | about/contact pages | graded |

Airfordable:

| Founder | Role | Evidence |
| --- | --- | --- |
| Emmanuel Buah | Product/Tech; Co-Founder | `https://www.airfordable.com/our-story/` |
| Ama Marfo | Operations/Finance; Co-Founder | same |
| Andrew Stiegmann | Engineering/DevOps | same |

- Result: **Passed**.
- Note: names are accepted only when they appear verbatim beside the role on a
  fetched page; hallucinated names are rejected by tests.

## Scenario 7 â€” Find a verified public contact channel

| Startup | Contact status | Channel | Email |
| --- | --- | --- | --- |
| Ailit | CONTACT_FORM_AVAILABLE | `https://www.ailitrail.com/contact/` | none |
| Airfordable | CONTACT_NOT_FOUND | official website fallback `http://www.airfordable.com` | none |
| AI Insurance | CONTACT_NOT_FOUND | website `https://www.aiinsurance.io` | none |

- Result: **Passed for legitimate fallback channels**.
- Blocker: no verified public founder email was found in live data. No address
  was guessed. The app disables email approval/send in that case.

## Scenario 8 â€” Generate a personalized email

Ailit (contact form, no email):

- Subject: **â€œAilitOS interface workâ€**
- References Superwagon/AilitOS battery-pack coordination.
- Cites verified `Portofolio_V5` (React/Tailwind/Supabase) and `ATLAS`.
- Delivery channel: `contact_page`; recipient: **none**; status: `draft`.

Airfordable:

- Subject: **â€œAirfordableâ€™s trip tracking and supportâ€**
- References installment flight booking, trip tracking and in-app support.
- Cites `ATLAS` (FastAPI/WebSockets) and `Telegram-Bot`.
- Delivery channel: `contact_page`; recipient: **none**; status: `draft`.

- Result: **Passed**. Each company gets a different subject/body/evidence.
- Limitation: drafts with no verified email cannot be approved or sent.

## Scenario 9 â€” Save the email as a Gmail draft

Executed through `POST /api/emails/{id}/save-gmail-draft` with Gmail simulation:

```
save_gmail_draft_status: 200
simulated: true
gmail_draft_id: simulated-draft:265f6d4c8ed174f5
```

- Result: **Executed in simulation**. No real Gmail account is connected.
- Blocker: Google OAuth credentials are missing, so a real Gmail draft was not
  created. The endpoint and real Gmail API call path are implemented.

## Scenario 10 â€” Sending requires approval

```
send_before_approval_status: 400
detail: Draft status 'pending_approval' cannot be sent. Approve the draft first.
approve_status: 200
send_after_approval_status: 200
simulated: true
```

- Result: **Passed**. Approval is enforced at the API and service layer.

## Scenario 11 â€” Run discovery twice, verify deduplication

| Run | Companies created | Companies updated | Jobs created | Jobs updated |
| --- | --- | --- | --- | --- |
| `c827edff...` | 104 | 62 | 11 | 238 |
| `ac077b34...` | 2 | 164 | 0 | 249 |

- Result: **Passed**. Canonical domain/slug upserts and job source+external-id
  constraints prevent duplicates.

## Scenario 12 â€” Different users receive different matches

Automated `test_scenario_g_candidate_specific_matching_and_isolation`:

- Python/React profile ranks the Python company above the Java company.
- Java/Spring profile ranks the Java company above the Python company.
- Match rows are user-scoped; cross-user API access returns 404.

- Result: **Passed**.

## Production readiness

| Item | Status | Evidence / blocker |
| --- | --- | --- |
| PostgreSQL server | **Running** | PostgreSQL 18 on 127.0.0.1:5432 |
| `career` role + `career_agent` DB | **Provisioned** | `scripts/provision_postgres.py` created both |
| pgvector extension | **Blocked** | PostgreSQL 18 server has no `vector` extension installed (`create extension vector` fails) |
| Redis | **Blocked** | No Redis service/port 6379; Docker Desktop service cannot start without admin |
| Celery worker/Beat | **Verified with filesystem broker** | 5 runs before restart, 6 after; production Redis broker not available |
| PostgreSQL migration | **Not completed** | `DATABASE_URL` was left on SQLite because pgvector is missing; production guard rejects SQLite |
| Gmail OAuth | **Blocked** | No Google client credentials; Gmail draft/send verified in simulation |
| GitHub OAuth | **Blocked** | No GitHub OAuth client credentials; public-username mode verified |
| Production template | **Added** | `.env.production.example` |
| Production guard | **Implemented + tested** | rejects SQLite, non-Redis broker, weak secret, DEBUG, insecure cookie |

## Final status

- Implemented and executed: fresher job relevance, evidence tiers, hidden
  opportunities, founder evidence/contact channels, email personalization,
  Gmail draft simulation, approval gate, discovery deduplication, multi-user
  matching.
- Verified: 126 tests, frontend build, Alembic head/check, live discovery,
  founder/contact discovery, HTTP acceptance flow.
- Blocked and documented: pgvector extension, Redis, real Gmail/GitHub OAuth,
  and live India/remote fresher-vacancy coverage in the current public feeds.
