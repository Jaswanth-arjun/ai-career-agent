# FOUNDER DISCOVERY — MULTI-STARTUP VALIDATION REPORT

_Executed: 2026-11-28 16:37 – 2026-11-29 02:12 UTC. Every row, URL, HTTP status,_
_excerpt and timestamp below comes from a live pipeline execution against the_
_running SQLite-backed application. No founder names were supplied._

## 1. Scope and method

- Harness: `backend/scripts/founder_discovery_validation.py`.
- Database: `backend/data/career_agent.db` (SQLite development database; the
  live pipeline is identical for PostgreSQL, but pgvector is still unavailable —
  see `PHASE2_ACCEPTANCE_REPORT.md`).
- AI mode: `llm` (Bynara provider) for extraction; local-hash embeddings for
  matching. Founder extraction method is recorded per company and per founder.
- The harness supplies **only startup names for case selection**. It does not
  supply founder names, designations, emails, profile URLs or expected results.
- All HTTP was live. Failures are recorded in `startup_companies.founder_fetch_log`
  with the HTTP status and error text.

### Pipeline changes made for this validation

| Change | Purpose |
| --- | --- |
| `http_get_text(..., with_status=True)` + `HttpGetError` | record the real HTTP status of every page fetch |
| `startup_companies.founder_fetch_log` (JSON) | persist every fetched/failed URL for the latest founder run |
| `startup_companies.founder_extraction_method` | record `llm` vs `heuristic` for the run |
| `founders.identity_verification_status` (API alias of the existing `verification_status` identity grade) | grade identity separately |
| `founders.designation_verification_status` | grade whether the role text was adjacent to the name |
| `founders.profile_verification_status` | grade whether a personal profile link was attributed |
| `founders.extraction_method` | record how each row was extracted |
| Profile-link parser fix | a `/company/` LinkedIn page or a shared team grid no longer yields a wrong personal URL |
| Investor/advisor context guard | people in “backed by / investors / advisors” sections are not stored as founders |
| UTC cache fix | the 24-hour founder cache no longer crashes on SQLite's naive timestamps |
| Migration `5f9c2a1b3d70` | adds the fetch-log, extraction-method and verification-axis columns |

### Live discovery provenance (fresh runs)

Two narrow YC-directory passes were executed through the real discovery pipeline:

| Run | Started | Duration | Sources | Companies | Result |
| --- | --- | ---: | ---: | --- | --- |
| `6399b3d3-6adc-440d-9b6c-83bd9a863fdb` | 2026-11-29 02:02:39 | 104 s | 2 | 50 | 50 created; 7 founders; 2 founder-extraction errors (naive-timestamp bug, fixed) |
| `19e8c95a-42a3-440f-a51a-165ae0c20bc6` | 2026-11-29 02:05:25 | 80 s | 2 | 50 | **0 created / 50 updated**; 5 founders; 0 errors — dedup + fix confirmed |

The selected YC-sourced startups carry `startup_sources` rows written by earlier
real discovery runs (`2026-11-28 11:44 UTC`). `AIPMAndy` was discovered by the
GitHub connector. Source rows are shown per case.

## 2. Result summary

| # | Test case | Startup | Status | Founders stored | Created this validation | Removed this validation |
| ---: | --- | --- | --- | ---: | --- | --- |
| 1 | Clear About/Team page listing multiple co-founders | AiPrise | `VERIFIED` | 2 | — | — |
| 2 | Founders listed on the YC profile but not the website | Quivly AI | `PARTIALLY_VERIFIED` | 1 | — | — |
| 3 | Team page with founders, engineers, advisors and investors | AirMyne | `VERIFIED` | 2 | — | Bart Scherpbier, Gulnar Tuli, Jan Huckfeldt, Jun Seon Hong, Valerie Wilson |
| 4 | No publicly identifiable founders | AIPMAndy | `NOT_FOUND` | 0 | — | — |
| 5 | Website inaccessible or returns an error | Airmada | `PARTIALLY_VERIFIED` | 2 | Boris Lipchin, Dan Danay | — |
| 6 | Existing founder record that needs re-verification | Airfordable | `VERIFIED` | 2 | — | Arlan Hamilton, Michael Siebel |
| 7 | Public founder profile links but no public email | Adalat AI | `VERIFIED` | 2 | Utkarsh Saxena | Vishal Sikka |

All 7 scenarios executed against live sources. No case invented a founder when
the page did not name one (`AIPMAndy`), and no email address was constructed.

### Rows inserted during this validation

These rows were absent from the baseline survey and were inserted by the live
pipeline during this validation session. The final harness pass then updated the
same IDs (`created=0`), which is the expected duplicate-prevention behaviour.

| Startup | Founder | DB ID | Inserted at (UTC) |
| --- | --- | --- | --- |
| Airmada | Dan Danay | `be3c9633-4180-4d5c-aa8e-5919a17e3604` | `2026-11-28T16:43:50.626571` |
| Airmada | Boris Lipchin | `200d29d6-17f3-44a4-9a40-5ae24b653694` | `2026-11-28T16:43:50.735930` |
| Adalat AI | Utkarsh Saxena | `ab3f1158-d36a-475d-b283-d2a7689500ba` | `2026-11-29T01:57:31.518691` |

---

## 3.1 Case 1 — Clear About/Team page listing multiple co-founders

**1. Startup and database ID**

- Name: **AiPrise**
- `startup_companies.id`: `fed9c5fb-90c5-44dc-a8a6-409b46966e3c`
- Website: `https://aiprise.com/`
- Founder discovery status: `VERIFIED`
- Extraction method: `llm`
- `founder_checked_at`: `2026-11-29T02:09:16.564607`

**2. Discovery source and source URL**

- `discovery_source`: `yc_directory`

| Source row | Type | URL | Retrieved |
| --- | --- | --- | --- |
| `4441ecec-47de-4299-8e6c-381b813a5b70` | `yc_directory` | `https://www.ycombinator.com/companies/aiprise` | `2026-11-28T11:44:04.171988` |
| `1847634d-4d9b-4883-8569-c1af858a6e30` | `website` | `https://www.aiprise.com/` | `2026-11-28T13:00:36.535306` |

**3. Website research URLs and HTTP statuses**

Latest run: **6 unique successful / 7 unique failed** fetches.

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| OK | 200 | `homepage` | `https://aiprise.com` | https://www.aiprise.com/ |
| OK | 200 | `homepage` | `https://www.aiprise.com/kyc` | https://www.aiprise.com/kyc |
| OK | 200 | `team` | `https://www.aiprise.com/about-us` | https://www.aiprise.com/about-us |
| FAILED | 404 | `team` | `https://aiprise.com/about` | HTTP 404 for https://aiprise.com/about |
| FAILED | 404 | `team` | `https://aiprise.com/team` | HTTP 404 for https://aiprise.com/team |
| FAILED | 404 | `team` | `https://aiprise.com/leadership` | HTTP 404 for https://aiprise.com/leadership |
| FAILED | 404 | `team` | `https://aiprise.com/people` | HTTP 404 for https://aiprise.com/people |
| FAILED | 404 | `team` | `https://aiprise.com/company` | HTTP 404 for https://aiprise.com/company |
| OK | 200 | `team` | `https://aiprise.com/about-us` | https://www.aiprise.com/about-us |
| FAILED | 404 | `contact` | `https://aiprise.com/contact` | HTTP 404 for https://aiprise.com/contact |
| FAILED | 404 | `contact` | `https://aiprise.com/contact-us` | HTTP 404 for https://aiprise.com/contact-us |
| OK | 200 | `homepage` | `https://aiprise.com/careers` | https://www.aiprise.com/careers |
| OK | 200 | `registry` | `https://www.ycombinator.com/companies/aiprise` | https://www.ycombinator.com/companies/aiprise |

**4. Extracted founder names and designations**

| Name | Designation | Identity | Designation | Profile | Email | Contact status |
| --- | --- | --- | --- | --- | --- | --- |
| **Chaitanya Sarda** | CEO and co-founder | `VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `PROFILE_ONLY` |
| **Rushabh Shah** | Co-CEO and co-founder | `VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `PROFILE_ONLY` |

**5. Exact evidence excerpts**

- **Chaitanya Sarda** — evidence `https://www.aiprise.com/about-us`

```text
oss our API, risk engine, and dashboard, we reduce friction at every layer.
 Compliance is hard. Using AiPrise shouldn&#x27;t be.

 

 
 
 
 
 
 
 
 
 
 
 
 
 
 
 
 
 
 
 

 
 Meet our founders 

 

 Chaitanya Sarda
 
 
 

 
 CEO and co-founder
 Previously worked on trust and safety at Google, protecting billions of users from spam and fraud.

 

 Rushabh Shah
 
 
 

 
 Co-CEO and co-founder
 Previously a staff
```

- **Rushabh Shah** — evidence `https://www.aiprise.com/about-us`

```text
Meet our founders 

 

 Chaitanya Sarda
 
 
 

 
 CEO and co-founder
 Previously worked on trust and safety at Google, protecting billions of users from spam and fraud.

 

 Rushabh Shah
 
 
 

 
 Co-CEO and co-founder
 Previously a staff engineer at Meta, building developer infrastructure used at global scale.

 

 
 
 
 
 
 
 
 
 
 
 
 
 
 
 
 
 
 
 

 
 Backed by
```

**6. Founder database IDs and timestamps**

| DB ID | Name | Created (first insert) | Updated (this validation) | Extraction |
| --- | --- | --- | --- | --- |
| `75e45a22-b1ef-47cf-bf77-e6617aa21f7a` | Chaitanya Sarda | `2026-11-28T15:16:53.697037` | `2026-11-29T02:09:37.135139` | `llm` |
| `ffae6d44-558b-4042-bcaa-979f5e8746d1` | Rushabh Shah | `2026-11-28T15:16:53.700788` | `2026-11-29T02:09:37.207838` | `llm` |

**7. LinkedIn / public profile URLs**

- Chaitanya Sarda: `https://www.linkedin.com/in/chaitanyasarda/` (`VERIFIED`)
- Rushabh Shah: `https://www.linkedin.com/in/rushabh-shah7/` (`VERIFIED`)

**8. Email discovery result**

- Chaitanya Sarda: status `unavailable` · verified public email `none` · unverified/general `none` · contact channel `PROFILE_ONLY`
- Rushabh Shah: status `unavailable` · verified public email `none` · unverified/general `none` · contact channel `PROFILE_ONLY`

**9. Did the records exist before this execution?**

- Baseline before validation (2): Chaitanya Sarda, Rushabh Shah
- After validation (2): Chaitanya Sarda, Rushabh Shah
- Created during this validation: none
- Removed during this validation: none
- Duplicate-prevention second pass: created=0, updated=2, same IDs=True (2 → 2)

**10. Was any seed, fixture, hardcoded mapping or mock used?**

- **No.** Only the startup name was selected by the harness. Founder names,
  roles, profile links and emails were produced by the live pipeline. No
  factories, fixtures, seed rows or mocked HTTP responses were used.

**Run result:** `{"ok": true, "status": "VERIFIED", "created": 0, "updated": 2, "founders": 2, "pages": ["https://www.aiprise.com/", "https://www.aiprise.com/kyc", "https://www.aiprise.com/about-us", "https://www.aiprise.com/careers", "https://www.ycombinator.com/companies/aiprise"], "extraction_method": "llm", "reason": null}`

---

## 3.2 Case 2 — Founders listed on the YC profile but not the website

**1. Startup and database ID**

- Name: **Quivly AI**
- `startup_companies.id`: `7afb27ce-8954-4a82-baf8-cb8a2e6535d4`
- Website: `https://www.quivly.ai/`
- Founder discovery status: `PARTIALLY_VERIFIED`
- Extraction method: `llm`
- `founder_checked_at`: `2026-11-29T02:09:37.237557`

**2. Discovery source and source URL**

- `discovery_source`: `yc_directory`

| Source row | Type | URL | Retrieved |
| --- | --- | --- | --- |
| `0323de7d-4358-453e-bf3c-054963c46990` | `yc_directory` | `https://www.ycombinator.com/companies/quivly-ai` | `2026-11-28T11:44:04.192935` |
| `7bb2ccf4-bd0e-4001-a7c9-4e50cb23b973` | `website` | `https://www.quivly.ai/` | `2026-11-28T15:41:06.353724` |

**3. Website research URLs and HTTP statuses**

Latest run: **5 unique successful / 6 unique failed** fetches.

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| OK | 200 | `homepage` | `https://www.quivly.ai` | https://www.quivly.ai |
| FAILED | 404 | `team` | `https://www.quivly.ai/about` | HTTP 404 for https://www.quivly.ai/about |
| FAILED | 404 | `team` | `https://www.quivly.ai/team` | HTTP 404 for https://www.quivly.ai/team |
| FAILED | 404 | `team` | `https://www.quivly.ai/leadership` | HTTP 404 for https://www.quivly.ai/leadership |
| FAILED | 404 | `team` | `https://www.quivly.ai/people` | HTTP 404 for https://www.quivly.ai/people |
| FAILED | 404 | `team` | `https://www.quivly.ai/company` | HTTP 404 for https://www.quivly.ai/company |
| OK | 200 | `team` | `https://www.quivly.ai/about-us` | https://www.quivly.ai/ |
| OK | 200 | `contact` | `https://www.quivly.ai/contact` | https://www.quivly.ai/ |
| FAILED | 404 | `contact` | `https://www.quivly.ai/contact-us` | HTTP 404 for https://www.quivly.ai/contact-us |
| OK | 200 | `homepage` | `https://www.quivly.ai/careers` | https://www.quivly.ai/careers |
| OK | 200 | `registry` | `https://www.ycombinator.com/companies/quivly-ai` | https://www.ycombinator.com/companies/quivly-ai |

**4. Extracted founder names and designations**

| Name | Designation | Identity | Designation | Profile | Email | Contact status |
| --- | --- | --- | --- | --- | --- | --- |
| **Tanay Agrawal** | Co-founder | `PARTIALLY_VERIFIED` | `VERIFIED` | `NOT_FOUND` | `unavailable` | `CONTACT_FORM_AVAILABLE` |

**5. Exact evidence excerpts**

- **Tanay Agrawal** — evidence `https://www.ycombinator.com/companies/quivly-ai`

```text
andrika Maheshwari Founder/CEO

 Co-founder/CEO at Quivly AI. Previously founded Pull, a fintech company with a payroll-linked lending product. Ex-Plaid, Docusign, Google, Bain & Co. and MIT grad

 
 Tanay Agrawal Co-founder
 Co-founder at Quivly AI. Previously founding PM at Atlan, scaling 0→$2M ARR and 200 enterprise customers across 50 countries. Earlier founding engineer at Atlan, solo-built a data collect
```

**6. Founder database IDs and timestamps**

| DB ID | Name | Created (first insert) | Updated (this validation) | Extraction |
| --- | --- | --- | --- | --- |
| `3bbb549e-9e72-481b-8ea6-32dcf33fa101` | Tanay Agrawal | `2026-11-28T15:54:43.692905` | `2026-11-29T02:09:51.638145` | `llm` |

**7. LinkedIn / public profile URLs**

- Tanay Agrawal: none recorded (`NOT_FOUND`) — no URL was guessed

**8. Email discovery result**

- Tanay Agrawal: status `unavailable` · verified public email `none` · unverified/general `none` · contact channel `CONTACT_FORM_AVAILABLE`

**9. Did the records exist before this execution?**

- Baseline before validation (1): Tanay Agrawal
- After validation (1): Tanay Agrawal
- Created during this validation: none
- Removed during this validation: none

**10. Was any seed, fixture, hardcoded mapping or mock used?**

- **No.** Only the startup name was selected by the harness. Founder names,
  roles, profile links and emails were produced by the live pipeline. No
  factories, fixtures, seed rows or mocked HTTP responses were used.

**Run result:** `{"ok": true, "status": "PARTIALLY_VERIFIED", "created": 0, "updated": 1, "founders": 1, "pages": ["https://www.quivly.ai", "https://www.quivly.ai/", "https://www.quivly.ai/careers", "https://www.ycombinator.com/companies/quivly-ai"], "extraction_method": "llm", "reason": null}`

---

## 3.3 Case 3 — Team page with founders, engineers, advisors and investors

**1. Startup and database ID**

- Name: **AirMyne**
- `startup_companies.id`: `b80b838e-96dc-42bd-b77e-d0761f7c5fdf`
- Website: `http://www.airmyne.com`
- Founder discovery status: `VERIFIED`
- Extraction method: `llm`
- `founder_checked_at`: `2026-11-29T02:09:51.663187`

**2. Discovery source and source URL**

- `discovery_source`: `yc_directory`

| Source row | Type | URL | Retrieved |
| --- | --- | --- | --- |
| `e816b42a-13e8-4e2e-ae97-7bf34de6bf9b` | `yc_directory` | `https://www.ycombinator.com/companies/airmyne` | `2026-11-28T11:44:04.174617` |
| `3e32b103-80e8-49be-beca-a73b04a326b3` | `website` | `https://airmyne.com/` | `2026-11-28T13:09:06.774778` |

**3. Website research URLs and HTTP statuses**

Latest run: **6 unique successful / 7 unique failed** fetches.

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| OK | 200 | `homepage` | `http://www.airmyne.com` | https://airmyne.com/ |
| OK | 200 | `team` | `https://airmyne.com/about/` | https://airmyne.com/about/ |
| OK | 200 | `contact` | `https://airmyne.com/#contact` | https://airmyne.com/#contact |
| OK | 200 | `team` | `http://www.airmyne.com/about` | https://airmyne.com/about/ |
| FAILED | 404 | `team` | `http://www.airmyne.com/team` | HTTP 404 for http://www.airmyne.com/team |
| FAILED | 404 | `team` | `http://www.airmyne.com/leadership` | HTTP 404 for http://www.airmyne.com/leadership |
| FAILED | 404 | `team` | `http://www.airmyne.com/people` | HTTP 404 for http://www.airmyne.com/people |
| FAILED | 404 | `team` | `http://www.airmyne.com/company` | HTTP 404 for http://www.airmyne.com/company |
| FAILED | 404 | `team` | `http://www.airmyne.com/about-us` | HTTP 404 for http://www.airmyne.com/about-us |
| OK | 200 | `contact` | `http://www.airmyne.com/contact` | https://airmyne.com/contact/ |
| FAILED | 404 | `contact` | `http://www.airmyne.com/contact-us` | HTTP 404 for http://www.airmyne.com/contact-us |
| FAILED | 404 | `homepage` | `http://www.airmyne.com/careers` | HTTP 404 for http://www.airmyne.com/careers |
| OK | 200 | `registry` | `https://www.ycombinator.com/companies/airmyne` | https://www.ycombinator.com/companies/airmyne |

**4. Extracted founder names and designations**

| Name | Designation | Identity | Designation | Profile | Email | Contact status |
| --- | --- | --- | --- | --- | --- | --- |
| **Sudip Mukhopadhyay** | Chief Executive Officer & Co-founder | `VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `UNVERIFIED_EMAIL` |
| **Mark Cyffka** | Chief Operational Officer & Co-founder | `VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `UNVERIFIED_EMAIL` |

**5. Exact evidence excerpts**

- **Sudip Mukhopadhyay** — evidence `https://airmyne.com/about/`

```text
contact@airmyne.com Linkedin 
 
 © 2026.All rights reserved
 Privacy policy 
 Terms and conditions 

 Let’s talk
 close 
 Contact us.
 contact@airmyne.com Linkedin 

 
 
 
 

 Team Advisors 
 Team
 Sudip Mukhopadhyay
 Chief Executive Officer & Co-founder
 in 

 Mark Cyffka
 Chief Operational Officer & Co-founder
 in 

 Jan Huckfeldt
 Chief Commercial Officer
 in 

 Valerie Wilson
 Head of Deployment
 in 

 Bart S
```

- **Mark Cyffka** — evidence `https://airmyne.com/about/`

```text
rivacy policy 
 Terms and conditions 

 Let’s talk
 close 
 Contact us.
 contact@airmyne.com Linkedin 

 
 
 
 

 Team Advisors 
 Team
 Sudip Mukhopadhyay
 Chief Executive Officer & Co-founder
 in 

 Mark Cyffka
 Chief Operational Officer & Co-founder
 in 

 Jan Huckfeldt
 Chief Commercial Officer
 in 

 Valerie Wilson
 Head of Deployment
 in 

 Bart Scherpbier
 Sr. Director, Mechanical Engineering
 in 

 Cy
```

**6. Founder database IDs and timestamps**

| DB ID | Name | Created (first insert) | Updated (this validation) | Extraction |
| --- | --- | --- | --- | --- |
| `227a4a5c-63d1-4b95-8560-b13868055b9e` | Sudip Mukhopadhyay | `2026-11-28T13:11:40.561649` | `2026-11-29T02:10:45.560275` | `llm` |
| `a4ec7cbc-309b-4043-9dbe-84f07d9f823f` | Mark Cyffka | `2026-11-28T13:11:40.562838` | `2026-11-29T02:10:45.583499` | `llm` |

**7. LinkedIn / public profile URLs**

- Sudip Mukhopadhyay: `https://www.linkedin.com/in/sudip/ ` (`VERIFIED`)
- Mark Cyffka: `https://www.linkedin.com/in/markcyffka/` (`VERIFIED`)

**8. Email discovery result**

- Sudip Mukhopadhyay: status `unavailable` · verified public email `none` · unverified/general `contact@airmyne.com` · contact channel `UNVERIFIED_EMAIL`
- Mark Cyffka: status `unavailable` · verified public email `none` · unverified/general `contact@airmyne.com` · contact channel `UNVERIFIED_EMAIL`

**9. Did the records exist before this execution?**

- Baseline before validation (7): Bart Scherpbier, Gulnar Tuli, Jan Huckfeldt, Jun Seon Hong, Mark Cyffka, Sudip Mukhopadhyay, Valerie Wilson
- After validation (2): Mark Cyffka, Sudip Mukhopadhyay
- Created during this validation: none
- Removed during this validation: Bart Scherpbier, Gulnar Tuli, Jan Huckfeldt, Jun Seon Hong, Valerie Wilson

**10. Was any seed, fixture, hardcoded mapping or mock used?**

- **No.** Only the startup name was selected by the harness. Founder names,
  roles, profile links and emails were produced by the live pipeline. No
  factories, fixtures, seed rows or mocked HTTP responses were used.

**Run result:** `{"ok": true, "status": "VERIFIED", "created": 0, "updated": 2, "founders": 2, "pages": ["https://airmyne.com/", "https://airmyne.com/about/", "https://airmyne.com/#contact", "https://airmyne.com/contact/", "https://www.ycombinator.com/companies/airmyne"], "extraction_method": "llm", "reason": null}`

---

## 3.4 Case 4 — No publicly identifiable founders

**1. Startup and database ID**

- Name: **AIPMAndy**
- `startup_companies.id`: `5e0ee486-96e3-496a-afd7-aa9f41ca9fb2`
- Website: `https://aipmandy.github.io/FreeFound/`
- Founder discovery status: `NOT_FOUND`
- Extraction method: `llm`
- `founder_checked_at`: `2026-11-29T02:10:45.609288`

**2. Discovery source and source URL**

- `discovery_source`: `github`

| Source row | Type | URL | Retrieved |
| --- | --- | --- | --- |
| `b9d44a17-dd62-4916-9caf-70c085b1e0a5` | `github` | `https://github.com/AIPMAndy/FreeFound` | `2026-11-28T11:43:59.392354` |
| `f849cf4c-7321-4c8c-9dcd-b0c1be7ce0c3` | `website` | `https://aipmandy.github.io/FreeFound/` | `2026-11-28T15:12:02.176288` |

**3. Website research URLs and HTTP statuses**

Latest run: **1 unique successful / 9 unique failed** fetches.

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| OK | 200 | `homepage` | `https://aipmandy.github.io/FreeFound` | https://aipmandy.github.io/FreeFound/ |
| FAILED | 404 | `team` | `https://aipmandy.github.io/FreeFound/about` | HTTP 404 for https://aipmandy.github.io/FreeFound/about |
| FAILED | 404 | `team` | `https://aipmandy.github.io/FreeFound/team` | HTTP 404 for https://aipmandy.github.io/FreeFound/team |
| FAILED | 404 | `team` | `https://aipmandy.github.io/FreeFound/leadership` | HTTP 404 for https://aipmandy.github.io/FreeFound/leadership |
| FAILED | 404 | `team` | `https://aipmandy.github.io/FreeFound/people` | HTTP 404 for https://aipmandy.github.io/FreeFound/people |
| FAILED | 404 | `team` | `https://aipmandy.github.io/FreeFound/company` | HTTP 404 for https://aipmandy.github.io/FreeFound/company |
| FAILED | 404 | `team` | `https://aipmandy.github.io/FreeFound/about-us` | HTTP 404 for https://aipmandy.github.io/FreeFound/about-us |
| FAILED | 404 | `contact` | `https://aipmandy.github.io/FreeFound/contact` | HTTP 404 for https://aipmandy.github.io/FreeFound/contact |
| FAILED | 404 | `contact` | `https://aipmandy.github.io/FreeFound/contact-us` | HTTP 404 for https://aipmandy.github.io/FreeFound/contact-us |
| FAILED | 404 | `homepage` | `https://aipmandy.github.io/FreeFound/careers` | HTTP 404 for https://aipmandy.github.io/FreeFound/careers |

**4. Extracted founder names and designations**

_No founder rows were created. The pipeline returned `NOT_FOUND` rather than
a placeholder person._

**5. Exact evidence excerpts**

No excerpt exists because no person was extracted. The fetched homepage was
the GitHub Pages project page; no About/Team/Leadership/Contact page existed.

**6. Founder database IDs and timestamps**

—

**7. LinkedIn / public profile URLs**

- none

**8. Email discovery result**

- none

**9. Did the records exist before this execution?**

- Baseline before validation (0): none
- After validation (0): none
- Created during this validation: none
- Removed during this validation: none

**10. Was any seed, fixture, hardcoded mapping or mock used?**

- **No.** Only the startup name was selected by the harness. Founder names,
  roles, profile links and emails were produced by the live pipeline. No
  factories, fixtures, seed rows or mocked HTTP responses were used.

**Run result:** `{"ok": true, "status": "NOT_FOUND", "created": 0, "updated": 0, "founders": 0, "pages": ["https://aipmandy.github.io/FreeFound/"], "extraction_method": "llm", "reason": null}`

---

## 3.5 Case 5 — Website inaccessible or returns an error

**1. Startup and database ID**

- Name: **Airmada**
- `startup_companies.id`: `a0db040c-6812-423e-938d-adf67e38b5f4`
- Website: `http://www.airmada.com`
- Founder discovery status: `PARTIALLY_VERIFIED`
- Extraction method: `llm`
- `founder_checked_at`: `2026-11-29T02:11:12.356956`

**2. Discovery source and source URL**

- `discovery_source`: `yc_directory`

| Source row | Type | URL | Retrieved |
| --- | --- | --- | --- |
| `f15b4d12-d46a-4a97-8aa6-84b664cff227` | `yc_directory` | `https://www.ycombinator.com/companies/airmada` | `2026-11-28T11:44:04.183312` |

**3. Website research URLs and HTTP statuses**

Latest run: **1 unique successful / 10 unique failed** fetches.

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| FAILED | 403 | `homepage` | `http://www.airmada.com` | HTTP 403 for http://www.airmada.com |
| FAILED | 404 | `team` | `http://www.airmada.com/about` | HTTP 404 for http://www.airmada.com/about |
| FAILED | 404 | `team` | `http://www.airmada.com/team` | HTTP 404 for http://www.airmada.com/team |
| FAILED | 404 | `team` | `http://www.airmada.com/leadership` | HTTP 404 for http://www.airmada.com/leadership |
| FAILED | 404 | `team` | `http://www.airmada.com/people` | HTTP 404 for http://www.airmada.com/people |
| FAILED | 404 | `team` | `http://www.airmada.com/company` | HTTP 404 for http://www.airmada.com/company |
| FAILED | 404 | `team` | `http://www.airmada.com/about-us` | HTTP 404 for http://www.airmada.com/about-us |
| FAILED | 404 | `contact` | `http://www.airmada.com/contact` | HTTP 404 for http://www.airmada.com/contact |
| FAILED | 404 | `contact` | `http://www.airmada.com/contact-us` | HTTP 404 for http://www.airmada.com/contact-us |
| FAILED | 404 | `homepage` | `http://www.airmada.com/careers` | HTTP 404 for http://www.airmada.com/careers |
| OK | 200 | `registry` | `https://www.ycombinator.com/companies/airmada` | https://www.ycombinator.com/companies/airmada |

**4. Extracted founder names and designations**

| Name | Designation | Identity | Designation | Profile | Email | Contact status |
| --- | --- | --- | --- | --- | --- | --- |
| **Dan Danay** | Founder/CEO | `PARTIALLY_VERIFIED` | `PARTIALLY_VERIFIED` | `NOT_FOUND` | `unavailable` | `CONTACT_NOT_FOUND` |
| **Boris Lipchin** | Founder/CTO | `PARTIALLY_VERIFIED` | `VERIFIED` | `NOT_FOUND` | `unavailable` | `CONTACT_NOT_FOUND` |

**5. Exact evidence excerpts**

- **Dan Danay** — evidence `https://www.ycombinator.com/companies/airmada`

```text
Combinator Logo Summer 2015 

 
Inactive

 Drones
 Logistics
 Boston
 

 Company 
 Jobs 0 
 http://www.airmada.com
 

 
 Autonomous ground stations for drones
 Airmada Inc. was founded out of MIT by Dan Danay. The mission of the company is to revolutionize commercial drone services by enabling efficient and reliable drone use for commercial and industrial purposes.
Airmada designs and builds automated gro
```

- **Boris Lipchin** — evidence `https://www.ycombinator.com/companies/airmada`

```text
. Founded keyTango (MPC-powered crypto clearing house) and Airmada (YC W16, automated drone stations). MIT Sloan MBA. Captain in Israeli Navy, commanded missile ship and naval electronics school.

 
 Boris Lipchin Founder/CTO

 
 Boris Lipchin Founder/CTO

 
 Airmada 

 Batch: Summer 2015 
 Team Size: 2 
 Status: 
Inactive 
 Location: Boston 
 
 

 Footer
 Y Combinator Make something people want.

 Programs
 Y
```

**6. Founder database IDs and timestamps**

| DB ID | Name | Created (first insert) | Updated (this validation) | Extraction |
| --- | --- | --- | --- | --- |
| `be3c9633-4180-4d5c-aa8e-5919a17e3604` | Dan Danay | `2026-11-28T16:43:50.626571` | `2026-11-29T02:11:27.741027` | `llm` |
| `200d29d6-17f3-44a4-9a40-5ae24b653694` | Boris Lipchin | `2026-11-28T16:43:50.735930` | `2026-11-29T02:11:27.780580` | `llm` |

**7. LinkedIn / public profile URLs**

- Dan Danay: none recorded (`NOT_FOUND`) — no URL was guessed
- Boris Lipchin: none recorded (`NOT_FOUND`) — no URL was guessed

**8. Email discovery result**

- Dan Danay: status `unavailable` · verified public email `none` · unverified/general `none` · contact channel `CONTACT_NOT_FOUND`
- Boris Lipchin: status `unavailable` · verified public email `none` · unverified/general `none` · contact channel `CONTACT_NOT_FOUND`

**9. Did the records exist before this execution?**

- Baseline before validation (0): none
- After validation (2): Boris Lipchin, Dan Danay
- Created during this validation: Boris Lipchin, Dan Danay
- Removed during this validation: none
- Duplicate-prevention second pass: created=0, updated=2, same IDs=True (2 → 2)

**10. Was any seed, fixture, hardcoded mapping or mock used?**

- **No.** Only the startup name was selected by the harness. Founder names,
  roles, profile links and emails were produced by the live pipeline. No
  factories, fixtures, seed rows or mocked HTTP responses were used.

**Run result:** `{"ok": true, "status": "PARTIALLY_VERIFIED", "created": 0, "updated": 2, "founders": 2, "pages": ["https://www.ycombinator.com/companies/airmada"], "extraction_method": "llm", "reason": null}`

---

## 3.6 Case 6 — Existing founder record that needs re-verification

**1. Startup and database ID**

- Name: **Airfordable**
- `startup_companies.id`: `9c1a7b48-6ab8-4b3c-afca-4723faba8b32`
- Website: `http://www.airfordable.com`
- Founder discovery status: `VERIFIED`
- Extraction method: `llm`
- `founder_checked_at`: `2026-11-29T02:11:27.801213`

**2. Discovery source and source URL**

- `discovery_source`: `yc_directory`

| Source row | Type | URL | Retrieved |
| --- | --- | --- | --- |
| `015d2cae-4e78-4c05-b036-72db65c24ebf` | `yc_directory` | `https://www.ycombinator.com/companies/airfordable` | `2026-11-28T11:44:04.180476` |
| `0d68256d-28ae-460b-a80b-348516371ba9` | `website` | `https://www.airfordable.com/` | `2026-11-28T15:11:33.070998` |

**3. Website research URLs and HTTP statuses**

Latest run: **4 unique successful / 8 unique failed** fetches.

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| OK | 200 | `homepage` | `http://www.airfordable.com` | https://www.airfordable.com/ |
| OK | 200 | `homepage` | `https://www.airfordable.com/our-story` | https://www.airfordable.com/our-story/ |
| FAILED | 404 | `team` | `http://www.airfordable.com/about` | HTTP 404 for http://www.airfordable.com/about |
| FAILED | 404 | `team` | `http://www.airfordable.com/team` | HTTP 404 for http://www.airfordable.com/team |
| FAILED | 404 | `team` | `http://www.airfordable.com/leadership` | HTTP 404 for http://www.airfordable.com/leadership |
| FAILED | 404 | `team` | `http://www.airfordable.com/people` | HTTP 404 for http://www.airfordable.com/people |
| FAILED | 404 | `team` | `http://www.airfordable.com/company` | HTTP 404 for http://www.airfordable.com/company |
| FAILED | 404 | `team` | `http://www.airfordable.com/about-us` | HTTP 404 for http://www.airfordable.com/about-us |
| FAILED | 404 | `contact` | `http://www.airfordable.com/contact` | HTTP 404 for http://www.airfordable.com/contact |
| FAILED | 404 | `contact` | `http://www.airfordable.com/contact-us` | HTTP 404 for http://www.airfordable.com/contact-us |
| OK | 200 | `homepage` | `http://www.airfordable.com/careers` | https://www.airfordable.com/careers/ |
| OK | 200 | `registry` | `https://www.ycombinator.com/companies/airfordable` | https://www.ycombinator.com/companies/airfordable |

**4. Extracted founder names and designations**

| Name | Designation | Identity | Designation | Profile | Email | Contact status |
| --- | --- | --- | --- | --- | --- | --- |
| **Emmanuel Buah** | Co-Founder; Product / Tech | `VERIFIED` | `VERIFIED` | `NOT_FOUND` | `unavailable` | `UNVERIFIED_EMAIL` |
| **Ama Marfo** | Co-Founder; Operations / Finance | `VERIFIED` | `VERIFIED` | `NOT_FOUND` | `unavailable` | `UNVERIFIED_EMAIL` |

**5. Exact evidence excerpts**

- **Emmanuel Buah** — evidence `https://www.airfordable.com/our-story/`

```text
upport system: Y Combinator and others
 We are grateful for well-established advisors and investors like Y Combinator and others. They support us so we can support you.

 

 
 Leadership
 
 
 
 
 
 
 Emmanuel Buah
 Product / Tech

 
 
 
 Ama Marfo
 Operations / Finance

 
 
 
 Andrew Stiegmann
 Engineering / DevOps

 

 
 We&#x27;re backed by
 Michael Siebel
 Partner / CEO
 Y Combinator

 
 
 
 
 
 

 Arlan Ha
```

- **Ama Marfo** — evidence `https://www.airfordable.com/our-story/`

```text
or my flight when I needed it. Saving to purchase only meant watching the price of the flight continue to go up, while the available credit on my credit card was still not enough for the ticket.” 
 - Ama Marfo, Co-Founder of Airfordable

 
 The dilemmas presented by credit cards and budgeting are familiar to many people, and it was out of these struggles that Airfordable was born. With the belief that trav
```

**6. Founder database IDs and timestamps**

| DB ID | Name | Created (first insert) | Updated (this validation) | Extraction |
| --- | --- | --- | --- | --- |
| `5652c157-c639-4271-ae45-b3559df579f3` | Emmanuel Buah | `2026-11-28T12:01:45.211821` | `2026-11-29T02:11:54.719013` | `llm` |
| `91f53e3b-d1e9-4b71-869a-ce94ed244e17` | Ama Marfo | `2026-11-28T12:01:45.214204` | `2026-11-29T02:11:54.793649` | `llm` |

**7. LinkedIn / public profile URLs**

- Emmanuel Buah: none recorded (`NOT_FOUND`) — no URL was guessed
- Ama Marfo: none recorded (`NOT_FOUND`) — no URL was guessed

**8. Email discovery result**

- Emmanuel Buah: status `unavailable` · verified public email `none` · unverified/general `team@airfordable.com` · contact channel `UNVERIFIED_EMAIL`
- Ama Marfo: status `unavailable` · verified public email `none` · unverified/general `team@airfordable.com` · contact channel `UNVERIFIED_EMAIL`

**9. Did the records exist before this execution?**

- Baseline before validation (4): Ama Marfo, Arlan Hamilton, Emmanuel Buah, Michael Siebel
- After validation (2): Ama Marfo, Emmanuel Buah
- Created during this validation: none
- Removed during this validation: Arlan Hamilton, Michael Siebel

**10. Was any seed, fixture, hardcoded mapping or mock used?**

- **No.** Only the startup name was selected by the harness. Founder names,
  roles, profile links and emails were produced by the live pipeline. No
  factories, fixtures, seed rows or mocked HTTP responses were used.

**Run result:** `{"ok": true, "status": "VERIFIED", "created": 0, "updated": 2, "founders": 2, "pages": ["https://www.airfordable.com/", "https://www.airfordable.com/our-story/", "https://www.airfordable.com/careers/", "https://www.ycombinator.com/companies/airfordable"], "extraction_method": "llm", "reason": null}`

---

## 3.7 Case 7 — Public founder profile links but no public email

**1. Startup and database ID**

- Name: **Adalat AI**
- `startup_companies.id`: `c87cc568-def7-49d1-bd8c-58fe0dc2c6ae`
- Website: `https://adalat.ai/`
- Founder discovery status: `VERIFIED`
- Extraction method: `llm`
- `founder_checked_at`: `2026-11-29T02:11:54.828388`

**2. Discovery source and source URL**

- `discovery_source`: `yc_directory`

| Source row | Type | URL | Retrieved |
| --- | --- | --- | --- |
| `bc4e5872-e9d7-495f-bc1f-bdd4df11cb04` | `yc_directory` | `https://www.ycombinator.com/companies/adalat-ai` | `2026-11-28T11:44:04.201114` |
| `cde420e5-718b-4b5e-8620-d7e07ec52077` | `website` | `https://www.adalat.ai/` | `2026-11-28T15:56:05.600934` |

**3. Website research URLs and HTTP statuses**

Latest run: **7 unique successful / 7 unique failed** fetches.

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| OK | 200 | `homepage` | `https://adalat.ai` | https://www.adalat.ai/ |
| OK | 200 | `contact` | `https://www.adalat.ai/#contact` | https://www.adalat.ai/#contact |
| OK | 200 | `homepage` | `https://www.adalat.ai/careers` | https://www.adalat.ai/careers |
| OK | 200 | `team` | `https://www.adalat.ai/about-us` | https://www.adalat.ai/about-us |
| FAILED | 404 | `team` | `https://adalat.ai/about` | HTTP 404 for https://adalat.ai/about |
| FAILED | 404 | `team` | `https://adalat.ai/team` | HTTP 404 for https://adalat.ai/team |
| FAILED | 404 | `team` | `https://adalat.ai/leadership` | HTTP 404 for https://adalat.ai/leadership |
| FAILED | 404 | `team` | `https://adalat.ai/people` | HTTP 404 for https://adalat.ai/people |
| FAILED | 404 | `team` | `https://adalat.ai/company` | HTTP 404 for https://adalat.ai/company |
| OK | 200 | `team` | `https://adalat.ai/about-us` | https://www.adalat.ai/about-us |
| FAILED | 404 | `contact` | `https://adalat.ai/contact` | HTTP 404 for https://adalat.ai/contact |
| FAILED | 404 | `contact` | `https://adalat.ai/contact-us` | HTTP 404 for https://adalat.ai/contact-us |
| OK | 200 | `homepage` | `https://adalat.ai/careers` | https://www.adalat.ai/careers |
| OK | 200 | `registry` | `https://www.ycombinator.com/companies/adalat-ai` | https://www.ycombinator.com/companies/adalat-ai |

**4. Extracted founder names and designations**

| Name | Designation | Identity | Designation | Profile | Email | Contact status |
| --- | --- | --- | --- | --- | --- | --- |
| **Arghya Bhattacharya** | Co-founder and Chief Technology Officer | `VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `PROFILE_ONLY` |
| **Utkarsh Saxena** | Co-founder and Chief Executive Officer | `VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `PROFILE_ONLY` |

**5. Exact evidence excerpts**

- **Arghya Bhattacharya** — evidence `https://www.adalat.ai/about-us`

```text
yer in India’s LGBTQ+ rights
 movement, contributing to the campaign for marriage equality before the Supreme Court of India ( The
 Independent , Outlook
 India and NDTV ) . 

 

 
 Read less

 

 

 Arghya Bhattacharya

 
 
 Co-founder and Chief Technology Officer

 Arghya Bhattacharya , co-founder and CTO, is a leading AI and machine learning researcher. He holds a
 bachelor’s in computer science and a master’s in
```

- **Utkarsh Saxena** — evidence `https://www.adalat.ai/about-us`

```text
30-50%

 Reduction in case timelines

 
 30-50%

 Reduction in case timelines

 
 30-50%

 Reduction in case timelines

 
 
 Our People

 Meet the people who are the heart of the team

 Founders

 

 Utkarsh Saxena​​

 
 
 Co-founder and Chief Executive Officer

 Utkarsh Saxena, co-founder & CEO, has seen the legal system from multiple vantage points. He was a law clerk on the Supreme Court of India, practiced
```

**6. Founder database IDs and timestamps**

| DB ID | Name | Created (first insert) | Updated (this validation) | Extraction |
| --- | --- | --- | --- | --- |
| `5d406e69-f6fb-42ee-ae8d-c75bdfd77782` | Arghya Bhattacharya | `2026-11-28T15:56:13.559161` | `2026-11-29T02:12:14.916733` | `llm` |
| `ab3f1158-d36a-475d-b283-d2a7689500ba` | Utkarsh Saxena | `2026-11-29T01:57:31.518691` | `2026-11-29T02:12:14.813127` | `llm` |

**7. LinkedIn / public profile URLs**

- Arghya Bhattacharya: `https://www.linkedin.com/in/arghya-bhattacharya/` (`VERIFIED`)
- Utkarsh Saxena: `https://www.linkedin.com/in/utkarsh-saxena-2048636a/` (`VERIFIED`)

**8. Email discovery result**

- Arghya Bhattacharya: status `unavailable` · verified public email `none` · unverified/general `none` · contact channel `PROFILE_ONLY`
- Utkarsh Saxena: status `unavailable` · verified public email `none` · unverified/general `none` · contact channel `PROFILE_ONLY`

**9. Did the records exist before this execution?**

- Baseline before validation (2): Arghya Bhattacharya, Vishal Sikka
- After validation (2): Arghya Bhattacharya, Utkarsh Saxena
- Created during this validation: Utkarsh Saxena
- Removed during this validation: Vishal Sikka

**10. Was any seed, fixture, hardcoded mapping or mock used?**

- **No.** Only the startup name was selected by the harness. Founder names,
  roles, profile links and emails were produced by the live pipeline. No
  factories, fixtures, seed rows or mocked HTTP responses were used.

**Run result:** `{"ok": true, "status": "VERIFIED", "created": 0, "updated": 2, "founders": 2, "pages": ["https://www.adalat.ai/", "https://www.adalat.ai/#contact", "https://www.adalat.ai/careers", "https://www.adalat.ai/about-us", "https://www.ycombinator.com/companies/adalat-ai"], "extraction_method": "llm", "reason": null}`

---

## 4. Cross-cutting checks

| Requirement | Evidence |
| --- | --- |
| Duplicate prevention | AiPrise and Airmada second passes returned `created=0`, same founder IDs; unique constraint `(startup_id, name_normalized)`. |
| No guessed emails | Every founder above has `public_email=''`; statuses are `unavailable` / `PROFILE_ONLY` / `CONTACT_FORM_AVAILABLE` / `UNVERIFIED_EMAIL`. |
| PROFILE_ONLY preserved | Adalat AI and AiPrise founders store LinkedIn URLs with `contact_status=PROFILE_ONLY`. |
| Identity vs designation vs profile vs email | Four separate fields are stored and returned by the API (`identity_verification_status`, `designation_verification_status`, `profile_verification_status`, `email_verification_status`). |
| Fetched vs failed pages | `founder_fetch_log` records every URL with status, error and timestamp. Example: Airmada website `403`, AIPMAndy nine `404`s. |
| Extraction method + timestamp | `founder_extraction_method=llm`, per-row `extraction_method=llm`, `founder_checked_at` and `last_verified_at`. |
| Profile association | Wrong shared-grid URL found and fixed; Quivly's ambiguous profile was cleared instead of mis-attributed. |
| Investor/advisor exclusion | Airfordable's `Michael Siebel` and `Arlan Hamilton` (backers section) were removed; the two real co-founders remained. |
| No founder invention | AIPMAndy returned `NOT_FOUND` with zero rows after nine failed page fetches. |

## 5. Defects found and fixed during execution

1. **Profile mis-attribution.** Quivly's Tanay Agrawal initially received
   Chandrika Maheshwari's LinkedIn URL because the parser used a shared team
   container. Fixed by walking to the smallest ancestor with exactly one
   LinkedIn link and rejecting `/company/` pages. Ambiguous links are now
   cleared, not guessed.
2. **Investor/advisor false positives.** Airfordable stored YC partner Michael
   Siebel and Backstage Capital's Arlan Hamilton as founders because their
   roles contain “Partner”. Fixed with a backer-section context guard; both
   rows were removed and the two real co-founders remained.
3. **Naive/aware datetime crash.** The 24-hour founder cache compared SQLite's
   naive `founder_checked_at` with an aware UTC timestamp, so pipeline founder
   discovery crashed for previously checked companies. Fixed with `ensure_utc`.
4. **Missing fetch evidence.** Failed pages were silently swallowed before this
   validation. Added `founder_fetch_log` with HTTP status and error text.

## 6. Verification commands

```text
cd backend
python -m pytest -q                     # 126 passed
python -m alembic current               # 5f9c2a1b3d70 (head)
python -m alembic check                 # No new upgrade operations detected
python -m scripts.founder_discovery_validation
```

Frontend: `npm run build` (TypeScript + Vite) passed.

## 7. Honest limitations

- **Quivly AI recall:** the YC page names two co-founders, but the LLM pass
  returned only Tanay Agrawal. Chandrika Maheshwari is visible in the stored
  YC excerpt but has no founder row. This is a real recall gap, not a claim of
  completeness.
- **Airfordable recall:** the Leadership section also lists Andrew Stiegmann
  (Engineering/DevOps), but the extraction pass returned only the two
  co-founders. The investor rows were removed; Andrew is not stored.
- **AirMyne / Airfordable removals** happened in the guard run at 02:00 UTC,
  before the final harness pass. The baseline-vs-final tables above show the
  exact rows removed; the final pass confirms the stable result.
- **No verified public founder email** was found in any of the seven cases.
  No address was guessed. Where a general company address exists, it is stored
  as `unverified_email` with `contact_status=UNVERIFIED_EMAIL`, never as a
  verified personal email.
- **Profile links were not fetched.** The stored LinkedIn URLs are the hrefs
  present on the company's own page next to that person. LinkedIn itself was
  not crawled (it blocks automated access), so `profile_verification_status=VERIFIED`
  means “attributed from the company page”, not “LinkedIn page fetched”.
- **AIPMAndy** is a GitHub-discovered project page rather than a company site;
  it is included precisely because no public founder is identifiable there.
- **Database:** validation ran on SQLite. PostgreSQL is running but pgvector is
  unavailable, so the PostgreSQL cut-over remains blocked (documented in
  `PHASE2_ACCEPTANCE_REPORT.md`).

## 8. Reproduction

```bash
cd backend
python -m scripts.founder_discovery_validation
cat ../FOUNDER_DISCOVERY_VALIDATION_REPORT.md
```

The machine-readable evidence is written to `D:\temp\founder_validation.json`;
the live trace helper is `python -m scripts.startup_trace <startup>`.
