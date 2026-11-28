# SOURCE_INTEGRATION_STATUS

_Evidence date: 2026-11-28. Every row below was produced by an actual request
from this machine (`python -m scripts.source_healthcheck` at ~13:06 UTC and
`python -m scripts.run_live_discovery` completing at 13:14:54 UTC). No connector
is described as connected unless a live response succeeded._

## Live discovery run

| Field | Value |
| --- | --- |
| Run ID | `74091a01-dcdc-475d-bfa4-139a8a326364` |
| Trigger | `manual-script` |
| Started / completed | 2026-11-28 13:04:50 → 13:14:54 UTC |
| Duration | 604 s |
| Sources checked | 17 |
| Sources failed | **0** |
| Sources skipped | 1 (`search_api`, no key) |
| Companies discovered | 112 |
| Companies created / updated | **0 / 112** |
| Jobs discovered | 249 |
| Jobs created / updated | **0 / 249** |
| Research | 5 succeeded, 1 failed, 20 founders |
| Matching | 142 startup matches, 222 job matches |
| Errors | none |

A previous run of the same command 40 minutes earlier (`f42261cb`) **created 4
and updated 108 companies** on the same code path. The completed run finding
nothing new to create is the duplicate-prevention evidence.

## Source-by-source status

| Source | Connected? | Access / credentials | Last successful fetch | Retrieved (healthcheck) | Limitations |
| --- | --- | --- | --- | --- | --- |
| Greenhouse | **Yes** | Public board API, none | 2026-11-28 13:06 UTC | 5 boards → 5 companies, 38 jobs | tokens must be supplied via `GREENHOUSE_BOARDS`; moved boards 404 and are reported |
| Lever | **Yes** | Public postings API, none | 2026-11-28 13:06 UTC | 1 board → 1 company, 10 jobs | only `leverdemo` is configured; a demo board, useful as a smoke test |
| Ashby | **Yes** | Public job-board API, none | 2026-11-28 13:06 UTC | 4 orgs → 4 companies, 39 jobs | organizations must be listed in `ASHBY_ORGS`; no auto-discovery of orgs |
| Hacker News "Who is hiring" | **Yes** | Public Algolia API | 2026-11-28 13:06 UTC | 9 companies, 9 announcements | announcements only, never a verified vacancy; prose parsing is conservative |
| Product Hunt | **Yes** | Public Atom feed (GraphQL optional) | 2026-11-28 13:06 UTC | 15 products | products are discovery signals, not verified companies; no hiring data |
| TechCrunch RSS | **Yes** | Public RSS | 2026-11-28 13:06 UTC | 0 companies | nothing on the current feed matched the funding/launch parser; returns zero rather than inventing companies |
| GitHub public search | **Yes** | GitHub Search API (token optional) | 2026-11-28 13:06 UTC | 9 organizations | results include OSS projects and consultancies; stored `unverified`, never described as hiring |
| Remotive | **Yes** | Public API | 2026-11-28 13:06 UTC | 12 companies, 15 jobs | aggregator; listings are remote jobs, verified at fetch time only |
| Arbeitnow | **Yes** | Public API | 2026-11-28 13:06 UTC | 12 companies, 15 jobs | broad European board, not startup-only |
| Y Combinator directory | **Configured, disabled** | Public Algolia index used by ycombinator.com | last live test 2026-11-28 (earlier pass) | 50 companies then | the public key rotates; enable with a current `YC_ALGOLIA_API_KEY` and `ENABLE_SOURCE_YC_DIRECTORY=true` |
| Brave Search API | **Not connected** | requires `BRAVE_SEARCH_API_KEY` | — | 0 (skipped) | correctly reported as `not configured`; no fake results |
| Public company websites | **Yes** | direct HTML fetch | 2026-11-28 13:05–13:14 UTC | 5 researched (1 unreachable) | some sites are JS-only or block automated requests; those failures are recorded on the run |
| Greenhouse/Lever/Ashby job boards during the pipeline | **Yes** | same as above | 2026-11-28 13:05–13:14 UTC | 249 postings | stale postings absent from a later board response are marked `historical` |

### Runs executed after this report (same day, user-requested)

| Run | Sources | Result |
| --- | --- | --- |
| `6a4e2524` (343 s) | 17 checked, 0 failed, 1 skipped | 112 companies discovered, **0 created**, 112 updated; 249 jobs, 0 created |
| `a611720d` (382 s) | 18 checked, **1 failed** (`greenhouse:notion` HTTP 404), 1 skipped | 110 companies discovered, **14 created**, 96 updated; 291 jobs, **117 created**, 174 updated |

Run 2 additionally checked the public Greenhouse boards for Databricks, Discord,
Coinbase and Instacart (Notion's board token now 404s). New records came from
Greenhouse (4) and Arbeitnow (10, Germany-focused). Totals after both runs:
187 startups, 225 source rows, 407 jobs, 31 run records.

## Canonical database after the run

| Metric | Value |
| --- | --- |
| Startup records | 173 at the time of run `74091a01` (187 after the later runs above) |
| Source rows (`startup_sources`) | 209 |
| Jobs | 290 — 274 `verified_active`, 16 `hiring_announcement` |
| `ACTIVE_JOB_FOUND` | 55 |
| `HIRING_SIGNAL_FOUND` | 16 |
| `NO_PUBLIC_OPENING_FOUND` | 17 |
| `VERIFICATION_REQUIRED` | 85 |
| Founders | 80 |
| Founders with a public email | **0** |

Companies by discovery source: YC 50, Arbeitnow 33, Product Hunt 33, GitHub 19,
Hacker News 16, Remotive 13, Ashby 4, Greenhouse 4, Lever 1.

## Credential / configuration requirements

| Variable | Needed for | Current state |
| --- | --- | --- |
| `BRAVE_SEARCH_API_KEY` | Brave Search connector | **missing** — source skipped |
| `YC_ALGOLIA_API_KEY` | YC directory | not set — source disabled |
| `PRODUCT_HUNT_TOKEN` | Product Hunt GraphQL instead of the Atom feed | optional; feed works without it |
| `GITHUB_API_TOKEN` | higher GitHub search rate limits | optional; public search works without it |
| `OPENAI_API_KEY` | LLM extraction and email writing | present in the local `.env`; the API reports `ai_mode: llm` |
| `GOOGLE_CLIENT_ID/SECRET` | real Gmail sending | not set — no send attempted |
| `GITHUB_CLIENT_ID/SECRET` | GitHub OAuth | not set for the tested flow; public-username mode used |
| `YC_ALGOLIA_APP_ID`, `YC_ALGOLIA_INDEX` | YC directory | default app id present |

## What is *not* claimed

- No source is marked connected unless a live request from this machine
  succeeded today.
- TechCrunch produced **zero** companies today; it is not described as
  producing records.
- GitHub organizations are not automatically startups.
- YC is disabled by default; its public key rotates.
- Brave Search is implemented but **not connected** in this environment.
- No founder email address was found or inferred; 0 of 80.
