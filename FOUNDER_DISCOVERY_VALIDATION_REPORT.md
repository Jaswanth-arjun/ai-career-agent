# FOUNDER DISCOVERY — 20-STARTUP LIVE VALIDATION REPORT

_Run ID `75cfff22-f09c-4277-92f7-b2e4904d745a` · started `2026-11-29T03:52:17.450188+00:00` · finished `2026-11-29T03:58:21.805054+00:00` · duration 364.4 s_

Every startup, founder, URL, HTTP status, excerpt, database ID and timestamp below was produced by executing the production founder-discovery service against live HTTP sources. No founder names, designations, emails or profile URLs were supplied to the pipeline.

## 0. Execution facts

| Item | Value |
| --- | --- |
| Execution run ID | `75cfff22-f09c-4277-92f7-b2e4904d745a` |
| Start / finish (UTC) | `2026-11-29T03:52:17.450188+00:00` → `2026-11-29T03:58:21.805054+00:00` |
| Wall-clock duration | 364.4 s |
| Provider | `bynara` · model `gpt-6-luna` |
| Embeddings | `local-hash (set BYNARA_EMBEDDING_MODEL for remote embeddings)` |
| Database | `sqlite` (`backend/data/career_agent.db`) |
| Passes per startup | 2 (initial discovery + repeatability) |
| Startups tested | 20 |
| Pipeline entry point | `app.services.founders.discover_founders(db, company, force=True)` |

### Provider usage (measured, not estimated)

| Counter | Value |
| --- | ---: |
| `chat_attempts` | 36 |
| `chat_successes` | 36 |
| `chat_failures` | 0 |
| `structured_llm` | 36 |
| `structured_fallback` | 0 |
| `text_llm` | 0 |
| `text_fallback` | 0 |
| `embed_calls` | 0 |
| `embed_fallback` | 0 |
| `prompt_tokens` | 99262 |
| `completion_tokens` | 8821 |

Founder extraction issued **36 successful structured LLM calls** and **0 heuristic fallbacks** across both passes. `chat_attempts` counts every HTTP request to the provider, including the one retry some OpenAI-compatible gateways need when they reject `response_format`.

### Discovery runs that populated these rows (provenance)

| Run ID | Type | Status | Started (UTC) | Duration | Companies created / updated | Founder stats |
| --- | --- | --- | --- | ---: | --- | --- |
| `19e8c95a-42a3-440f-a51a-165ae0c20bc6` | `manual` | `completed` | `2026-11-29 02:05:25.937936` | 80 s | 0 / 50 | 5 |
| `6399b3d3-6adc-440d-9b6c-83bd9a863fdb` | `manual` | `completed` | `2026-11-29 02:02:39.959265` | 104 s | 50 / 0 | 7 |
| `309466e4-6ef8-472d-83ac-d7dd9e1861ea` | `manual` | `completed` | `2026-11-28 15:55:54.286852` | 46 s | 2 / 0 | 4 |
| `44285dee-fce3-4101-a926-3a331a607935` | `manual` | `completed` | `2026-11-28 15:41:00.977013` | 126 s | 0 / 0 | 6 |
| `a611720d-8d00-4d7d-b192-87f20de195b9` | `manual` | `completed` | `2026-11-28 13:45:08.537939` | 382 s | 14 / 96 | 0 |
| `6a4e2524-2f62-4527-95ff-df1dec072962` | `manual` | `completed` | `2026-11-28 13:38:35.681660` | 343 s | 0 / 112 | 0 |
| `74091a01-dcdc-475d-bfa4-139a8a326364` | `manual` | `completed` | `2026-11-28 13:04:50.225504` | 604 s | 0 / 112 | 20 |
| `f42261cb-22f7-43dc-afe2-c3bc47871bfb` | `manual` | `failed` | `2026-11-28 12:59:36.220405` | 0 s | 4 / 108 | — |

The founder-validation execution above is a dedicated harness run (`75cfff22-f09c-4277-92f7-b2e4904d745a`), not a `DiscoveryRun`. Each selected startup's provenance is the `startup_sources` row shown in its section (source type, URL, retrieval timestamp).

## 1. Startup selection (Phase 1)

Selection was fixed **before** any founder-discovery call and is outcome-independent:

- Rule: active + real company website (for yc_directory/github), exclude Ailit and the previous seven cases, fixed source quotas, industry-bucketed round-robin ordered by MD5(company UUID).
- Excluded: `Ailit` (already validated) and the seven startups from the earlier 7-case run (`AiPrise`, `Quivly AI`, `AirMyne`, `Airmada`, `Airfordable`, `Adalat AI`, `AIPMAndy`). That earlier report remains in git history at commit `fc24b1b`; this report supersedes it.
- Quotas reflect the live database supply: only `yc_directory` and `github` rows store a real company website. `product_hunt` and `arbeitnow` rows store no website, so one row from each is included to exercise and report the honest `NOT_FOUND` path for those sources.

| Source | Quota | Eligible pool | Selected |
| --- | ---: | ---: | --- |
| `yc_directory` | 15 | 88 | Airhart Aeronautics, Airweave, Munito AI, AirPair, Callbook AI, Shape (ShapeScale), Aikido Technologies, Airbyte, AICE, Outschool, Airthium, FutureAdvisor, TetraScience, Oklo, AI Insurance |
| `github` | 3 | 15 | alvinunreal, AIDevGTM, the-penguins-club |
| `product_hunt` | 1 | 33 | slay |
| `arbeitnow` | 1 | 43 | Machine Learning Reply |

### The 20 startups

| # | Startup | `startup_companies.id` | Discovery source | Industry | Website |
| ---: | --- | --- | --- | --- | --- |
| 1 | **Airhart Aeronautics** | `132b0384-e9ae-4513-9f3c-f7ec5f1003cc` | `yc_directory` | Aerospace | https://www.airhartaero.com/ |
| 2 | **Airweave** | `b85cdc97-8a48-4a63-8a18-7471c6fe1502` | `yc_directory` | AI / Data Retrieval | https://airweave.ai |
| 3 | **Munito AI** | `ae3e5259-414f-47a1-bef7-406c157f3a07` | `yc_directory` | Artificial Intelligence | https://munito.ai |
| 4 | **AirPair** | `18fd1988-c120-49f3-a14a-0700d1e309a9` | `yc_directory` | B2B | http://airpair.com |
| 5 | **Callbook AI** | `9e9f0f97-1a03-42bc-a9f4-d05716b782f5` | `yc_directory` | Collections | https://callbook.ai |
| 6 | **Shape (ShapeScale)** | `7d53d31d-1c5d-410d-a179-4e58d618c342` | `yc_directory` | Consumer | https://shapescale.com |
| 7 | **Aikido Technologies** | `28d1f9be-f1a8-453c-911a-e89f780d5485` | `yc_directory` | Data Centers | https://www.aikidotechnologies.com |
| 8 | **Airbyte** | `d52a0713-9af1-49ed-a7f4-a885953fbea2` | `yc_directory` | Data Integration | https://airbyte.com/ |
| 9 | **AICE** | `88eed6e8-6b89-4dd6-905e-299d90329771` | `yc_directory` | Defense | https://aicepower.com |
| 10 | **Outschool** | `80ed0af0-f225-4bdb-84b4-9b15b615c1fa` | `yc_directory` | Education | http://outschool.com |
| 11 | **Airthium** | `6225992a-808b-449d-a78a-99b7e15d2ee6` | `yc_directory` | Energy | http://www.airthium.com |
| 12 | **FutureAdvisor** | `cdd6fdbe-e204-460d-a6c5-8309c446f84d` | `yc_directory` | Fintech | http://futureadvisor.com |
| 13 | **TetraScience** | `7fc5936f-ffc6-4c10-92a4-e40a814e7dd8` | `yc_directory` | Healthcare | https://www.tetrascience.com |
| 14 | **Oklo** | `9dfa80d3-00bb-431b-aa80-85c6fb29ab4d` | `yc_directory` | Industrials | http://oklo.com |
| 15 | **AI Insurance** | `0e5b4abe-5966-44aa-a164-0240ebb91ce1` | `yc_directory` | Insurtech; insurance management software | https://www.aiinsurance.io |
| 16 | **alvinunreal** | `2cce90e8-042d-404b-a8f6-f4a605f6ecc6` | `github` | artificial intelligence | https://submitlist.io/catalog |
| 17 | **AIDevGTM** | `0bdc78b8-0120-4736-921b-fc0b8de01bb2` | `github` | Developer Tools and AI | https://gtmcofounder.com |
| 18 | **the-penguins-club** | `ef311d3f-04c2-491f-b65a-3af1899f7046` | `github` | Media | https://the-penguins-club.github.io/bd-startups/ |
| 19 | **slay** | `63cc468c-7613-4f8b-a71b-050500c54fcf` | `product_hunt` | artificial intelligence | *(none stored)* |
| 20 | **Machine Learning Reply** | `64ad73d0-f49f-4b82-bb32-6b1a5e90fca2` | `arbeitnow` | artificial intelligence | *(none stored)* |

18 of 20 have a stored company website; 2 have none.

## 2–3. Per-startup execution and database verification (Phases 2–3)

---

### 1. Airhart Aeronautics

- **Startup ID:** `132b0384-e9ae-4513-9f3c-f7ec5f1003cc`
- **Discovery source:** `yc_directory`
- **Source row:** `7753e684-744a-49eb-8f17-49b80cab617b` · `yc_directory` · `https://www.ycombinator.com/companies/airhart-aeronautics` · retrieved `2026-11-28T11:44:04.173316`
- **Source row:** `96eb6c1a-448a-4c39-b7f0-057d9edeef06` · `website` · `https://airhartaero.com/` · retrieved `2026-11-28T13:08:55.459485`
- **Website:** `https://www.airhartaero.com/`
- **Industry:** Aerospace
- **Founder discovery status:** `VERIFIED` · extraction method `llm` · checked at `2026-11-29T03:52:17.618726`
- **Founders identified:** 1
- **Pages fetched:** 8 OK / 6 failed in pass 1; 8 OK / 6 failed in pass 2
- **Pass 1 runtime:** 10783 ms · **Pass 2 runtime:** 10714 ms

**Fetched URLs and HTTP statuses (pass 1)**

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| OK | 200 | `homepage` | `https://www.airhartaero.com` | https://airhartaero.com/ |
| OK | 200 | `team` | `https://airhartaero.com/about` | https://airhartaero.com/about |
| OK | 200 | `contact` | `https://airhartaero.com/contact` | https://airhartaero.com/contact |
| OK | 200 | `team` | `https://www.airhartaero.com/about` | https://airhartaero.com/about |
| FAILED | 404 | `team` | `https://www.airhartaero.com/team` | HTTP 404 for https://www.airhartaero.com/team |
| FAILED | 404 | `team` | `https://www.airhartaero.com/leadership` | HTTP 404 for https://www.airhartaero.com/leadership |
| FAILED | 404 | `team` | `https://www.airhartaero.com/people` | HTTP 404 for https://www.airhartaero.com/people |
| FAILED | 404 | `team` | `https://www.airhartaero.com/company` | HTTP 404 for https://www.airhartaero.com/company |
| FAILED | 404 | `team` | `https://www.airhartaero.com/about-us` | HTTP 404 for https://www.airhartaero.com/about-us |
| OK | 200 | `contact` | `https://www.airhartaero.com/contact` | https://airhartaero.com/contact |
| FAILED | 404 | `contact` | `https://www.airhartaero.com/contact-us` | HTTP 404 for https://www.airhartaero.com/contact-us |
| OK | 200 | `homepage` | `https://www.airhartaero.com/careers` | https://airhartaero.com/careers |
| OK | 200 | `registry` | `https://www.ycombinator.com/companies/airhart-aeronautics` | https://www.ycombinator.com/companies/airhart-aeronautics |

**Founder / leadership records (final state)**

| Name | Role class | Designation | Identity | Designation | Profile | Email | Contact status | Inserted in run 1? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Nikita Ermoshkin** | Founder | Co-founder & CEO/CTO | `VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `CONTACT_FORM_AVAILABLE` | pre-existing |

**Database IDs, timestamps and evidence**

- **Nikita Ermoshkin** · `founders.id = 326bab75-876f-45fd-aa7f-3f5eee11ba55`
  - Evidence URL: `https://airhartaero.com/about`
  - Created: `2026-11-28T13:11:50.830977` · last verified: `2026-11-29T03:52:17.618726` · row updated: `2026-11-29T03:52:28.384490`
  - Extraction method: `llm`
  - Public profile: `https://www.linkedin.com/in/nikita-erm/`
  - Email: status `unavailable` · verified public `none` · general/unverified `none`
  - Evidence excerpt:

    ```text
    ilding the easiest-to-fly, safest personal airplane to remove barriers to flight. Our aircraft will be safer and more intuitive to fly than any other personal aircraft on the market.
    
     Our Team.
    
    
    
     Nikita Ermoshkin
    
     Co-founder & CEO/CTO
    
     ')">
    
     Nikita Ermoshkin is an electrical and systems engineer with experience in electrical, mechanical and software design and a degree in Electrical and Computer Engineeri
    ```

**Run 1 outcome:** created 0 (—), updated 1, removed 1 (Brendan Quinn).

---

### 2. Airweave

- **Startup ID:** `b85cdc97-8a48-4a63-8a18-7471c6fe1502`
- **Discovery source:** `yc_directory`
- **Source row:** `ac73d093-67b8-4ffb-b816-b6287ebf48ce` · `yc_directory` · `https://www.ycombinator.com/companies/airweave` · retrieved `2026-11-28T11:44:04.166123`
- **Source row:** `d48b303a-7064-4aa2-a3c5-96a2e589c159` · `website` · `https://airweave.ai` · retrieved `2026-11-28T11:58:08.842942`
- **Website:** `https://airweave.ai`
- **Industry:** AI / Data Retrieval
- **Founder discovery status:** `NOT_FOUND` · extraction method `llm` · checked at `2026-11-29T03:52:39.128794`
- **Founders identified:** 0
- **Pages fetched:** 5 OK / 7 failed in pass 1; 5 OK / 7 failed in pass 2
- **Pass 1 runtime:** 8367 ms · **Pass 2 runtime:** 6117 ms

**Fetched URLs and HTTP statuses (pass 1)**

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| OK | 200 | `homepage` | `https://airweave.ai` | https://airweave.ai |
| OK | 200 | `homepage` | `https://airweave.ai/blog/how-we-use-airweave-to-improve-airweave` | https://airweave.ai/blog/how-we-use-airweave-to-improve-airweave |
| OK | 200 | `contact` | `https://airweave.ai/contact` | https://airweave.ai/contact |
| FAILED | 404 | `team` | `https://airweave.ai/about` | HTTP 404 for https://airweave.ai/about |
| FAILED | 404 | `team` | `https://airweave.ai/team` | HTTP 404 for https://airweave.ai/team |
| FAILED | 404 | `team` | `https://airweave.ai/leadership` | HTTP 404 for https://airweave.ai/leadership |
| FAILED | 404 | `team` | `https://airweave.ai/people` | HTTP 404 for https://airweave.ai/people |
| FAILED | 404 | `team` | `https://airweave.ai/company` | HTTP 404 for https://airweave.ai/company |
| FAILED | 404 | `team` | `https://airweave.ai/about-us` | HTTP 404 for https://airweave.ai/about-us |
| FAILED | 404 | `contact` | `https://airweave.ai/contact-us` | HTTP 404 for https://airweave.ai/contact-us |
| OK | 200 | `homepage` | `https://airweave.ai/careers` | https://airweave.ai/careers |
| OK | 200 | `registry` | `https://www.ycombinator.com/companies/airweave` | https://www.ycombinator.com/companies/airweave |

**No founder rows.** The pipeline returned `NOT_FOUND`; no placeholder person was created and no name was guessed.

**Run 1 outcome:** created 0 (—), updated 0, removed 0 (—).

---

### 3. Munito AI

- **Startup ID:** `ae3e5259-414f-47a1-bef7-406c157f3a07`
- **Discovery source:** `yc_directory`
- **Source row:** `cab67dc7-90c8-4d0e-91c6-eb44976d8772` · `yc_directory` · `https://www.ycombinator.com/companies/munito-ai` · retrieved `2026-11-28T11:44:04.195792`
- **Source row:** `bee561be-32d5-48c3-b64d-5b9a81b1cff2` · `website` · `https://munito.ai` · retrieved `2026-11-28T14:03:54.722347`
- **Website:** `https://munito.ai`
- **Industry:** Artificial Intelligence
- **Founder discovery status:** `PARTIALLY_VERIFIED` · extraction method `llm` · checked at `2026-11-29T03:52:53.633159`
- **Founders identified:** 1
- **Pages fetched:** 3 OK / 8 failed in pass 1; 3 OK / 8 failed in pass 2
- **Pass 1 runtime:** 11865 ms · **Pass 2 runtime:** 12503 ms

**Fetched URLs and HTTP statuses (pass 1)**

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| OK | 200 | `homepage` | `https://munito.ai` | https://munito.ai |
| OK | 200 | `contact` | `https://munito.ai/contact` | https://munito.ai/contact |
| FAILED | 404 | `team` | `https://munito.ai/about` | HTTP 404 for https://munito.ai/about |
| FAILED | 404 | `team` | `https://munito.ai/team` | HTTP 404 for https://munito.ai/team |
| FAILED | 404 | `team` | `https://munito.ai/leadership` | HTTP 404 for https://munito.ai/leadership |
| FAILED | 404 | `team` | `https://munito.ai/people` | HTTP 404 for https://munito.ai/people |
| FAILED | 404 | `team` | `https://munito.ai/company` | HTTP 404 for https://munito.ai/company |
| FAILED | 404 | `team` | `https://munito.ai/about-us` | HTTP 404 for https://munito.ai/about-us |
| FAILED | 404 | `contact` | `https://munito.ai/contact-us` | HTTP 404 for https://munito.ai/contact-us |
| FAILED | 404 | `homepage` | `https://munito.ai/careers` | HTTP 404 for https://munito.ai/careers |
| OK | 200 | `registry` | `https://www.ycombinator.com/companies/munito-ai` | https://www.ycombinator.com/companies/munito-ai |

**Founder / leadership records (final state)**

| Name | Role class | Designation | Identity | Designation | Profile | Email | Contact status | Inserted in run 1? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Alexey Eryshev** | Founder | Founder/CEO | `PARTIALLY_VERIFIED` | `VERIFIED` | `NOT_FOUND` | `unavailable` | `UNVERIFIED_EMAIL` | pre-existing |

**Database IDs, timestamps and evidence**

- **Alexey Eryshev** · `founders.id = 4b70cfcd-2812-46e1-930a-1edd5c151268`
  - Evidence URL: `https://www.ycombinator.com/companies/munito-ai`
  - Created: `2026-11-29T02:06:08.181624` · last verified: `2026-11-29T03:52:53.633159` · row updated: `2026-11-29T03:53:05.496033`
  - Extraction method: `llm`
  - Public profile: none (`NOT_FOUND`)
  - Email: status `unavailable` · verified public `none` · general/unverified `support@munito.ai`
  - Evidence excerpt:

    ```text
    the former inference lead at Mistral AI, Munito AI is built on one belief: open and independent intelligence, both models and inference, is key to economic growth and prosperity.
    
     Active Founders
    
     Alexey Eryshev Founder/CEO
     Founder at Munito AI, open model AI cloud for Europe.
    I led inference at Mistral AI, where my team built the API and inference products, and I built Le Chat&#x27;s Deep Research. Before
    ```

**Run 1 outcome:** created 0 (—), updated 1, removed 0 (—).

---

### 4. AirPair

- **Startup ID:** `18fd1988-c120-49f3-a14a-0700d1e309a9`
- **Discovery source:** `yc_directory`
- **Source row:** `386005b0-6383-439f-8aa4-bef7d7af29c4` · `yc_directory` · `https://www.ycombinator.com/companies/airpair` · retrieved `2026-11-28T11:44:04.184673`
- **Website:** `http://airpair.com`
- **Industry:** B2B
- **Founder discovery status:** `PARTIALLY_VERIFIED` · extraction method `llm` · checked at `2026-11-29T03:53:18.016866`
- **Founders identified:** 3
- **Pages fetched:** 1 OK / 11 failed in pass 1; 1 OK / 11 failed in pass 2
- **Pass 1 runtime:** 14051 ms · **Pass 2 runtime:** 10552 ms

**Fetched URLs and HTTP statuses (pass 1)**

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| FAILED | 503 | `homepage` | `http://airpair.com` | HTTP 503 for http://airpair.com |
| FAILED | 503 | `team` | `http://airpair.com/about` | HTTP 503 for http://airpair.com/about |
| FAILED | 503 | `team` | `http://airpair.com/team` | HTTP 503 for http://airpair.com/team |
| FAILED | 503 | `team` | `http://airpair.com/leadership` | HTTP 503 for http://airpair.com/leadership |
| FAILED | 503 | `team` | `http://airpair.com/people` | HTTP 503 for http://airpair.com/people |
| FAILED | 503 | `team` | `http://airpair.com/company` | HTTP 503 for http://airpair.com/company |
| FAILED | 503 | `team` | `http://airpair.com/about-us` | HTTP 503 for http://airpair.com/about-us |
| FAILED | 503 | `contact` | `http://airpair.com/contact` | HTTP 503 for http://airpair.com/contact |
| FAILED | 503 | `contact` | `http://airpair.com/contact-us` | HTTP 503 for http://airpair.com/contact-us |
| FAILED | 503 | `homepage` | `http://airpair.com/careers` | HTTP 503 for http://airpair.com/careers |
| OK | 200 | `registry` | `https://www.ycombinator.com/companies/airpair` | https://www.ycombinator.com/companies/airpair |

**Founder / leadership records (final state)**

| Name | Role class | Designation | Identity | Designation | Profile | Email | Contact status | Inserted in run 1? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Maksim Ioffe** | Founder | Founder/COO | `PARTIALLY_VERIFIED` | `VERIFIED` | `NOT_FOUND` | `unavailable` | `CONTACT_NOT_FOUND` | pre-existing |
| **Jonathon Kresner** | Founder | Founder | `PARTIALLY_VERIFIED` | `VERIFIED` | `NOT_FOUND` | `unavailable` | `CONTACT_NOT_FOUND` | pre-existing |
| **Igor Lebovic** | Founder | Founder/CMO | `PARTIALLY_VERIFIED` | `VERIFIED` | `NOT_FOUND` | `unavailable` | `CONTACT_NOT_FOUND` | pre-existing |

**Database IDs, timestamps and evidence**

- **Maksim Ioffe** · `founders.id = fb07c365-c814-41b6-93df-a0f65476b6be`
  - Evidence URL: `https://www.ycombinator.com/companies/airpair`
  - Created: `2026-11-29T02:03:56.444683` · last verified: `2026-11-29T03:53:18.016866` · row updated: `2026-11-29T03:53:32.042875`
  - Extraction method: `llm`
  - Public profile: none (`NOT_FOUND`)
  - Email: status `unavailable` · verified public `none` · general/unverified `none`
  - Evidence excerpt:

    ```text
    ter, and at lower costs.
    
    To find an expert, visit => www.airpair.com/find-an-expert
    
    
     AirPair
    
     Batch: Winter 2014
     Team Size: 2
     Status:
    Inactive
     Location: San Francisco
    
    
    
     Founders
    
     Maksim Ioffe Founder/COO
    
    
     Maksim Ioffe Founder/COO
    
    
     Jonathon Kresner Founder
    
    
     Jonathon Kresner Founder
    
    
     Igor Lebovic Founder/CMO
    
    
     Igor Lebovic Founder/CMO
    
     Footer
     Y Combinator Make something peop
    ```

- **Jonathon Kresner** · `founders.id = d37d7b9b-c13c-476b-9a09-68588f7923b8`
  - Evidence URL: `https://www.ycombinator.com/companies/airpair`
  - Created: `2026-11-29T02:03:56.472415` · last verified: `2026-11-29T03:53:18.016866` · row updated: `2026-11-29T03:53:32.054374`
  - Extraction method: `llm`
  - Public profile: none (`NOT_FOUND`)
  - Email: status `unavailable` · verified public `none` · general/unverified `none`
  - Evidence excerpt:

    ```text
    .airpair.com/find-an-expert
    
    
     AirPair
    
     Batch: Winter 2014
     Team Size: 2
     Status:
    Inactive
     Location: San Francisco
    
    
    
     Founders
    
     Maksim Ioffe Founder/COO
    
    
     Maksim Ioffe Founder/COO
    
    
     Jonathon Kresner Founder
    
    
     Jonathon Kresner Founder
    
    
     Igor Lebovic Founder/CMO
    
    
     Igor Lebovic Founder/CMO
    
     Footer
     Y Combinator Make something people want.
    
     Programs
     YC Program
     Startup School
     Work at a S
    ```

- **Igor Lebovic** · `founders.id = 265bff25-d9fa-4926-87e0-09fc69d9015c`
  - Evidence URL: `https://www.ycombinator.com/companies/airpair`
  - Created: `2026-11-29T02:03:56.492109` · last verified: `2026-11-29T03:53:18.016866` · row updated: `2026-11-29T03:53:32.066423`
  - Extraction method: `llm`
  - Public profile: none (`NOT_FOUND`)
  - Email: status `unavailable` · verified public `none` · general/unverified `none`
  - Evidence excerpt:

    ```text
    014
     Team Size: 2
     Status:
    Inactive
     Location: San Francisco
    
    
    
     Founders
    
     Maksim Ioffe Founder/COO
    
    
     Maksim Ioffe Founder/COO
    
    
     Jonathon Kresner Founder
    
    
     Jonathon Kresner Founder
    
    
     Igor Lebovic Founder/CMO
    
    
     Igor Lebovic Founder/CMO
    
     Footer
     Y Combinator Make something people want.
    
     Programs
     YC Program
     Startup School
     Work at a Startup
     Co-Founder Matching
    
     Resources
     Startup Di
    ```

**Run 1 outcome:** created 0 (—), updated 3, removed 0 (—).

---

### 5. Callbook AI

- **Startup ID:** `9e9f0f97-1a03-42bc-a9f4-d05716b782f5`
- **Discovery source:** `yc_directory`
- **Source row:** `082047ab-14e4-4c23-9e0f-d8ca1c19f540` · `yc_directory` · `https://www.ycombinator.com/companies/callbook-ai` · retrieved `2026-11-28T11:44:04.205250`
- **Source row:** `9f1b0b1d-0f1a-4e55-9e95-676e0026ff02` · `website` · `https://www.callbook.ai/` · retrieved `2026-11-28T14:04:44.720024`
- **Website:** `https://callbook.ai`
- **Industry:** Collections
- **Founder discovery status:** `PARTIALLY_VERIFIED` · extraction method `llm` · checked at `2026-11-29T03:53:42.632133`
- **Founders identified:** 2
- **Pages fetched:** 4 OK / 9 failed in pass 1; 4 OK / 9 failed in pass 2
- **Pass 1 runtime:** 17544 ms · **Pass 2 runtime:** 14495 ms

**Fetched URLs and HTTP statuses (pass 1)**

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| OK | 200 | `homepage` | `https://callbook.ai` | https://www.callbook.ai/ |
| OK | 200 | `homepage` | `https://www.callbook.ai/#customers` | https://www.callbook.ai/#customers |
| FAILED | 404 | `team` | `https://callbook.ai/about` | HTTP 404 for https://callbook.ai/about |
| FAILED | 404 | `team` | `https://callbook.ai/team` | HTTP 404 for https://callbook.ai/team |
| FAILED | 404 | `team` | `https://callbook.ai/leadership` | HTTP 404 for https://callbook.ai/leadership |
| FAILED | 404 | `team` | `https://callbook.ai/people` | HTTP 404 for https://callbook.ai/people |
| FAILED | 404 | `team` | `https://callbook.ai/company` | HTTP 404 for https://callbook.ai/company |
| FAILED | 404 | `team` | `https://callbook.ai/about-us` | HTTP 404 for https://callbook.ai/about-us |
| FAILED | 404 | `contact` | `https://callbook.ai/contact` | HTTP 404 for https://callbook.ai/contact |
| FAILED | 404 | `contact` | `https://callbook.ai/contact-us` | HTTP 404 for https://callbook.ai/contact-us |
| FAILED | 404 | `homepage` | `https://callbook.ai/careers` | HTTP 404 for https://callbook.ai/careers |
| OK | 200 | `registry` | `https://www.ycombinator.com/companies/callbook-ai` | https://www.ycombinator.com/companies/callbook-ai |

**Founder / leadership records (final state)**

| Name | Role class | Designation | Identity | Designation | Profile | Email | Contact status | Inserted in run 1? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Diego Avellaneda** | Founder | Founder/CEO | `PARTIALLY_VERIFIED` | `VERIFIED` | `NOT_FOUND` | `unavailable` | `CONTACT_NOT_FOUND` | pre-existing |
| **Daniel Martinez** | Founder | Founder & Product; CTO | `PARTIALLY_VERIFIED` | `VERIFIED` | `NOT_FOUND` | `unavailable` | `CONTACT_NOT_FOUND` | pre-existing |

**Database IDs, timestamps and evidence**

- **Diego Avellaneda** · `founders.id = 38ccb6d4-5dbf-4072-a4e8-1759a11559ba`
  - Evidence URL: `https://www.ycombinator.com/companies/callbook-ai`
  - Created: `2026-11-28T15:11:00.937282` · last verified: `2026-11-29T03:53:42.632133` · row updated: `2026-11-29T03:54:00.155145`
  - Extraction method: `llm`
  - Public profile: none (`NOT_FOUND`)
  - Email: status `unavailable` · verified public `none` · general/unverified `none`
  - Evidence excerpt:

    ```text
    ions agency for late stage portfolios
     Callbook AI is a collections agency operated by AI. We collect late stage portfolios by finding, contacting and negotiating with borrowers.
    
     Active Founders
    
     Diego Avellaneda Founder/CEO
     CEO at Callbook AI. Applied ML researcher with two peer-reviewed publications on deep learning and embedded systems (TinyML on-device deep learning for indoor tracking; low-cost embedded
    ```

- **Daniel Martinez** · `founders.id = 18e001ae-c8a3-42de-b407-76e8a9c3a0a1`
  - Evidence URL: `https://www.ycombinator.com/companies/callbook-ai`
  - Created: `2026-11-28T15:11:00.940112` · last verified: `2026-11-29T03:53:42.632133` · row updated: `2026-11-29T03:54:00.167489`
  - Extraction method: `llm`
  - Public profile: none (`NOT_FOUND`)
  - Email: status `unavailable` · verified public `none` · general/unverified `none`
  - Evidence excerpt:

    ```text
    T applying TinyML to real-time truck telemetry 6+ years in embedded ML. Former Senior Software Engineer at CI&T, where he built Audi&#x27;s e-commerce car-purchasing platform. Second-time founder
    
    
     Daniel Martinez Founder & Product
     CTO at Callbook AI. CPO at Treble (YC S19). Leading B2B products for 5+ years.
    
    
     Daniel Martinez Founder & Product
    
     CTO at Callbook AI. CPO at Treble (YC S19). Leading B2B produ
    ```

**Run 1 outcome:** created 0 (—), updated 2, removed 0 (—).

---

### 6. Shape (ShapeScale)

- **Startup ID:** `7d53d31d-1c5d-410d-a179-4e58d618c342`
- **Discovery source:** `yc_directory`
- **Source row:** `3df27e79-e0cb-4292-bbf3-ae3b4eba1699` · `yc_directory` · `https://www.ycombinator.com/companies/shape-shapescale` · retrieved `2026-11-29T02:02:42.414169`
- **Website:** `https://shapescale.com`
- **Industry:** Consumer
- **Founder discovery status:** `VERIFIED` · extraction method `llm` · checked at `2026-11-29T03:54:14.683085`
- **Founders identified:** 2
- **Pages fetched:** 6 OK / 7 failed in pass 1; 6 OK / 7 failed in pass 2
- **Pass 1 runtime:** 20154 ms · **Pass 2 runtime:** 19367 ms

**Fetched URLs and HTTP statuses (pass 1)**

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| OK | 200 | `homepage` | `https://shapescale.com` | https://shapescale.com |
| OK | 200 | `team` | `https://shapescale.com/company.html` | https://shapescale.com/company.html |
| OK | 200 | `homepage` | `https://shapescale.com/tech.html` | https://shapescale.com/tech.html |
| OK | 200 | `team` | `https://shapescale.com/about` | https://shapescale.com/company.html |
| FAILED | 404 | `team` | `https://shapescale.com/team` | HTTP 404 for https://shapescale.com/team |
| FAILED | 404 | `team` | `https://shapescale.com/leadership` | HTTP 404 for https://shapescale.com/leadership |
| FAILED | 404 | `team` | `https://shapescale.com/people` | HTTP 404 for https://shapescale.com/people |
| FAILED | 404 | `team` | `https://shapescale.com/company` | HTTP 404 for https://shapescale.com/company |
| FAILED | 404 | `team` | `https://shapescale.com/about-us` | HTTP 404 for https://shapescale.com/about-us |
| FAILED | 404 | `contact` | `https://shapescale.com/contact` | HTTP 404 for https://shapescale.com/contact |
| FAILED | 404 | `contact` | `https://shapescale.com/contact-us` | HTTP 404 for https://shapescale.com/contact-us |
| OK | 200 | `homepage` | `https://shapescale.com/careers` | https://shapescale.com/careers/ |
| OK | 200 | `registry` | `https://www.ycombinator.com/companies/shape-shapescale` | https://www.ycombinator.com/companies/shape-shapescale |

**Founder / leadership records (final state)**

| Name | Role class | Designation | Identity | Designation | Profile | Email | Contact status | Inserted in run 1? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Alexandre Wayenberg** | Founder | Founder & CEO | `VERIFIED` | `VERIFIED` | `NOT_FOUND` | `unavailable` | `CONTACT_FORM_AVAILABLE` | new |
| **Martin Kessler** | Founder | Founder & COO | `VERIFIED` | `VERIFIED` | `NOT_FOUND` | `unavailable` | `CONTACT_FORM_AVAILABLE` | new |

**Database IDs, timestamps and evidence**

- **Alexandre Wayenberg** · `founders.id = 59255944-45f5-4ea9-a7e7-394843a2c63e`
  - Evidence URL: `https://shapescale.com/company.html`
  - Created: `2026-11-29T03:54:34.815725` · last verified: `2026-11-29T03:54:14.683085` · row updated: `2026-11-29T03:54:34.816523`
  - Extraction method: `llm`
  - Public profile: none (`NOT_FOUND`)
  - Email: status `unavailable` · verified public `none` · general/unverified `none`
  - Evidence excerpt:

    ```text
    alth. With a commitment to design, engineering, and data science, we are dedicated to pushing boundaries and delivering products that inspire and improve lives.
    
    
    
    
    
    
    
     Our Team
    
    
    
    
    
    
    
    
    
    
     Alexandre Wayenberg
    
     Founder &#38; CEO
    
    
    
    
    
     Martin Kessler
    
     Founder &#38; COO
    
    
    
    
    
     Lilla Laczo
    
     Marketing
    
    
    
    
    
     Philippe Rétornaz
    
     Head of software
    
    
    
    
    
     Feliks Yaretskiy
    
     Senior backend engineer
    ```

- **Martin Kessler** · `founders.id = ba702151-b37f-4ef0-8b9f-c18fffc5a2a0`
  - Evidence URL: `https://shapescale.com/company.html`
  - Created: `2026-11-29T03:54:34.827950` · last verified: `2026-11-29T03:54:14.683085` · row updated: `2026-11-29T03:54:34.828341`
  - Extraction method: `llm`
  - Public profile: none (`NOT_FOUND`)
  - Email: status `unavailable` · verified public `none` · general/unverified `none`
  - Evidence excerpt:

    ```text
    nd data science, we are dedicated to pushing boundaries and delivering products that inspire and improve lives.
    
    
    
    
    
    
    
     Our Team
    
    
    
    
    
    
    
    
    
    
     Alexandre Wayenberg
    
     Founder &#38; CEO
    
    
    
    
    
     Martin Kessler
    
     Founder &#38; COO
    
    
    
    
    
     Lilla Laczo
    
     Marketing
    
    
    
    
    
     Philippe Rétornaz
    
     Head of software
    
    
    
    
    
     Feliks Yaretskiy
    
     Senior backend engineer
    
    
    
    
    
     Alexander Lux
    
     Production engineer
    ```

**Run 1 outcome:** created 2 (Alexandre Wayenberg, Martin Kessler), updated 0, removed 0 (—).

---

### 7. Aikido Technologies

- **Startup ID:** `28d1f9be-f1a8-453c-911a-e89f780d5485`
- **Discovery source:** `yc_directory`
- **Source row:** `d7b2b974-fbd2-4235-9430-7a1e97f9a483` · `yc_directory` · `https://www.ycombinator.com/companies/aikido-technologies` · retrieved `2026-11-28T11:44:04.148281`
- **Source row:** `b12ea304-577c-468e-8454-5ad8eea9d201` · `website` · `https://www.aikidotechnologies.com` · retrieved `2026-11-28T11:57:23.520232`
- **Website:** `https://www.aikidotechnologies.com`
- **Industry:** Data Centers
- **Founder discovery status:** `VERIFIED` · extraction method `llm` · checked at `2026-11-29T03:54:54.217410`
- **Founders identified:** 1
- **Pages fetched:** 3 OK / 8 failed in pass 1; 3 OK / 8 failed in pass 2
- **Pass 1 runtime:** 7026 ms · **Pass 2 runtime:** 6167 ms

**Fetched URLs and HTTP statuses (pass 1)**

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| OK | 200 | `homepage` | `https://www.aikidotechnologies.com` | https://www.aikidotechnologies.com |
| OK | 200 | `team` | `https://www.aikidotechnologies.com/about` | https://www.aikidotechnologies.com/about |
| FAILED | 404 | `team` | `https://www.aikidotechnologies.com/team` | HTTP 404 for https://www.aikidotechnologies.com/team |
| FAILED | 404 | `team` | `https://www.aikidotechnologies.com/leadership` | HTTP 404 for https://www.aikidotechnologies.com/leadership |
| FAILED | 404 | `team` | `https://www.aikidotechnologies.com/people` | HTTP 404 for https://www.aikidotechnologies.com/people |
| FAILED | 404 | `team` | `https://www.aikidotechnologies.com/company` | HTTP 404 for https://www.aikidotechnologies.com/company |
| FAILED | 404 | `team` | `https://www.aikidotechnologies.com/about-us` | HTTP 404 for https://www.aikidotechnologies.com/about-us |
| FAILED | 404 | `contact` | `https://www.aikidotechnologies.com/contact` | HTTP 404 for https://www.aikidotechnologies.com/contact |
| FAILED | 404 | `contact` | `https://www.aikidotechnologies.com/contact-us` | HTTP 404 for https://www.aikidotechnologies.com/contact-us |
| FAILED | 404 | `homepage` | `https://www.aikidotechnologies.com/careers` | HTTP 404 for https://www.aikidotechnologies.com/careers |
| OK | 200 | `registry` | `https://www.ycombinator.com/companies/aikido-technologies` | https://www.ycombinator.com/companies/aikido-technologies |

**Founder / leadership records (final state)**

| Name | Role class | Designation | Identity | Designation | Profile | Email | Contact status | Inserted in run 1? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Sam Kanner** | Leadership | Chief Executive Officer | `VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `UNVERIFIED_EMAIL` | pre-existing |

**Database IDs, timestamps and evidence**

- **Sam Kanner** · `founders.id = 617c0aeb-bccc-49ea-935f-0344a1d7516e`
  - Evidence URL: `https://www.aikidotechnologies.com/about`
  - Created: `2026-11-28T13:01:58.571366` · last verified: `2026-11-29T03:54:54.217410` · row updated: `2026-11-29T03:55:01.233926`
  - Extraction method: `llm`
  - Public profile: `https://www.linkedin.com/in/sam-kanner/`
  - Email: status `unavailable` · verified public `none` · general/unverified `info@aikidotechnologies.com`
  - Evidence excerpt:

    ```text
    n our society.
    we come to work every day thrilled to build technologies that enable a clean and abundant future.
    
    we need to deploy a lot. And we&#x27;ll need LOTS of Help To Get There.
    
     Our team
     Sam Kanner
     Chief Executive Officer
     PhD University of California Berkeley. Go Bears. Former Head of R&D at Principle Power. Enjoys debugging OrcaFlex simulations. Likes running, swimming and enjoying the ocean
    ```

**Run 1 outcome:** created 0 (—), updated 1, removed 0 (—).

---

### 8. Airbyte

- **Startup ID:** `d52a0713-9af1-49ed-a7f4-a885953fbea2`
- **Discovery source:** `yc_directory`
- **Source row:** `4e0f4f8f-d4ad-40ba-89df-800325249b6b` · `yc_directory` · `https://www.ycombinator.com/companies/airbyte` · retrieved `2026-11-28T11:44:04.157606`
- **Source row:** `ce16270d-5f7d-40c7-8d79-badb9d62dad7` · `website` · `https://airbyte.com/` · retrieved `2026-11-28T11:57:50.516493`
- **Website:** `https://airbyte.com/`
- **Industry:** Data Integration
- **Founder discovery status:** `VERIFIED` · extraction method `llm` · checked at `2026-11-29T03:55:07.424381`
- **Founders identified:** 2
- **Pages fetched:** 7 OK / 0 failed in pass 1; 7 OK / 0 failed in pass 2
- **Pass 1 runtime:** 10862 ms · **Pass 2 runtime:** 6212 ms

**Fetched URLs and HTTP statuses (pass 1)**

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| OK | 200 | `homepage` | `https://airbyte.com` | https://airbyte.com |
| OK | 200 | `team` | `https://airbyte.com/company/talk-to-sales` | https://airbyte.com/company/talk-to-sales |
| OK | 200 | `team` | `https://airbyte.com/company/about-us` | https://airbyte.com/company/about-us |
| OK | 200 | `team` | `https://airbyte.com/company/press` | https://airbyte.com/company/press |
| OK | 200 | `team` | `https://airbyte.com/company/careers` | https://airbyte.com/company/careers |
| OK | 200 | `team` | `https://airbyte.com/company/privacy-policy` | https://airbyte.com/company/privacy-policy |
| OK | 200 | `registry` | `https://www.ycombinator.com/companies/airbyte` | https://www.ycombinator.com/companies/airbyte |

**Founder / leadership records (final state)**

| Name | Role class | Designation | Identity | Designation | Profile | Email | Contact status | Inserted in run 1? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Michel Tricot** | Founder | CEO and Co-Founder | `PARTIALLY_VERIFIED` | `VERIFIED` | `NOT_FOUND` | `unavailable` | `UNVERIFIED_EMAIL` | new |
| **Jean Lafleur** | Founder | COO and Co-Founder | `VERIFIED` | `VERIFIED` | `NOT_FOUND` | `unavailable` | `UNVERIFIED_EMAIL` | new |

**Database IDs, timestamps and evidence**

- **Michel Tricot** · `founders.id = 2c1938fc-c8e3-4ceb-8da9-2a13566fbb02`
  - Evidence URL: `https://www.ycombinator.com/companies/airbyte`
  - Created: `2026-11-29T03:55:18.265849` · last verified: `2026-11-29T03:55:07.424381` · row updated: `2026-11-29T03:55:18.266530`
  - Extraction method: `llm`
  - Public profile: none (`NOT_FOUND`)
  - Email: status `unavailable` · verified public `none` · general/unverified `security@airbyte.io`
  - Evidence excerpt:

    ```text
    he open-source version, or go hybrid: we manage the control plane, your data never leaves your environment. Trusted by 20% of the Fortune 500 and over 40,000 companies worldwide.
    
     Active Founders
    
     Michel Tricot Founder/CEO
     Co-founder & CEO of Airbyte.
    
    I’ve been working in data since 2007. In 2011 I join LiveRamp where I was Head of Integrations and Director of Engineering. My team built and scaled over 1,
    ```

- **Jean Lafleur** · `founders.id = e37a51c2-5042-4000-b835-2b0d69295ac3`
  - Evidence URL: `https://airbyte.com/company/about-us`
  - Created: `2026-11-29T03:55:18.277070` · last verified: `2026-11-29T03:55:07.424381` · row updated: `2026-11-29T03:55:18.277448`
  - Extraction method: `llm`
  - Public profile: none (`NOT_FOUND`)
  - Email: status `unavailable` · verified public `none` · general/unverified `security@airbyte.io`
  - Evidence excerpt:

    ```text
    lost the same engineering hours to the same solved problems. Data integration was the plumbing that every data team needed
    and nobody wanted to build.
    
    
    
    
     The Pivot
    
     In January 2020, Michel and Jean Lafleur joined Y Combinator&#x27;s W20 batch as a "pre-idea" company: two founders with deep experience in a problem space, looking for the right product. Their first idea targeted marketing teams. Then COVI
    ```

**Run 1 outcome:** created 2 (Jean Lafleur, Michel Tricot), updated 0, removed 0 (—).

---

### 9. AICE

- **Startup ID:** `88eed6e8-6b89-4dd6-905e-299d90329771`
- **Discovery source:** `yc_directory`
- **Source row:** `e534cd70-9fc7-4031-bc14-ace76944df3c` · `yc_directory` · `https://www.ycombinator.com/companies/aice` · retrieved `2026-11-28T11:44:04.164723`
- **Source row:** `ff830cc4-ac6f-4704-b78c-aeb509e3dd14` · `website` · `https://aicepower.com` · retrieved `2026-11-28T11:58:04.195677`
- **Website:** `https://aicepower.com`
- **Industry:** Defense
- **Founder discovery status:** `VERIFIED` · extraction method `llm` · checked at `2026-11-29T03:55:24.513532`
- **Founders identified:** 2
- **Pages fetched:** 5 OK / 7 failed in pass 1; 5 OK / 7 failed in pass 2
- **Pass 1 runtime:** 9844 ms · **Pass 2 runtime:** 10916 ms

**Fetched URLs and HTTP statuses (pass 1)**

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| OK | 200 | `homepage` | `https://aicepower.com` | https://aicepower.com |
| OK | 200 | `team` | `https://aicepower.com/company` | https://aicepower.com/company |
| OK | 200 | `homepage` | `https://aicepower.com/updates` | https://aicepower.com/updates |
| FAILED | 404 | `team` | `https://aicepower.com/about` | HTTP 404 for https://aicepower.com/about |
| FAILED | 404 | `team` | `https://aicepower.com/team` | HTTP 404 for https://aicepower.com/team |
| FAILED | 404 | `team` | `https://aicepower.com/leadership` | HTTP 404 for https://aicepower.com/leadership |
| FAILED | 404 | `team` | `https://aicepower.com/people` | HTTP 404 for https://aicepower.com/people |
| FAILED | 404 | `team` | `https://aicepower.com/about-us` | HTTP 404 for https://aicepower.com/about-us |
| FAILED | 404 | `contact` | `https://aicepower.com/contact` | HTTP 404 for https://aicepower.com/contact |
| FAILED | 404 | `contact` | `https://aicepower.com/contact-us` | HTTP 404 for https://aicepower.com/contact-us |
| OK | 200 | `homepage` | `https://aicepower.com/careers` | https://aicepower.com/careers |
| OK | 200 | `registry` | `https://www.ycombinator.com/companies/aice` | https://www.ycombinator.com/companies/aice |

**Founder / leadership records (final state)**

| Name | Role class | Designation | Identity | Designation | Profile | Email | Contact status | Inserted in run 1? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Grégoire Chomette** | Founder | Co-founder & CEO | `VERIFIED` | `VERIFIED` | `NOT_FOUND` | `unavailable` | `UNVERIFIED_EMAIL` | pre-existing |
| **Rémi Bouteiller** | Founder | Co-founder & CTO | `VERIFIED` | `VERIFIED` | `NOT_FOUND` | `unavailable` | `UNVERIFIED_EMAIL` | pre-existing |

**Database IDs, timestamps and evidence**

- **Grégoire Chomette** · `founders.id = 1a530bb9-3e02-4c5d-9f80-b10eecd1a862`
  - Evidence URL: `https://aicepower.com`
  - Created: `2026-11-28T11:58:20.442904` · last verified: `2026-11-29T03:55:24.513532` · row updated: `2026-11-29T03:55:34.339720`
  - Extraction method: `llm`
  - Public profile: none (`NOT_FOUND`)
  - Email: status `unavailable` · verified public `none` · general/unverified `contact@aicepower.com`
  - Evidence excerpt:

    ```text
    and hardware engineering.
    
    
     04 The company
     Technical founders. One system.
     AICE combines defense simulation, embedded systems, autonomy, and hardware industrialization in one founding team.
    
    
     Grégoire Chomette and Rémi Bouteiller · AICE co-founders Co-founder & CEO
     Grégoire Chomette
     MIT aerospace engineer. Built military drone simulation systems and worked with NASA&#x27;s Planetary Defense group.
     Co-fo
    ```

- **Rémi Bouteiller** · `founders.id = 40dfccd8-c156-4c94-88fe-3fbc8733a0df`
  - Evidence URL: `https://aicepower.com`
  - Created: `2026-11-28T11:58:20.446173` · last verified: `2026-11-29T03:55:24.513532` · row updated: `2026-11-29T03:55:34.348557`
  - Extraction method: `llm`
  - Public profile: none (`NOT_FOUND`)
  - Email: status `unavailable` · verified public `none` · general/unverified `contact@aicepower.com`
  - Evidence excerpt:

    ```text
    ing.
    
    
     04 The company
     Technical founders. One system.
     AICE combines defense simulation, embedded systems, autonomy, and hardware industrialization in one founding team.
    
    
     Grégoire Chomette and Rémi Bouteiller · AICE co-founders Co-founder & CEO
     Grégoire Chomette
     MIT aerospace engineer. Built military drone simulation systems and worked with NASA&#x27;s Planetary Defense group.
     Co-founder & CTO
     Rémi Bo
    ```

**Run 1 outcome:** created 0 (—), updated 2, removed 0 (—).

---

### 10. Outschool

- **Startup ID:** `80ed0af0-f225-4bdb-84b4-9b15b615c1fa`
- **Discovery source:** `yc_directory`
- **Source row:** `d08895c0-09e3-4a7d-8acf-cfb011134902` · `yc_directory` · `https://www.ycombinator.com/companies/outschool` · retrieved `2026-11-29T02:02:42.307441`
- **Website:** `http://outschool.com`
- **Industry:** Education
- **Founder discovery status:** `VERIFIED` · extraction method `llm` · checked at `2026-11-29T03:55:45.290097`
- **Founders identified:** 1
- **Pages fetched:** 12 OK / 0 failed in pass 1; 12 OK / 0 failed in pass 2
- **Pass 1 runtime:** 11940 ms · **Pass 2 runtime:** 12742 ms

**Fetched URLs and HTTP statuses (pass 1)**

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| OK | 200 | `homepage` | `http://outschool.com` | https://outschool.com/ |
| OK | 200 | `team` | `http://outschool.com/about` | https://outschool.com/about |
| OK | 200 | `team` | `http://outschool.com/team` | https://outschool.com/team |
| OK | 200 | `team` | `http://outschool.com/leadership` | https://outschool.com/teachership |
| OK | 200 | `team` | `http://outschool.com/people` | https://outschool.com/people |
| OK | 200 | `team` | `http://outschool.com/company` | https://outschool.com/company |
| OK | 200 | `team` | `http://outschool.com/about-us` | https://outschool.com/about-us |
| OK | 200 | `contact` | `http://outschool.com/contact` | https://outschool.com/contact |
| OK | 200 | `contact` | `http://outschool.com/contact-us` | https://outschool.com/contact-us |
| OK | 200 | `homepage` | `http://outschool.com/careers` | https://outschool.com/careers |
| OK | 200 | `registry` | `https://www.ycombinator.com/companies/outschool` | https://www.ycombinator.com/companies/outschool |

**Founder / leadership records (final state)**

| Name | Role class | Designation | Identity | Designation | Profile | Email | Contact status | Inserted in run 1? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Brian Co** | Leadership | CEO | `VERIFIED` | `PARTIALLY_VERIFIED` | `NOT_FOUND` | `unavailable` | `CONTACT_NOT_FOUND` | new |

**Database IDs, timestamps and evidence**

- **Brian Co** · `founders.id = e05882d5-ef40-4847-a32c-5e95c98a6ad5`
  - Evidence URL: `https://outschool.com/careers`
  - Created: `2026-11-29T03:55:57.221537` · last verified: `2026-11-29T03:55:45.290097` · row updated: `2026-11-29T03:55:57.221957`
  - Extraction method: `llm`
  - Public profile: none (`NOT_FOUND`)
  - Email: status `unavailable` · verified public `none` · general/unverified `none`
  - Evidence excerpt:

    ```text
    e (U.S.)
    
     Apply
    
    
     Senior Software Engineer, Fullstack
     South Korea
    
     Apply
    
    
     Public Funding Operations Manager
     Remote (U.S. & Canada)
    
     Apply
    
    
     FROM OUR LEADERSHIP TEAM
     Outschool Welcomes Brian Co as CEO
     Read More
    
    
     Our Investors
     Outschool is proud to have great partners and backers including:
    
    
    
     About
     Company DEIB Statement Careers Blog Press Insider Program Events
     Learn
     Browse Cla
    ```

**Run 1 outcome:** created 1 (Brian Co), updated 0, removed 0 (—).

---

### 11. Airthium

- **Startup ID:** `6225992a-808b-449d-a78a-99b7e15d2ee6`
- **Discovery source:** `yc_directory`
- **Source row:** `d7cc6c85-14cf-4dee-8873-e969d05042af` · `yc_directory` · `https://www.ycombinator.com/companies/airthium` · retrieved `2026-11-28T11:44:04.177429`
- **Source row:** `4c94a39d-c374-4943-a997-17008c833f2c` · `website` · `https://airthium.com/` · retrieved `2026-11-28T13:09:13.915313`
- **Website:** `http://www.airthium.com`
- **Industry:** Energy
- **Founder discovery status:** `VERIFIED` · extraction method `llm` · checked at `2026-11-29T03:56:09.988557`
- **Founders identified:** 2
- **Pages fetched:** 5 OK / 9 failed in pass 1; 5 OK / 9 failed in pass 2
- **Pass 1 runtime:** 8639 ms · **Pass 2 runtime:** 8382 ms

**Fetched URLs and HTTP statuses (pass 1)**

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| OK | 200 | `homepage` | `http://www.airthium.com` | https://airthium.com/ |
| OK | 200 | `team` | `https://airthium.com/#team` | https://airthium.com/#team |
| OK | 200 | `contact` | `https://airthium.com/#contact` | https://airthium.com/#contact |
| FAILED | 404 | `team` | `http://www.airthium.com/about` | HTTP 404 for http://www.airthium.com/about |
| FAILED | 404 | `team` | `http://www.airthium.com/team` | HTTP 404 for http://www.airthium.com/team |
| FAILED | 404 | `team` | `http://www.airthium.com/leadership` | HTTP 404 for http://www.airthium.com/leadership |
| FAILED | 404 | `team` | `http://www.airthium.com/people` | HTTP 404 for http://www.airthium.com/people |
| FAILED | 404 | `team` | `http://www.airthium.com/company` | HTTP 404 for http://www.airthium.com/company |
| FAILED | 404 | `team` | `http://www.airthium.com/about-us` | HTTP 404 for http://www.airthium.com/about-us |
| FAILED | 404 | `contact` | `http://www.airthium.com/contact` | HTTP 404 for http://www.airthium.com/contact |
| FAILED | 404 | `contact` | `http://www.airthium.com/contact-us` | HTTP 404 for http://www.airthium.com/contact-us |
| FAILED | 404 | `homepage` | `http://www.airthium.com/careers` | HTTP 404 for http://www.airthium.com/careers |
| OK | 200 | `registry` | `https://www.ycombinator.com/companies/airthium` | https://www.ycombinator.com/companies/airthium |

**Founder / leadership records (final state)**

| Name | Role class | Designation | Identity | Designation | Profile | Email | Contact status | Inserted in run 1? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Andreï KLOCHKO** | Founder | CEO / CSO, Co-founder | `VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `UNVERIFIED_EMAIL` | pre-existing |
| **Franck LAHAYE** | Founder | COO, Co-founder | `VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `UNVERIFIED_EMAIL` | pre-existing |

**Database IDs, timestamps and evidence**

- **Andreï KLOCHKO** · `founders.id = a912e47b-b067-4e51-aa75-5131bb9bf213`
  - Evidence URL: `https://airthium.com/#team`
  - Created: `2026-11-28T13:10:18.705590` · last verified: `2026-11-29T03:56:09.988557` · row updated: `2026-11-29T03:56:18.609225`
  - Extraction method: `llm`
  - Public profile: `https://www.linkedin.com/in/andreiklochko/`
  - Email: status `unavailable` · verified public `none` · general/unverified `contact@airthium.com`
  - Evidence excerpt:

    ```text
    neers and PhDs, combining thermodynamics, mechanical engineering, and industrial experience with an in-house prototyping platform.
     2
     Co-founders
    
     + 13
     Engineers & PhDs
    
     6
     Advisors
    
     Leadership
     Andreï KLOCHKO
     CEO / CSO, Co-founder
     Ph.D. plasma physics, Ecole Polytechnique
    
     Franck LAHAYE
     COO, Co-founder
     Ex-Sales Director EMEA, Intelsat. Entrepreneur
    
     Advisory Board
     Laurent Carlier
     CEO, LCI Group
    ```

- **Franck LAHAYE** · `founders.id = 57c28d3d-3076-4f0c-8961-4ad3641a3a29`
  - Evidence URL: `https://airthium.com/#team`
  - Created: `2026-11-28T13:10:18.712234` · last verified: `2026-11-29T03:56:09.988557` · row updated: `2026-11-29T03:56:18.615330`
  - Extraction method: `llm`
  - Public profile: `https://www.linkedin.com/in/francklahaye/`
  - Email: status `unavailable` · verified public `none` · general/unverified `contact@airthium.com`
  - Evidence excerpt:

    ```text
    erience with an in-house prototyping platform.
     2
     Co-founders
    
     + 13
     Engineers & PhDs
    
     6
     Advisors
    
     Leadership
     Andreï KLOCHKO
     CEO / CSO, Co-founder
     Ph.D. plasma physics, Ecole Polytechnique
    
     Franck LAHAYE
     COO, Co-founder
     Ex-Sales Director EMEA, Intelsat. Entrepreneur
    
     Advisory Board
     Laurent Carlier
     CEO, LCI Group
     Boiler Manufacturer
    
     Jonathan Howes
     Former CTO, Isentropic Ltd.
     Engine design
    ```

**Run 1 outcome:** created 0 (—), updated 2, removed 1 (Thermal Energy Storage Expert).

---

### 12. FutureAdvisor

- **Startup ID:** `cdd6fdbe-e204-460d-a6c5-8309c446f84d`
- **Discovery source:** `yc_directory`
- **Source row:** `784af4cc-d7e3-495f-9754-20968765b27d` · `yc_directory` · `https://www.ycombinator.com/companies/futureadvisor` · retrieved `2026-11-29T02:02:42.266801`
- **Website:** `http://futureadvisor.com`
- **Industry:** Fintech
- **Founder discovery status:** `PARTIALLY_VERIFIED` · extraction method `llm` · checked at `2026-11-29T03:56:27.025379`
- **Founders identified:** 1
- **Pages fetched:** 1 OK / 11 failed in pass 1; 1 OK / 11 failed in pass 2
- **Pass 1 runtime:** 4264 ms · **Pass 2 runtime:** 4239 ms

**Fetched URLs and HTTP statuses (pass 1)**

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| FAILED | — | `homepage` | `http://futureadvisor.com` | [Errno 11001] getaddrinfo failed |
| FAILED | — | `team` | `http://futureadvisor.com/about` | [Errno 11001] getaddrinfo failed |
| FAILED | — | `team` | `http://futureadvisor.com/team` | [Errno 11001] getaddrinfo failed |
| FAILED | — | `team` | `http://futureadvisor.com/leadership` | [Errno 11001] getaddrinfo failed |
| FAILED | — | `team` | `http://futureadvisor.com/people` | [Errno 11001] getaddrinfo failed |
| FAILED | — | `team` | `http://futureadvisor.com/company` | [Errno 11001] getaddrinfo failed |
| FAILED | — | `team` | `http://futureadvisor.com/about-us` | [Errno 11001] getaddrinfo failed |
| FAILED | — | `contact` | `http://futureadvisor.com/contact` | [Errno 11001] getaddrinfo failed |
| FAILED | — | `contact` | `http://futureadvisor.com/contact-us` | [Errno 11001] getaddrinfo failed |
| FAILED | — | `homepage` | `http://futureadvisor.com/careers` | [Errno 11001] getaddrinfo failed |
| OK | 200 | `registry` | `https://www.ycombinator.com/companies/futureadvisor` | https://www.ycombinator.com/companies/futureadvisor |

**Founder / leadership records (final state)**

| Name | Role class | Designation | Identity | Designation | Profile | Email | Contact status | Inserted in run 1? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Bo Lu** | Founder | Founder/CEO | `PARTIALLY_VERIFIED` | `VERIFIED` | `NOT_FOUND` | `unavailable` | `CONTACT_NOT_FOUND` | new |

**Database IDs, timestamps and evidence**

- **Bo Lu** · `founders.id = 14bfc27f-ec29-4771-8c15-f8ff5f2d69e2`
  - Evidence URL: `https://www.ycombinator.com/companies/futureadvisor`
  - Created: `2026-11-29T03:56:31.280369` · last verified: `2026-11-29T03:56:27.025379` · row updated: `2026-11-29T03:56:31.280991`
  - Extraction method: `llm`
  - Public profile: none (`NOT_FOUND`)
  - Email: status `unavailable` · verified public `none` · general/unverified `none`
  - Evidence excerpt:

    ```text
    ontent containing violations of securities regulations; lewdness, personal attacks or obscenity; comments irrelevant to the topic at hand; or unsolicited advertisements and spam.
    
     Active Founders
    
     Bo Lu Founder/CEO
     Current at Clipboard Health (W17) as Co-CEO.
    Was CEO of FutureAdvisor, acquired by BlackRock (NYSE:BLK) post Series B.
    Microsoft alum as a PM.
    University of Illinois Urbana Champaign C
    ```

**Run 1 outcome:** created 1 (Bo Lu), updated 0, removed 0 (—).

---

### 13. TetraScience

- **Startup ID:** `7fc5936f-ffc6-4c10-92a4-e40a814e7dd8`
- **Discovery source:** `yc_directory`
- **Source row:** `978cf3a3-7cb2-477b-82a5-cafd19644df3` · `yc_directory` · `https://www.ycombinator.com/companies/tetrascience` · retrieved `2026-11-29T02:02:42.391292`
- **Website:** `https://www.tetrascience.com`
- **Industry:** Healthcare
- **Founder discovery status:** `VERIFIED` · extraction method `llm` · checked at `2026-11-29T03:56:35.540280`
- **Founders identified:** 1
- **Pages fetched:** 8 OK / 6 failed in pass 1; 8 OK / 6 failed in pass 2
- **Pass 1 runtime:** 8811 ms · **Pass 2 runtime:** 7677 ms

**Fetched URLs and HTTP statuses (pass 1)**

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| OK | 200 | `homepage` | `https://www.tetrascience.com` | https://www.tetrascience.com |
| OK | 200 | `team` | `https://www.tetrascience.com/company/news` | https://www.tetrascience.com/company/news |
| OK | 200 | `team` | `https://www.tetrascience.com/company/events` | https://www.tetrascience.com/company/events |
| OK | 200 | `contact` | `https://www.tetrascience.com/contact-us` | https://www.tetrascience.com/contact-us |
| OK | 200 | `team` | `https://www.tetrascience.com/company/about` | https://www.tetrascience.com/company/about |
| OK | 200 | `team` | `https://www.tetrascience.com/about` | https://www.tetrascience.com/company/about |
| FAILED | 404 | `team` | `https://www.tetrascience.com/team` | HTTP 404 for https://www.tetrascience.com/team |
| FAILED | 404 | `team` | `https://www.tetrascience.com/leadership` | HTTP 404 for https://www.tetrascience.com/leadership |
| FAILED | 404 | `team` | `https://www.tetrascience.com/people` | HTTP 404 for https://www.tetrascience.com/people |
| FAILED | 404 | `team` | `https://www.tetrascience.com/company` | HTTP 404 for https://www.tetrascience.com/company |
| FAILED | 404 | `team` | `https://www.tetrascience.com/about-us` | HTTP 404 for https://www.tetrascience.com/about-us |
| FAILED | 404 | `contact` | `https://www.tetrascience.com/contact` | HTTP 404 for https://www.tetrascience.com/contact |
| OK | 200 | `homepage` | `https://www.tetrascience.com/careers` | https://apply.workable.com/tetrascience/ |
| OK | 200 | `registry` | `https://www.ycombinator.com/companies/tetrascience` | https://www.ycombinator.com/companies/tetrascience |

**Founder / leadership records (final state)**

| Name | Role class | Designation | Identity | Designation | Profile | Email | Contact status | Inserted in run 1? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Patrick Grady** | Founder | Founder, Chairman, and CEO | `VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `CONTACT_FORM_AVAILABLE` | new |

**Database IDs, timestamps and evidence**

- **Patrick Grady** · `founders.id = 218286c7-a425-4d4e-943b-5767c48317e0`
  - Evidence URL: `https://www.tetrascience.com/company/about`
  - Created: `2026-11-29T03:56:44.346693` · last verified: `2026-11-29T03:56:35.540280` · row updated: `2026-11-29T03:56:44.347137`
  - Extraction method: `llm`
  - Public profile: `https://www.linkedin.com/in/patrickwgrady/`
  - Email: status `unavailable` · verified public `none` · general/unverified `none`
  - Evidence excerpt:

    ```text
    nce in everything we do, sweating the details that enable significant achievements. We combine intellectual horsepower with curiosity and humility to keep learning and evolving.
    
    
     Leadership
    
    
    
    
     Patrick Grady
     Founder, Chairman, and CEO
    
    
     Siping “Spin” Wang
     Founder and Field CTO
    
    
     James Orsillo
     Chief Financial Officer
    
    
     Ellen DiPasquale
     Chief Human Resources Officer
    
    
     Matt Studney
     Chief Custom
    ```

**Run 1 outcome:** created 1 (Patrick Grady), updated 0, removed 0 (—).

---

### 14. Oklo

- **Startup ID:** `9dfa80d3-00bb-431b-aa80-85c6fb29ab4d`
- **Discovery source:** `yc_directory`
- **Source row:** `c828eadd-1a37-4c59-ac8e-d0abdfc1c6c5` · `yc_directory` · `https://www.ycombinator.com/companies/oklo` · retrieved `2026-11-29T02:02:42.152655`
- **Website:** `http://oklo.com`
- **Industry:** Industrials
- **Founder discovery status:** `VERIFIED` · extraction method `llm` · checked at `2026-11-29T03:56:52.040369`
- **Founders identified:** 2
- **Pages fetched:** 11 OK / 5 failed in pass 1; 11 OK / 5 failed in pass 2
- **Pass 1 runtime:** 17486 ms · **Pass 2 runtime:** 17308 ms

**Fetched URLs and HTTP statuses (pass 1)**

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| OK | 200 | `homepage` | `http://oklo.com` | https://oklo.com/ |
| OK | 200 | `team` | `https://oklo.com/about` | https://oklo.com/about |
| OK | 200 | `team` | `https://oklo.com/about/company-overview` | https://oklo.com/about/company-overview |
| OK | 200 | `team` | `https://oklo.com/about/leadership` | https://oklo.com/about/leadership |
| OK | 200 | `team` | `https://oklo.com/about/careers` | https://oklo.com/about/careers |
| OK | 200 | `team` | `http://oklo.com/about` | https://oklo.com/about |
| FAILED | 404 | `team` | `http://oklo.com/team` | HTTP 404 for http://oklo.com/team |
| OK | 200 | `team` | `http://oklo.com/leadership` | https://oklo.com/about/leadership |
| FAILED | 404 | `team` | `http://oklo.com/people` | HTTP 404 for http://oklo.com/people |
| FAILED | 404 | `team` | `http://oklo.com/company` | HTTP 404 for http://oklo.com/company |
| FAILED | 404 | `team` | `http://oklo.com/about-us` | HTTP 404 for http://oklo.com/about-us |
| OK | 200 | `contact` | `http://oklo.com/contact` | https://oklo.com/about |
| FAILED | 404 | `contact` | `http://oklo.com/contact-us` | HTTP 404 for http://oklo.com/contact-us |
| OK | 200 | `homepage` | `http://oklo.com/careers` | https://oklo.com/about/careers |
| OK | 200 | `registry` | `https://www.ycombinator.com/companies/oklo` | https://www.ycombinator.com/companies/oklo |

**Founder / leadership records (final state)**

| Name | Role class | Designation | Identity | Designation | Profile | Email | Contact status | Inserted in run 1? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Jacob DeWitte** | Founder | Co-founder and CEO | `VERIFIED` | `VERIFIED` | `NOT_FOUND` | `unavailable` | `CONTACT_NOT_FOUND` | new |
| **Caroline DeWitte** | Founder | Co-founder and COO | `VERIFIED` | `VERIFIED` | `NOT_FOUND` | `unavailable` | `CONTACT_NOT_FOUND` | new |

**Database IDs, timestamps and evidence**

- **Jacob DeWitte** · `founders.id = 694331a0-1738-495a-bc32-9ffe5b471c49`
  - Evidence URL: `https://oklo.com/about/leadership`
  - Created: `2026-11-29T03:57:09.496440` · last verified: `2026-11-29T03:56:52.040369` · row updated: `2026-11-29T03:57:09.496873`
  - Extraction method: `llm`
  - Public profile: none (`NOT_FOUND`)
  - Email: status `unavailable` · verified public `none` · general/unverified `none`
  - Evidence excerpt:

    ```text
    r delivery model focused on delivering clean power, securing fuel, and producing critical materials for healthcare, industrial, space, defense, and research applications.
    
    
     Executive management
    
     Jacob DeWitte
     Co-founder and CEO
    
    
     Caroline DeWitte
     Co-founder and COO
    
    
     R. Craig Bealmear
     Chief Financial Officer
    
    
     Alexandra Renner
     Chief Product Officer
    
    
     Bill Goodwin
     Chief Strategy Officer
    
    
     Jo
    ```

- **Caroline DeWitte** · `founders.id = 7231e7ba-c51b-4b5d-b4a9-4111f9199347`
  - Evidence URL: `https://oklo.com/about/leadership`
  - Created: `2026-11-29T03:57:09.516333` · last verified: `2026-11-29T03:56:52.040369` · row updated: `2026-11-29T03:57:09.516774`
  - Extraction method: `llm`
  - Public profile: none (`NOT_FOUND`)
  - Email: status `unavailable` · verified public `none` · general/unverified `none`
  - Evidence excerpt:

    ```text
    clean power, securing fuel, and producing critical materials for healthcare, industrial, space, defense, and research applications.
    
    
     Executive management
    
     Jacob DeWitte
     Co-founder and CEO
    
    
     Caroline DeWitte
     Co-founder and COO
    
    
     R. Craig Bealmear
     Chief Financial Officer
    
    
     Alexandra Renner
     Chief Product Officer
    
    
     Bill Goodwin
     Chief Strategy Officer
    
    
     John Hanson
     Chief of Staff
    
    
     Vivek Naray
    ```

**Run 1 outcome:** created 2 (Caroline DeWitte, Jacob DeWitte), updated 0, removed 0 (—).

---

### 15. AI Insurance

- **Startup ID:** `0e5b4abe-5966-44aa-a164-0240ebb91ce1`
- **Discovery source:** `yc_directory`
- **Source row:** `3f68e394-9dc1-4fce-a81c-37656e8139bc` · `yc_directory` · `https://www.ycombinator.com/companies/ai-insurance` · retrieved `2026-11-28T11:44:04.158999`
- **Source row:** `e926004c-98c2-4060-af88-0fa1bc8e6198` · `website` · `https://aiinsurance.io/` · retrieved `2026-11-28T15:12:21.769980`
- **Website:** `https://www.aiinsurance.io`
- **Industry:** Insurtech; insurance management software
- **Founder discovery status:** `NOT_FOUND` · extraction method `llm` · checked at `2026-11-29T03:57:26.848877`
- **Founders identified:** 0
- **Pages fetched:** 7 OK / 0 failed in pass 1; 7 OK / 0 failed in pass 2
- **Pass 1 runtime:** 7216 ms · **Pass 2 runtime:** 8679 ms

**Fetched URLs and HTTP statuses (pass 1)**

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| OK | 200 | `homepage` | `https://www.aiinsurance.io` | https://aiinsurance.io/ |
| OK | 200 | `team` | `https://aiinsurance.io/about-us` | https://aiinsurance.io/about-us |
| OK | 200 | `homepage` | `https://aiinsurance.io/features/submission-parsing` | https://aiinsurance.io/features/submission-parsing |
| OK | 200 | `homepage` | `https://aiinsurance.io/features/bordereaux-parsing` | https://aiinsurance.io/features/bordereaux-parsing |
| OK | 200 | `homepage` | `https://aiinsurance.io/features/claims-management-software` | https://aiinsurance.io/features/claims-management-software |
| OK | 200 | `homepage` | `https://aiinsurance.io/use-cases/mga-insurance-software` | https://aiinsurance.io/use-cases/mga-insurance-software |
| OK | 200 | `registry` | `https://www.ycombinator.com/companies/ai-insurance` | https://www.ycombinator.com/companies/ai-insurance |

**No founder rows.** The pipeline returned `NOT_FOUND`; no placeholder person was created and no name was guessed.

**Run 1 outcome:** created 0 (—), updated 0, removed 1 (Julie Bordo).

---

### 16. alvinunreal

- **Startup ID:** `2cce90e8-042d-404b-a8f6-f4a605f6ecc6`
- **Discovery source:** `github`
- **Source row:** `82432fdd-8a06-4699-855f-ce5d948b4f92` · `github` · `https://github.com/alvinunreal/awesome-submitlist` · retrieved `2026-11-28T13:00:01.732747`
- **Website:** `https://submitlist.io/catalog`
- **Industry:** artificial intelligence
- **Founder discovery status:** `NOT_FOUND` · extraction method `llm` · checked at `2026-11-29T03:57:42.761656`
- **Founders identified:** 0
- **Pages fetched:** 2 OK / 9 failed in pass 1; 2 OK / 9 failed in pass 2
- **Pass 1 runtime:** 4926 ms · **Pass 2 runtime:** 4738 ms

**Fetched URLs and HTTP statuses (pass 1)**

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| OK | 200 | `homepage` | `https://submitlist.io/catalog` | https://submitlist.io/catalog |
| OK | 200 | `contact` | `https://submitlist.io/contact` | https://submitlist.io/contact |
| FAILED | 404 | `team` | `https://submitlist.io/catalog/about` | HTTP 404 for https://submitlist.io/catalog/about |
| FAILED | 404 | `team` | `https://submitlist.io/catalog/team` | HTTP 404 for https://submitlist.io/catalog/team |
| FAILED | 404 | `team` | `https://submitlist.io/catalog/leadership` | HTTP 404 for https://submitlist.io/catalog/leadership |
| FAILED | 404 | `team` | `https://submitlist.io/catalog/people` | HTTP 404 for https://submitlist.io/catalog/people |
| FAILED | 404 | `team` | `https://submitlist.io/catalog/company` | HTTP 404 for https://submitlist.io/catalog/company |
| FAILED | 404 | `team` | `https://submitlist.io/catalog/about-us` | HTTP 404 for https://submitlist.io/catalog/about-us |
| FAILED | 404 | `contact` | `https://submitlist.io/catalog/contact` | HTTP 404 for https://submitlist.io/catalog/contact |
| FAILED | 404 | `contact` | `https://submitlist.io/catalog/contact-us` | HTTP 404 for https://submitlist.io/catalog/contact-us |
| FAILED | 404 | `homepage` | `https://submitlist.io/catalog/careers` | HTTP 404 for https://submitlist.io/catalog/careers |

**No founder rows.** The pipeline returned `NOT_FOUND`; no placeholder person was created and no name was guessed.

**Run 1 outcome:** created 0 (—), updated 0, removed 0 (—).

---

### 17. AIDevGTM

- **Startup ID:** `0bdc78b8-0120-4736-921b-fc0b8de01bb2`
- **Discovery source:** `github`
- **Source row:** `94b73cf1-73ca-44db-a89a-459e79b8ec44` · `github` · `https://github.com/AIDevGTM/gtm-cofounder` · retrieved `2026-11-28T11:43:59.414328`
- **Source row:** `3324fa87-a904-4cdb-8dd5-fb873aaefe0a` · `website` · `https://gtmcofounder.com` · retrieved `2026-11-28T11:57:18.252311`
- **Website:** `https://gtmcofounder.com`
- **Industry:** Developer Tools and AI
- **Founder discovery status:** `NOT_FOUND` · extraction method `llm` · checked at `2026-11-29T03:57:52.441510`
- **Founders identified:** 0
- **Pages fetched:** 5 OK / 7 failed in pass 1; 5 OK / 7 failed in pass 2
- **Pass 1 runtime:** 12056 ms · **Pass 2 runtime:** 9041 ms

**Fetched URLs and HTTP statuses (pass 1)**

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| OK | 200 | `homepage` | `https://gtmcofounder.com` | https://gtmcofounder.com |
| OK | 200 | `team` | `https://gtmcofounder.com/` | https://gtmcofounder.com/ |
| OK | 200 | `team` | `https://gtmcofounder.com/profile` | https://gtmcofounder.com/profile |
| OK | 200 | `team` | `https://gtmcofounder.com/about` | https://gtmcofounder.com/about |
| FAILED | 404 | `team` | `https://gtmcofounder.com/team` | HTTP 404 for https://gtmcofounder.com/team |
| FAILED | 404 | `team` | `https://gtmcofounder.com/leadership` | HTTP 404 for https://gtmcofounder.com/leadership |
| FAILED | 404 | `team` | `https://gtmcofounder.com/people` | HTTP 404 for https://gtmcofounder.com/people |
| FAILED | 404 | `team` | `https://gtmcofounder.com/company` | HTTP 404 for https://gtmcofounder.com/company |
| FAILED | 404 | `team` | `https://gtmcofounder.com/about-us` | HTTP 404 for https://gtmcofounder.com/about-us |
| OK | 200 | `team` | `https://gtmcofounder.com/contact` | https://gtmcofounder.com/contact |
| FAILED | 404 | `team` | `https://gtmcofounder.com/contact-us` | HTTP 404 for https://gtmcofounder.com/contact-us |
| FAILED | 404 | `team` | `https://gtmcofounder.com/careers` | HTTP 404 for https://gtmcofounder.com/careers |

**No founder rows.** The pipeline returned `NOT_FOUND`; no placeholder person was created and no name was guessed.

**Run 1 outcome:** created 0 (—), updated 0, removed 0 (—).

---

### 18. the-penguins-club

- **Startup ID:** `ef311d3f-04c2-491f-b65a-3af1899f7046`
- **Discovery source:** `github`
- **Source row:** `51cf5bc4-31eb-430a-8cdc-e4461bea10db` · `github` · `https://github.com/the-penguins-club/bd-startups` · retrieved `2026-11-28T11:43:59.395983`
- **Source row:** `0a8322af-a81e-41bf-9898-e76106017563` · `website` · `https://the-penguins-club.github.io/bd-startups/` · retrieved `2026-11-28T11:50:06.289994`
- **Website:** `https://the-penguins-club.github.io/bd-startups/`
- **Industry:** Media
- **Founder discovery status:** `NOT_FOUND` · extraction method `llm` · checked at `2026-11-29T03:58:13.565412`
- **Founders identified:** 0
- **Pages fetched:** 2 OK / 9 failed in pass 1; 2 OK / 9 failed in pass 2
- **Pass 1 runtime:** 4182 ms · **Pass 2 runtime:** 4004 ms

**Fetched URLs and HTTP statuses (pass 1)**

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| OK | 200 | `homepage` | `https://the-penguins-club.github.io/bd-startups` | https://the-penguins-club.github.io/bd-startups/ |
| FAILED | 404 | `team` | `https://the-penguins-club.github.io/bd-startups/about` | HTTP 404 for https://the-penguins-club.github.io/bd-startups/about |
| FAILED | 404 | `team` | `https://the-penguins-club.github.io/bd-startups/team` | HTTP 404 for https://the-penguins-club.github.io/bd-startups/team |
| FAILED | 404 | `team` | `https://the-penguins-club.github.io/bd-startups/leadership` | HTTP 404 for https://the-penguins-club.github.io/bd-startups/leadership |
| FAILED | 404 | `team` | `https://the-penguins-club.github.io/bd-startups/people` | HTTP 404 for https://the-penguins-club.github.io/bd-startups/people |
| FAILED | 404 | `team` | `https://the-penguins-club.github.io/bd-startups/company` | HTTP 404 for https://the-penguins-club.github.io/bd-startups/company |
| FAILED | 404 | `team` | `https://the-penguins-club.github.io/bd-startups/about-us` | HTTP 404 for https://the-penguins-club.github.io/bd-startups/about-us |
| FAILED | 404 | `contact` | `https://the-penguins-club.github.io/bd-startups/contact` | HTTP 404 for https://the-penguins-club.github.io/bd-startups/contact |
| FAILED | 404 | `contact` | `https://the-penguins-club.github.io/bd-startups/contact-us` | HTTP 404 for https://the-penguins-club.github.io/bd-startups/contact-us |
| FAILED | 404 | `homepage` | `https://the-penguins-club.github.io/bd-startups/careers` | HTTP 404 for https://the-penguins-club.github.io/bd-startups/careers |

**No founder rows.** The pipeline returned `NOT_FOUND`; no placeholder person was created and no name was guessed.

**Run 1 outcome:** created 0 (—), updated 0, removed 0 (—).

---

### 19. slay

- **Startup ID:** `63cc468c-7613-4f8b-a71b-050500c54fcf`
- **Discovery source:** `product_hunt`
- **Source row:** `7fb7262f-941c-46e3-8815-c88337f05fd3` · `product_hunt` · `https://www.producthunt.com/products/slay-3` · retrieved `2026-11-28T12:59:59.303676`
- **Website:** none stored
- **Industry:** artificial intelligence
- **Founder discovery status:** `NOT_FOUND` · extraction method `—` · checked at `2026-11-29T03:58:21.773558`
- **Founders identified:** 0
- **Pages fetched:** 0 OK / 0 failed in pass 1; 0 OK / 0 failed in pass 2
- **Pass 1 runtime:** 2 ms · **Pass 2 runtime:** 1 ms

**Fetched URLs and HTTP statuses (pass 1)**

_No page was fetched: the company has no stored website and no non-listing source URL._

**No founder rows.** The pipeline returned `NOT_FOUND`; no placeholder person was created and no name was guessed.

**Run 1 outcome:** created 0 (—), updated 0, removed 0 (—).

---

### 20. Machine Learning Reply

- **Startup ID:** `64ad73d0-f49f-4b82-bb32-6b1a5e90fca2`
- **Discovery source:** `arbeitnow`
- **Source row:** `17865c6c-7202-4849-b7c2-7c840d52852e` · `arbeitnow` · `https://www.arbeitnow.com/jobs/companies/machine-learning-reply/devops-ml-engineer-munich-426412` · retrieved `2026-11-28T11:44:01.187754`
- **Website:** none stored
- **Industry:** artificial intelligence
- **Founder discovery status:** `NOT_FOUND` · extraction method `—` · checked at `2026-11-29T03:58:21.790314`
- **Founders identified:** 0
- **Pages fetched:** 0 OK / 0 failed in pass 1; 0 OK / 0 failed in pass 2
- **Pass 1 runtime:** 1 ms · **Pass 2 runtime:** 1 ms

**Fetched URLs and HTTP statuses (pass 1)**

_No page was fetched: the company has no stored website and no non-listing source URL._

**No founder rows.** The pipeline returned `NOT_FOUND`; no placeholder person was created and no name was guessed.

**Run 1 outcome:** created 0 (—), updated 0, removed 0 (—).

---

## 4. Aggregate metrics (Phase 4)

| # | Metric | Value |
| ---: | --- | ---: |
| 1 | Total startups tested | 20 |
| 2 | Startups whose website was successfully researched (≥1 successful fetch) | 18 |
| 3 | Startups with at least one identified founder | 13 |
| 4 | Total founders identified (final state) | 21 |
| 5 | Founders with evidence-backed designations | 21 |
| 6 | Founders with a public profile link | 5 |
| 7 | Founders with a publicly verified email | 0 |
| 8 | Startups where no founder could be identified | 7 |
| 9 | Failed page fetches (pass 1 / pass 2) | 119 / 119 |
| 10 | Duplicate founder records prevented in pass 2 | True |
| 11 | Provider chat calls / structured LLM / fallbacks | 36 / 36 / 0 |
| 12 | Rows with a founder designation vs leadership-only | 19 / 2 |

### Required percentages

| Metric | Formula | Result |
| --- | --- | ---: |
| Founder identification rate | 13 / 20 × 100 | **65.0%** |
| Evidence coverage | 21 / 21 × 100 | **100.0%** |
| Profile coverage | 5 / 21 × 100 | **23.8%** |
| Email coverage | 0 / 21 × 100 | **0.0%** |

Website-researchable subset (18 startups with a stored website):

- Founder identification rate among website-researchable startups: **72.2%** (13/18).
- Successful page fetches: **95** in pass 1, **95** in pass 2.

### New inserts vs pre-existing records

| Measure | Count |
| --- | ---: |
| Founder rows present before pass 1 (pre-existing) | 15 |
| Founder rows inserted by pass 1 | 9 |
| Founder rows removed by pass 1 (no longer evidenced) | 3 |
| Founder rows in final state | 21 |

Pre-existing rows are never counted as newly discovered; the per-startup tables mark each row `new` or `pre-existing`.

---

## 5. Repeatability test (Phase 5)

| Check | Result |
| --- | --- |
| Founder rows created in pass 2 | **0** |
| Founder rows removed in pass 2 | **0** |
| Startups whose founder ID set was unchanged | **20/20** |
| Founder rows whose `last_verified_at` advanced in pass 2 | **21/21** |
| Founder rows whose evidence URL matches a page fetched in pass 2 | **21/21** |
| Founder rows whose public email changed between passes | **0** |

| Startup | Pass 1 founders | Pass 2 created | Pass 2 updated | ID set stable |
| --- | ---: | ---: | ---: | --- |
| Airhart Aeronautics | 1 | 0 | 1 | yes |
| Airweave | 0 | 0 | 0 | yes |
| Munito AI | 1 | 0 | 1 | yes |
| AirPair | 3 | 0 | 3 | yes |
| Callbook AI | 2 | 0 | 2 | yes |
| Shape (ShapeScale) | 2 | 0 | 2 | yes |
| Aikido Technologies | 1 | 0 | 1 | yes |
| Airbyte | 2 | 0 | 2 | yes |
| AICE | 2 | 0 | 2 | yes |
| Outschool | 1 | 0 | 1 | yes |
| Airthium | 2 | 0 | 2 | yes |
| FutureAdvisor | 1 | 0 | 1 | yes |
| TetraScience | 1 | 0 | 1 | yes |
| Oklo | 2 | 0 | 2 | yes |
| AI Insurance | 0 | 0 | 0 | yes |
| alvinunreal | 0 | 0 | 0 | yes |
| AIDevGTM | 0 | 0 | 0 | yes |
| the-penguins-club | 0 | 0 | 0 | yes |
| slay | 0 | 0 | 0 | yes |
| Machine Learning Reply | 0 | 0 | 0 | yes |

Pass 2 re-ran the identical service on the identical 20 startups. Zero new founder rows were created, every ID set stayed stable, and `last_verified_at` advanced for the rows that were re-evidenced — existing founders are updated, not duplicated.

## 6. Persistence verification

After both passes the harness closed its session and re-read every founder row by primary key: **21/21** rows found, missing `[]`.

A second, independent check ran in a **brand-new Python process** (`python -m scripts.founder_persistence_check`, checked at `2026-11-29T04:08:56.509953+00:00`), building a new engine and session: **21/21** founder rows re-read, missing `[]`, mismatched `[]`, orphaned `[]` → **PERSISTED**.

| Startup | Founder | `founders.id` | Re-read identity | Re-read contact |
| --- | --- | --- | --- | --- |
| FutureAdvisor | Bo Lu | `14bfc27f-ec29-4771-8c15-f8ff5f2d69e2` | `PARTIALLY_VERIFIED` | `CONTACT_NOT_FOUND` |
| Callbook AI | Daniel Martinez | `18e001ae-c8a3-42de-b407-76e8a9c3a0a1` | `PARTIALLY_VERIFIED` | `CONTACT_NOT_FOUND` |
| AICE | Grégoire Chomette | `1a530bb9-3e02-4c5d-9f80-b10eecd1a862` | `VERIFIED` | `UNVERIFIED_EMAIL` |
| TetraScience | Patrick Grady | `218286c7-a425-4d4e-943b-5767c48317e0` | `VERIFIED` | `CONTACT_FORM_AVAILABLE` |
| AirPair | Igor Lebovic | `265bff25-d9fa-4926-87e0-09fc69d9015c` | `PARTIALLY_VERIFIED` | `CONTACT_NOT_FOUND` |
| Airbyte | Michel Tricot | `2c1938fc-c8e3-4ceb-8da9-2a13566fbb02` | `PARTIALLY_VERIFIED` | `UNVERIFIED_EMAIL` |
| Airhart Aeronautics | Nikita Ermoshkin | `326bab75-876f-45fd-aa7f-3f5eee11ba55` | `VERIFIED` | `CONTACT_FORM_AVAILABLE` |
| Callbook AI | Diego Avellaneda | `38ccb6d4-5dbf-4072-a4e8-1759a11559ba` | `PARTIALLY_VERIFIED` | `CONTACT_NOT_FOUND` |
| AICE | Rémi Bouteiller | `40dfccd8-c156-4c94-88fe-3fbc8733a0df` | `VERIFIED` | `UNVERIFIED_EMAIL` |
| Munito AI | Alexey Eryshev | `4b70cfcd-2812-46e1-930a-1edd5c151268` | `PARTIALLY_VERIFIED` | `UNVERIFIED_EMAIL` |
| Airthium | Franck LAHAYE | `57c28d3d-3076-4f0c-8961-4ad3641a3a29` | `VERIFIED` | `UNVERIFIED_EMAIL` |
| Shape (ShapeScale) | Alexandre Wayenberg | `59255944-45f5-4ea9-a7e7-394843a2c63e` | `VERIFIED` | `CONTACT_FORM_AVAILABLE` |
| Aikido Technologies | Sam Kanner | `617c0aeb-bccc-49ea-935f-0344a1d7516e` | `VERIFIED` | `UNVERIFIED_EMAIL` |
| Oklo | Jacob DeWitte | `694331a0-1738-495a-bc32-9ffe5b471c49` | `VERIFIED` | `CONTACT_NOT_FOUND` |
| Oklo | Caroline DeWitte | `7231e7ba-c51b-4b5d-b4a9-4111f9199347` | `VERIFIED` | `CONTACT_NOT_FOUND` |
| Airthium | Andreï KLOCHKO | `a912e47b-b067-4e51-aa75-5131bb9bf213` | `VERIFIED` | `UNVERIFIED_EMAIL` |
| Shape (ShapeScale) | Martin Kessler | `ba702151-b37f-4ef0-8b9f-c18fffc5a2a0` | `VERIFIED` | `CONTACT_FORM_AVAILABLE` |
| AirPair | Jonathon Kresner | `d37d7b9b-c13c-476b-9a09-68588f7923b8` | `PARTIALLY_VERIFIED` | `CONTACT_NOT_FOUND` |
| Outschool | Brian Co | `e05882d5-ef40-4847-a32c-5e95c98a6ad5` | `VERIFIED` | `CONTACT_NOT_FOUND` |
| Airbyte | Jean Lafleur | `e37a51c2-5042-4000-b835-2b0d69295ac3` | `VERIFIED` | `UNVERIFIED_EMAIL` |
| AirPair | Maksim Ioffe | `fb07c365-c814-41b6-93df-a0f65476b6be` | `PARTIALLY_VERIFIED` | `CONTACT_NOT_FOUND` |

## 7. Errors and limitations

**Pipeline errors:** none — all 40 pass executions completed without an exception.

**Unreachable / failed sources (honest reporting):**

- **Airhart Aeronautics:** `https://www.airhartaero.com/team` → 404 (HTTP 404 for https://www.airhartaero.com/team); `https://www.airhartaero.com/leadership` → 404 (HTTP 404 for https://www.airhartaero.com/leadership); `https://www.airhartaero.com/people` → 404 (HTTP 404 for https://www.airhartaero.com/people); `https://www.airhartaero.com/company` → 404 (HTTP 404 for https://www.airhartaero.com/company); `https://www.airhartaero.com/about-us` → 404 (HTTP 404 for https://www.airhartaero.com/about-us); `https://www.airhartaero.com/contact-us` → 404 (HTTP 404 for https://www.airhartaero.com/contact-us)
- **Airweave:** `https://airweave.ai/about` → 404 (HTTP 404 for https://airweave.ai/about); `https://airweave.ai/team` → 404 (HTTP 404 for https://airweave.ai/team); `https://airweave.ai/leadership` → 404 (HTTP 404 for https://airweave.ai/leadership); `https://airweave.ai/people` → 404 (HTTP 404 for https://airweave.ai/people); `https://airweave.ai/company` → 404 (HTTP 404 for https://airweave.ai/company); `https://airweave.ai/about-us` → 404 (HTTP 404 for https://airweave.ai/about-us) (+1 more)
- **Munito AI:** `https://munito.ai/about` → 404 (HTTP 404 for https://munito.ai/about); `https://munito.ai/team` → 404 (HTTP 404 for https://munito.ai/team); `https://munito.ai/leadership` → 404 (HTTP 404 for https://munito.ai/leadership); `https://munito.ai/people` → 404 (HTTP 404 for https://munito.ai/people); `https://munito.ai/company` → 404 (HTTP 404 for https://munito.ai/company); `https://munito.ai/about-us` → 404 (HTTP 404 for https://munito.ai/about-us) (+2 more)
- **AirPair:** `http://airpair.com` → 503 (HTTP 503 for http://airpair.com); `http://airpair.com/about` → 503 (HTTP 503 for http://airpair.com/about); `http://airpair.com/team` → 503 (HTTP 503 for http://airpair.com/team); `http://airpair.com/leadership` → 503 (HTTP 503 for http://airpair.com/leadership); `http://airpair.com/people` → 503 (HTTP 503 for http://airpair.com/people); `http://airpair.com/company` → 503 (HTTP 503 for http://airpair.com/company) (+4 more)
- **Callbook AI:** `https://callbook.ai/about` → 404 (HTTP 404 for https://callbook.ai/about); `https://callbook.ai/team` → 404 (HTTP 404 for https://callbook.ai/team); `https://callbook.ai/leadership` → 404 (HTTP 404 for https://callbook.ai/leadership); `https://callbook.ai/people` → 404 (HTTP 404 for https://callbook.ai/people); `https://callbook.ai/company` → 404 (HTTP 404 for https://callbook.ai/company); `https://callbook.ai/about-us` → 404 (HTTP 404 for https://callbook.ai/about-us) (+3 more)
- **Shape (ShapeScale):** `https://shapescale.com/team` → 404 (HTTP 404 for https://shapescale.com/team); `https://shapescale.com/leadership` → 404 (HTTP 404 for https://shapescale.com/leadership); `https://shapescale.com/people` → 404 (HTTP 404 for https://shapescale.com/people); `https://shapescale.com/company` → 404 (HTTP 404 for https://shapescale.com/company); `https://shapescale.com/about-us` → 404 (HTTP 404 for https://shapescale.com/about-us); `https://shapescale.com/contact` → 404 (HTTP 404 for https://shapescale.com/contact) (+1 more)
- **Aikido Technologies:** `https://www.aikidotechnologies.com/team` → 404 (HTTP 404 for https://www.aikidotechnologies.com/team); `https://www.aikidotechnologies.com/leadership` → 404 (HTTP 404 for https://www.aikidotechnologies.com/leadership); `https://www.aikidotechnologies.com/people` → 404 (HTTP 404 for https://www.aikidotechnologies.com/people); `https://www.aikidotechnologies.com/company` → 404 (HTTP 404 for https://www.aikidotechnologies.com/company); `https://www.aikidotechnologies.com/about-us` → 404 (HTTP 404 for https://www.aikidotechnologies.com/about-us); `https://www.aikidotechnologies.com/contact` → 404 (HTTP 404 for https://www.aikidotechnologies.com/contact) (+2 more)
- **AICE:** `https://aicepower.com/about` → 404 (HTTP 404 for https://aicepower.com/about); `https://aicepower.com/team` → 404 (HTTP 404 for https://aicepower.com/team); `https://aicepower.com/leadership` → 404 (HTTP 404 for https://aicepower.com/leadership); `https://aicepower.com/people` → 404 (HTTP 404 for https://aicepower.com/people); `https://aicepower.com/about-us` → 404 (HTTP 404 for https://aicepower.com/about-us); `https://aicepower.com/contact` → 404 (HTTP 404 for https://aicepower.com/contact) (+1 more)
- **Airthium:** `http://www.airthium.com/about` → 404 (HTTP 404 for http://www.airthium.com/about); `http://www.airthium.com/team` → 404 (HTTP 404 for http://www.airthium.com/team); `http://www.airthium.com/leadership` → 404 (HTTP 404 for http://www.airthium.com/leadership); `http://www.airthium.com/people` → 404 (HTTP 404 for http://www.airthium.com/people); `http://www.airthium.com/company` → 404 (HTTP 404 for http://www.airthium.com/company); `http://www.airthium.com/about-us` → 404 (HTTP 404 for http://www.airthium.com/about-us) (+3 more)
- **FutureAdvisor:** `http://futureadvisor.com` → no status ([Errno 11001] getaddrinfo failed); `http://futureadvisor.com/about` → no status ([Errno 11001] getaddrinfo failed); `http://futureadvisor.com/team` → no status ([Errno 11001] getaddrinfo failed); `http://futureadvisor.com/leadership` → no status ([Errno 11001] getaddrinfo failed); `http://futureadvisor.com/people` → no status ([Errno 11001] getaddrinfo failed); `http://futureadvisor.com/company` → no status ([Errno 11001] getaddrinfo failed) (+4 more)
- **TetraScience:** `https://www.tetrascience.com/team` → 404 (HTTP 404 for https://www.tetrascience.com/team); `https://www.tetrascience.com/leadership` → 404 (HTTP 404 for https://www.tetrascience.com/leadership); `https://www.tetrascience.com/people` → 404 (HTTP 404 for https://www.tetrascience.com/people); `https://www.tetrascience.com/company` → 404 (HTTP 404 for https://www.tetrascience.com/company); `https://www.tetrascience.com/about-us` → 404 (HTTP 404 for https://www.tetrascience.com/about-us); `https://www.tetrascience.com/contact` → 404 (HTTP 404 for https://www.tetrascience.com/contact)
- **Oklo:** `http://oklo.com/team` → 404 (HTTP 404 for http://oklo.com/team); `http://oklo.com/people` → 404 (HTTP 404 for http://oklo.com/people); `http://oklo.com/company` → 404 (HTTP 404 for http://oklo.com/company); `http://oklo.com/about-us` → 404 (HTTP 404 for http://oklo.com/about-us); `http://oklo.com/contact-us` → 404 (HTTP 404 for http://oklo.com/contact-us)
- **alvinunreal:** `https://submitlist.io/catalog/about` → 404 (HTTP 404 for https://submitlist.io/catalog/about); `https://submitlist.io/catalog/team` → 404 (HTTP 404 for https://submitlist.io/catalog/team); `https://submitlist.io/catalog/leadership` → 404 (HTTP 404 for https://submitlist.io/catalog/leadership); `https://submitlist.io/catalog/people` → 404 (HTTP 404 for https://submitlist.io/catalog/people); `https://submitlist.io/catalog/company` → 404 (HTTP 404 for https://submitlist.io/catalog/company); `https://submitlist.io/catalog/about-us` → 404 (HTTP 404 for https://submitlist.io/catalog/about-us) (+3 more)
- **AIDevGTM:** `https://gtmcofounder.com/team` → 404 (HTTP 404 for https://gtmcofounder.com/team); `https://gtmcofounder.com/leadership` → 404 (HTTP 404 for https://gtmcofounder.com/leadership); `https://gtmcofounder.com/people` → 404 (HTTP 404 for https://gtmcofounder.com/people); `https://gtmcofounder.com/company` → 404 (HTTP 404 for https://gtmcofounder.com/company); `https://gtmcofounder.com/about-us` → 404 (HTTP 404 for https://gtmcofounder.com/about-us); `https://gtmcofounder.com/contact-us` → 404 (HTTP 404 for https://gtmcofounder.com/contact-us) (+1 more)
- **the-penguins-club:** `https://the-penguins-club.github.io/bd-startups/about` → 404 (HTTP 404 for https://the-penguins-club.github.io/bd-startups…); `https://the-penguins-club.github.io/bd-startups/team` → 404 (HTTP 404 for https://the-penguins-club.github.io/bd-startups…); `https://the-penguins-club.github.io/bd-startups/leadership` → 404 (HTTP 404 for https://the-penguins-club.github.io/bd-startups…); `https://the-penguins-club.github.io/bd-startups/people` → 404 (HTTP 404 for https://the-penguins-club.github.io/bd-startups…); `https://the-penguins-club.github.io/bd-startups/company` → 404 (HTTP 404 for https://the-penguins-club.github.io/bd-startups…); `https://the-penguins-club.github.io/bd-startups/about-us` → 404 (HTTP 404 for https://the-penguins-club.github.io/bd-startups…) (+3 more)

**Structural limitations observed in the live data:**

- `product_hunt` and `arbeitnow` rows store no company website, so no page can be fetched for them; the pipeline correctly returns `NOT_FOUND` instead of inventing a founder.
- `github` rows are often individual project pages rather than companies; founder discovery on them usually finds no leadership page, which is reported as `NOT_FOUND`.
- No public founder email was found in this sample. No address was guessed; `public_email` stays empty and `contact_status` falls back to `PROFILE_ONLY`, `CONTACT_FORM_AVAILABLE`, `UNVERIFIED_EMAIL` or `CONTACT_NOT_FOUND`.
- LinkedIn profile pages themselves are not fetched (automated access is blocked); profile URLs are the `href`s present on the company's own page next to that person.
- The pipeline stores page text exactly as fetched. Some pages HTML-encode punctuation (`Founder &#38; CEO`, `O&#x27;Donnell`); an encoded apostrophe can prevent a verbatim name match, so such a person is skipped rather than guessed.
- The pipeline stores founder **and** leadership contacts (the design allowed roles up to rank 7). Each row is labelled `Founder` or `Leadership` so a CEO announced on a careers page is not presented as a co-founder. Co-founder rows: 19 of 21.
- **Recall gaps observed in this run** (honest, not hidden):
  - Aikido Technologies' About page names more leaders than this pass returned; an earlier attempt extracted Bingbin Yu and James Reeves, but the reported passes returned only Sam Kanner.
  - TetraScience's About excerpt names Siping Wang, James Orsillo, Ellen DiPasquale and Matt Studney; only Patrick Grady was returned.
  - Airhart Aeronautics' previously stored Brendan Quinn was pruned because the live YC page no longer names him (verified by direct text search in this run).
  These are model-recall limits, not evidence that the missing people are not founders.

### Pipeline defects found and fixed during this validation

1. **Product title stored as a person.** `AIDevGTM`'s page title `GTM Co-Founder: …` produced a row named `GTM` through the old `" Co"` line-wrap heuristic. Fixed: a stripped name with fewer than two tokens is discarded, and names beginning with an article (`The GTM`, …) are rejected.
2. **Advisor role phrase stored as a founder.** `Airthium`'s advisory board line `Thermal Energy Storage Expert, startup founder` produced a row with that phrase as the name. Fixed: names containing role nouns (expert, engineer, officer, …) are rejected, and the nearest heading above a name is inspected — names under `Advisory Board` / `Investors` / `Backed by` sections are not stored as founders.
3. **Customer testimonial stored as a founder.** `Airbyte`'s press page byline `CTO at Agridigital` and `AI Insurance`'s quote byline `CEO of PCH Mutual RRG` were not recognised as naming other companies, so customers became founders. Fixed: bylines are parsed for `at <Company>`, `of <Company>` and `, <Company>` (comma only when the segment holds no role word); an unrequested model-supplied `byline_company` can no longer override the parsed byline; and a stored testimonial row is pruned on re-verification.
4. **Role mailbox treated as a personal email.** `founders@munito.ai` on the YC page was graded `public_listed` for a named founder. Fixed: role mailboxes (`founders@`, `press@`, `office@`, …) are generic; they are stored as `unverified_email` at company level, never as a person's verified address.
5. **Founder flapping between passes.** Model recall varied between passes: Aikido's co-founders were pruned in pass 1 and re-inserted in pass 2 (visible as `created_at` moving). Fixed: a pipeline-owned row is now removed only when its name is genuinely absent from the fetched pages (or sits in a backer section); a mere extraction miss keeps the row.
6. **Uncheckpointed first attempt.** An earlier attempt executed all 40 passes but crashed in the reporting step before writing its evidence file. The harness now checkpoints after every startup. That attempt's 15 inserted rows were removed, and four rows it pruned before the reported run (Airhart's Nate Thuli, Airthium's Laurent Carlier, AI Insurance's Michael Richards and Robert Bates) are disclosed here and were not restored: the reported passes did not re-evidence them, which is a recall limit, not a finding that they are not founders.

## 8. Reproduction and verification commands

```text
cd backend
python -m scripts.founder_validation_20 --select-only   # deterministic selection
python -m scripts.founder_validation_20                # live two-pass execution
python -m scripts.founder_persistence_check            # fresh-process DB re-read
python -m scripts.generate_founder_validation_20_report
python -m pytest -q
python -m alembic check
```

Machine-readable evidence: `D:\ai-career-agent\backend\evidence\founder_validation_20.json` and the fresh-process check in `backend/evidence/founder_persistence_check.json`.

## 9. Data integrity statement

- No seed data, fixtures, factories, mocked HTTP responses or hardcoded founder mappings were used.
- The harness selected startup names only; every founder attribute came from fetched pages.
- A person is stored only when their name appears verbatim on a fetched page and the extracted role is a founder/leadership role; role adjacency is graded separately (`designation_verification_status`). Role phrases, leading articles, product titles and advisory/investor sections are rejected.
- `NOT_FOUND` is recorded when no public founder is identifiable; no placeholder is created.

## 10. Appendix — execution log

```text
run_id=75cfff22-f09c-4277-92f7-b2e4904d745a
started_at=2026-11-29T03:52:17.450188+00:00
provider=bynara model=gpt-6-luna embeddings=local-hash (set BYNARA_EMBEDDING_MODEL for remote embeddings) db=sqlite
selected 20 startups
  yc_directory: quota=15 pool=88 -> Airhart Aeronautics, Airweave, Munito AI, AirPair, Callbook AI, Shape (ShapeScale), Aikido Technologies, Airbyte, AICE, Outschool, Airthium, FutureAdvisor, TetraScience, Oklo, AI Insurance
  github: quota=3 pool=15 -> alvinunreal, AIDevGTM, the-penguins-club
  product_hunt: quota=1 pool=33 -> slay
  arbeitnow: quota=1 pool=43 -> Machine Learning Reply
[01] Airhart Aeronautics (132b0384-e9ae-4513-9f3c-f7ec5f1003cc) source=yc_directory website=https://www.airhartaero.com/
    pass 1: status=VERIFIED founders=1 created=0 updated=1 pages=5 fetches=14 llm_calls=1 fallbacks=0 10783 ms
    pass 2: status=VERIFIED founders=1 created=0 updated=1 pages=5 fetches=14 llm_calls=1 fallbacks=0 10714 ms
[02] Airweave (b85cdc97-8a48-4a63-8a18-7471c6fe1502) source=yc_directory website=https://airweave.ai
    pass 1: status=NOT_FOUND founders=0 created=0 updated=0 pages=5 fetches=12 llm_calls=1 fallbacks=0 8367 ms
    pass 2: status=NOT_FOUND founders=0 created=0 updated=0 pages=5 fetches=12 llm_calls=1 fallbacks=0 6117 ms
[03] Munito AI (ae3e5259-414f-47a1-bef7-406c157f3a07) source=yc_directory website=https://munito.ai
    pass 1: status=PARTIALLY_VERIFIED founders=1 created=0 updated=1 pages=3 fetches=11 llm_calls=1 fallbacks=0 11865 ms
    pass 2: status=PARTIALLY_VERIFIED founders=1 created=0 updated=1 pages=3 fetches=11 llm_calls=1 fallbacks=0 12503 ms
[04] AirPair (18fd1988-c120-49f3-a14a-0700d1e309a9) source=yc_directory website=http://airpair.com
    pass 1: status=PARTIALLY_VERIFIED founders=3 created=0 updated=3 pages=1 fetches=12 llm_calls=1 fallbacks=0 14051 ms
    pass 2: status=PARTIALLY_VERIFIED founders=3 created=0 updated=3 pages=1 fetches=12 llm_calls=1 fallbacks=0 10552 ms
[05] Callbook AI (9e9f0f97-1a03-42bc-a9f4-d05716b782f5) source=yc_directory website=https://callbook.ai
    pass 1: status=PARTIALLY_VERIFIED founders=2 created=0 updated=2 pages=3 fetches=13 llm_calls=1 fallbacks=0 17544 ms
    pass 2: status=PARTIALLY_VERIFIED founders=2 created=0 updated=2 pages=3 fetches=13 llm_calls=1 fallbacks=0 14495 ms
[06] Shape (ShapeScale) (7d53d31d-1c5d-410d-a179-4e58d618c342) source=yc_directory website=https://shapescale.com
    pass 1: status=VERIFIED founders=2 created=2 updated=0 pages=5 fetches=13 llm_calls=1 fallbacks=0 20154 ms
    pass 2: status=VERIFIED founders=2 created=0 updated=2 pages=5 fetches=13 llm_calls=1 fallbacks=0 19367 ms
[07] Aikido Technologies (28d1f9be-f1a8-453c-911a-e89f780d5485) source=yc_directory website=https://www.aikidotechnologies.com
    pass 1: status=VERIFIED founders=1 created=0 updated=1 pages=3 fetches=11 llm_calls=1 fallbacks=0 7026 ms
    pass 2: status=VERIFIED founders=1 created=0 updated=1 pages=3 fetches=11 llm_calls=1 fallbacks=0 6167 ms
[08] Airbyte (d52a0713-9af1-49ed-a7f4-a885953fbea2) source=yc_directory website=https://airbyte.com/
    pass 1: status=VERIFIED founders=2 created=2 updated=0 pages=7 fetches=7 llm_calls=1 fallbacks=0 10862 ms
    pass 2: status=VERIFIED founders=2 created=0 updated=2 pages=7 fetches=7 llm_calls=1 fallbacks=0 6212 ms
[09] AICE (88eed6e8-6b89-4dd6-905e-299d90329771) source=yc_directory website=https://aicepower.com
    pass 1: status=VERIFIED founders=2 created=0 updated=2 pages=5 fetches=12 llm_calls=1 fallbacks=0 9844 ms
    pass 2: status=VERIFIED founders=2 created=0 updated=2 pages=5 fetches=12 llm_calls=1 fallbacks=0 10916 ms
[10] Outschool (80ed0af0-f225-4bdb-84b4-9b15b615c1fa) source=yc_directory website=http://outschool.com
    pass 1: status=VERIFIED founders=1 created=1 updated=0 pages=2 fetches=12 llm_calls=1 fallbacks=0 11940 ms
    pass 2: status=VERIFIED founders=1 created=0 updated=1 pages=2 fetches=12 llm_calls=1 fallbacks=0 12742 ms
[11] Airthium (6225992a-808b-449d-a78a-99b7e15d2ee6) source=yc_directory website=http://www.airthium.com
    pass 1: status=VERIFIED founders=2 created=0 updated=2 pages=4 fetches=14 llm_calls=1 fallbacks=0 8639 ms
    pass 2: status=VERIFIED founders=2 created=0 updated=2 pages=4 fetches=14 llm_calls=1 fallbacks=0 8382 ms
[12] FutureAdvisor (cdd6fdbe-e204-460d-a6c5-8309c446f84d) source=yc_directory website=http://futureadvisor.com
    pass 1: status=PARTIALLY_VERIFIED founders=1 created=1 updated=0 pages=1 fetches=12 llm_calls=1 fallbacks=0 4264 ms
    pass 2: status=PARTIALLY_VERIFIED founders=1 created=0 updated=1 pages=1 fetches=12 llm_calls=1 fallbacks=0 4239 ms
[13] TetraScience (7fc5936f-ffc6-4c10-92a4-e40a814e7dd8) source=yc_directory website=https://www.tetrascience.com
    pass 1: status=VERIFIED founders=1 created=1 updated=0 pages=6 fetches=14 llm_calls=1 fallbacks=0 8811 ms
    pass 2: status=VERIFIED founders=1 created=0 updated=1 pages=6 fetches=14 llm_calls=1 fallbacks=0 7677 ms
[14] Oklo (9dfa80d3-00bb-431b-aa80-85c6fb29ab4d) source=yc_directory website=http://oklo.com
    pass 1: status=VERIFIED founders=2 created=2 updated=0 pages=6 fetches=16 llm_calls=1 fallbacks=0 17486 ms
    pass 2: status=VERIFIED founders=2 created=0 updated=2 pages=6 fetches=16 llm_calls=1 fallbacks=0 17308 ms
[15] AI Insurance (0e5b4abe-5966-44aa-a164-0240ebb91ce1) source=yc_directory website=https://www.aiinsurance.io
    pass 1: status=NOT_FOUND founders=0 created=0 updated=0 pages=7 fetches=7 llm_calls=1 fallbacks=0 7216 ms
    pass 2: status=NOT_FOUND founders=0 created=0 updated=0 pages=7 fetches=7 llm_calls=1 fallbacks=0 8679 ms
[16] alvinunreal (2cce90e8-042d-404b-a8f6-f4a605f6ecc6) source=github website=https://submitlist.io/catalog
    pass 1: status=NOT_FOUND founders=0 created=0 updated=0 pages=2 fetches=11 llm_calls=1 fallbacks=0 4926 ms
    pass 2: status=NOT_FOUND founders=0 created=0 updated=0 pages=2 fetches=11 llm_calls=1 fallbacks=0 4738 ms
[17] AIDevGTM (0bdc78b8-0120-4736-921b-fc0b8de01bb2) source=github website=https://gtmcofounder.com
    pass 1: status=NOT_FOUND founders=0 created=0 updated=0 pages=5 fetches=12 llm_calls=1 fallbacks=0 12056 ms
    pass 2: status=NOT_FOUND founders=0 created=0 updated=0 pages=5 fetches=12 llm_calls=1 fallbacks=0 9041 ms
[18] the-penguins-club (ef311d3f-04c2-491f-b65a-3af1899f7046) source=github website=https://the-penguins-club.github.io/bd-startups/
    pass 1: status=NOT_FOUND founders=0 created=0 updated=0 pages=1 fetches=11 llm_calls=1 fallbacks=0 4182 ms
    pass 2: status=NOT_FOUND founders=0 created=0 updated=0 pages=1 fetches=11 llm_calls=1 fallbacks=0 4004 ms
[19] slay (63cc468c-7613-4f8b-a71b-050500c54fcf) source=product_hunt website=(none)
    pass 1: status=NOT_FOUND founders=0 created=None updated=None pages=0 fetches=0 llm_calls=0 fallbacks=0 2 ms
    pass 2: status=NOT_FOUND founders=0 created=None updated=None pages=0 fetches=0 llm_calls=0 fallbacks=0 1 ms
[20] Machine Learning Reply (64ad73d0-f49f-4b82-bb32-6b1a5e90fca2) source=arbeitnow website=(none)
    pass 1: status=NOT_FOUND founders=0 created=None updated=None pages=0 fetches=0 llm_calls=0 fallbacks=0 1 ms
    pass 2: status=NOT_FOUND founders=0 created=None updated=None pages=0 fetches=0 llm_calls=0 fallbacks=0 1 ms
persistence check: 21/21 founder rows re-read by ID in a new session
```
