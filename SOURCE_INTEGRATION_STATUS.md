# SOURCE_INTEGRATION_STATUS

_Evidence date: 2026-11-28. Live requests were made from this workspace; no
values below are illustrative._

## Live discovery run

| Field | Value |
| --- | --- |
| Run ID | `ac077b34-02d5-43c5-8be1-f9fb6ea0c52e` |
| Trigger | `manual-script` |
| Started | 2026-11-28 11:48:57 UTC |
| Completed | 2026-11-28 11:54:03 UTC |
| Duration | 305 s |
| Sources checked | 18 |
| Sources failed | 0 |
| Sources skipped | 1 (`search_api`, no key) |
| Companies discovered | 166 |
| Companies created | 2 |
| Companies updated | 164 |
| Jobs discovered | 249 |
| Jobs created | 0 |
| Jobs updated | 249 |
| Errors | none |

A previous run (`c827edff-0a03-4e7f-a8d3-c0324d8741f2`, 2026-11-28
11:43:34–11:47:44 UTC) created 104 companies and 11 jobs, proving first-run
creation; the second run proved duplicate prevention (only 2 new companies, 0
new jobs, all others updated).

## Source-by-source status

| Source | Connected? | Access | Last successful fetch | Retrieved (latest run) | Canonical records in DB | Limitations |
| --- | --- | --- | --- | --- | --- | --- |
| Greenhouse | **Yes** | Public Board API, no credentials | 2026-11-28 11:49 UTC | 5 companies / 83 jobs (stripe, vercel, figma, airtable, ramp) | 4 companies | Some boards move/404; failed tokens are reported |
| Lever | **Yes** | Public postings API | 2026-11-28 11:49 UTC | 1 company / 10 jobs (`leverdemo`) | 1 company | Only a demo board is configured; its job titles are not useful company names |
| Ashby | **Yes** | Public job-board API | 2026-11-28 11:49 UTC | 4 companies / 84 jobs (ramp, openai, linear, posthog) | 4 companies | Board orgs must be supplied; no auto-discovery of new orgs |
| Hacker News “Who is hiring” | **Yes** | Public Algolia API | 2026-11-28 11:49 UTC | 16 companies / 16 announcements | 16 companies | Announcements, never verified vacancies; prose parsing is conservative and can still drop or misread entries |
| Product Hunt | **Yes** | Public Atom feed; optional GraphQL | 2026-11-28 11:49 UTC | 30 products | 32 companies | Products are discovery signals, not verified companies; no hiring data; website often unknown |
| TechCrunch RSS | **Yes** | Public RSS | 2026-11-28 11:49 UTC | 0 | 0 | Current feed had no headline matching the conservative funding/launch parser; connector is real but produced no companies |
| GitHub public search | **Yes** | GitHub Search API, optional token | 2026-11-28 11:49 UTC | 16 organizations | 16 companies | Organizations only; some are open-source projects/consultancies, not startups; marked unverified |
| Remotive | **Yes** | Public API | 2026-11-28 11:49 UTC | 13 companies / 16 jobs | 13 companies | Aggregator; listings are remote jobs, not employer-verified at the company site |
| Arbeitnow | **Yes** | Public API | 2026-11-28 11:49 UTC | 31 companies / 40 jobs | 33 companies | Aggregator; broad European job board, not startup-only |
| Y Combinator directory | **Yes, with rotating key** | Public Algolia index used by ycombinator.com | 2026-11-28 11:44 UTC | 50 companies | 50 companies | `YC_ALGOLIA_API_KEY` is disabled by default; the current public key expires 2026-11-29. Supply a fresh key and set `ENABLE_SOURCE_YC_DIRECTORY=true` |
| Brave Search API | **No — not configured** | Requires `BRAVE_SEARCH_API_KEY` | — | 0 (skipped) | 0 | Correctly reported as skipped/not configured; no fake results |
| Public company websites | **Yes** | Direct public HTML fetch | 2026-11-28 11:49–11:54 UTC | 11 websites validated in this pass (plus earlier passes) | `website_verified=true` for researched sites | Some sites block automated requests or are JS-only; failures are recorded |

## Canonical database state after the live runs

| Metric | Value |
| --- | --- |
| Total startup records | 169 |
| `ACTIVE_JOB_FOUND` | 55 |
| `HIRING_SIGNAL_FOUND` | 16 |
| `NO_PUBLIC_OPENING_FOUND` | 16 |
| `VERIFICATION_REQUIRED` | 82 |
| Founders discovered | 43 |
| Founders with a public email | **0** |

Companies by discovery source: Greenhouse 4, Lever 1, Ashby 4, HN 16,
Remotive 13, Arbeitnow 33, Product Hunt 32, GitHub 16, YC 50.

## Credential / configuration requirements

| Variable | Needed for | Current state |
| --- | --- | --- |
| `BRAVE_SEARCH_API_KEY` | Brave Search connector | **Missing**; source is skipped |
| `YC_ALGOLIA_API_KEY` | YC directory | Supplied only for the live run; default blank |
| `PRODUCT_HUNT_TOKEN` | Product Hunt GraphQL API | Optional; public feed works without it |
| `GITHUB_API_TOKEN` | Higher GitHub search rate limits | Optional; public search works without it |
| `OPENAI_API_KEY` | LLM extraction/email writing | Present in this environment; results tagged `llm` |
| `GOOGLE_CLIENT_ID/SECRET` | Real Gmail sending | Missing; sending not attempted |
| `GITHUB_CLIENT_ID/SECRET` | GitHub OAuth | Missing; public-username mode used |

## What is *not* claimed

- No source is marked connected unless a live request succeeded.
- TechCrunch returned zero records; it is not described as producing companies
  on this run.
- GitHub organizations are not automatically “startups”.
- YC remains disabled by default because its public key rotates.
- Brave Search is not “integrated” in this environment; it is implemented and
  waiting for configuration.
