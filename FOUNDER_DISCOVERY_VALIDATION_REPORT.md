# FOUNDER DISCOVERY — 20-STARTUP LIVE VALIDATION REPORT

_Run ID `8a758868-a81f-424a-a614-529215cfe38e` · started `2026-11-29T14:38:47.409743+00:00` · finished `2026-11-29T14:50:45.926829+00:00` · duration 718.5 s_

Every startup, founder, URL, HTTP status, excerpt, database ID and timestamp below was produced by executing the production founder-discovery service against live HTTP sources. No founder names, designations, emails or profile URLs were supplied to the pipeline.

## 0. Execution facts

| Item | Value |
| --- | --- |
| Execution run ID | `8a758868-a81f-424a-a614-529215cfe38e` |
| Start / finish (UTC) | `2026-11-29T14:38:47.409743+00:00` → `2026-11-29T14:50:45.926829+00:00` |
| Wall-clock duration | 718.5 s |
| Provider | `bynara` · model `gpt-6-luna` |
| Embeddings | `local-hash (set BYNARA_EMBEDDING_MODEL for remote embeddings)` |
| Database | `postgresql+psycopg` |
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
| `prompt_tokens` | 116998 |
| `completion_tokens` | 13536 |

Founder extraction issued **36 successful structured LLM calls** and **0 heuristic fallbacks** across both passes. `chat_attempts` counts every HTTP request to the provider, including the one retry some OpenAI-compatible gateways need when they reject `response_format`.

### Discovery runs that populated these rows (provenance)

| Run ID | Type | Status | Started (UTC) | Duration | Companies created / updated | Founder stats |
| --- | --- | --- | --- | ---: | --- | --- |
| `21c22f10-1492-4ffc-89bf-4907aba07cc0` | `manual` | `completed` | `2026-11-29 05:09:09.039128+05:30` | 105 s | 3 / 0 | 0 |
| `bc8598e0-49dc-415f-ab10-2d42ec6a8e57` | `manual` | `completed` | `2026-11-29 05:03:43.136551+05:30` | 79 s | 31 / 51 | 2 |
| `5bf244c6-5fac-4496-a53a-cc974b573083` | `manual` | `completed` | `2026-11-29 04:50:10.591613+05:30` | 67 s | 2 / 0 | 0 |
| `c0d04fdd-0454-48b0-b101-d793dda2ed28` | `manual` | `completed` | `2026-11-29 04:48:36.602066+05:30` | 40 s | 0 / 0 | 2 |
| `60f83227-60a9-4d5c-ac9a-e2a12e26d01a` | `manual` | `completed` | `2026-11-29 04:28:19.813044+05:30` | 288 s | 0 / 1 | 3 |
| `47a71b97-4f27-4b88-99cb-684e7efd59a4` | `manual` | `completed` | `2026-11-29 04:24:39.007656+05:30` | 49 s | 1 / 0 | 0 |
| `19e8c95a-42a3-440f-a51a-165ae0c20bc6` | `manual` | `completed` | `2026-11-29 02:05:25.937936+05:30` | 80 s | 0 / 50 | 5 |
| `6399b3d3-6adc-440d-9b6c-83bd9a863fdb` | `manual` | `completed` | `2026-11-29 02:02:39.959265+05:30` | 104 s | 50 / 0 | 7 |

The founder-validation execution above is a dedicated harness run (`8a758868-a81f-424a-a614-529215cfe38e`), not a `DiscoveryRun`. Each selected startup's provenance is the `startup_sources` row shown in its section (source type, URL, retrieval timestamp).

## 1. Startup selection (Phase 1)

Selection was fixed **before** any founder-discovery call and is outcome-independent:

- Rule: active + real company website (for yc_directory/github), exclude Ailit and the previous seven cases, fixed source quotas, industry-bucketed round-robin ordered by MD5(company UUID).
- Excluded: `Ailit` (already validated) and the seven startups from the earlier 7-case run (`AiPrise`, `Quivly AI`, `AirMyne`, `Airmada`, `Airfordable`, `Adalat AI`, `AIPMAndy`). That earlier report remains in git history at commit `fc24b1b`; this report supersedes it.
- Quotas reflect the live database supply: only `yc_directory` and `github` rows store a real company website. `product_hunt` and `arbeitnow` rows store no website, so one row from each is included to exercise and report the honest `NOT_FOUND` path for those sources.

| Source | Quota | Eligible pool | Selected |
| --- | ---: | ---: | --- |
| `yc_directory` | 15 | 88 | Airhart Aeronautics, Airweave, Munito AI, AirPair, Callbook AI, Shape (ShapeScale), Aikido Technologies, Airbyte, AICE, Outschool, Airthium, FutureAdvisor, TetraScience, Oklo, AI Insurance |
| `github` | 3 | 16 | cofoundy, AIDevGTM, the-penguins-club |
| `product_hunt` | 1 | 33 | slay |
| `arbeitnow` | 1 | 69 | Machine Learning Reply |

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
| 16 | **cofoundy** | `dd020d46-7f93-431e-aaf3-6b946ae7538f` | `github` | artificial intelligence | https://cofoundy.dev |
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
- **Source row:** `7753e684-744a-49eb-8f17-49b80cab617b` · `yc_directory` · `https://www.ycombinator.com/companies/airhart-aeronautics` · retrieved `2026-11-28T11:44:04.173316+05:30`
- **Source row:** `96eb6c1a-448a-4c39-b7f0-057d9edeef06` · `website` · `https://airhartaero.com/` · retrieved `2026-11-28T13:08:55.459485+05:30`
- **Website:** `https://www.airhartaero.com/`
- **Industry:** Aerospace
- **Founder discovery status:** `VERIFIED` · extraction method `llm` · checked at `2026-11-29T20:08:47.674563+05:30`
- **People identified:** 3 (2 founder-role, 1 leadership-role)
- **Pages fetched:** 8 OK / 17 failed in pass 1; 8 OK / 17 failed in pass 2
- **Pass 1 runtime:** 17082 ms · **Pass 2 runtime:** 15852 ms

**Fetched URLs and HTTP statuses (pass 1)**

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| OK | 200 | `homepage` | `https://www.airhartaero.com` | https://airhartaero.com/ |
| OK | 200 | `team` | `https://airhartaero.com/about` | https://airhartaero.com/about |
| OK | 200 | `contact` | `https://airhartaero.com/contact` | https://airhartaero.com/contact |
| FAILED | 404 | `team` | `https://www.airhartaero.com/about/leadership` | HTTP 404 for https://www.airhartaero.com/about/leadership |
| FAILED | 404 | `team` | `https://www.airhartaero.com/company/leadership` | HTTP 404 for https://www.airhartaero.com/company/leadership |
| FAILED | 404 | `team` | `https://www.airhartaero.com/leadership` | HTTP 404 for https://www.airhartaero.com/leadership |
| FAILED | 404 | `team` | `https://www.airhartaero.com/leadership-team` | HTTP 404 for https://www.airhartaero.com/leadership-team |
| FAILED | 404 | `team` | `https://www.airhartaero.com/team` | HTTP 404 for https://www.airhartaero.com/team |
| FAILED | 404 | `team` | `https://www.airhartaero.com/about/team` | HTTP 404 for https://www.airhartaero.com/about/team |
| FAILED | 404 | `team` | `https://www.airhartaero.com/company/team` | HTTP 404 for https://www.airhartaero.com/company/team |
| FAILED | 404 | `team` | `https://www.airhartaero.com/our-team` | HTTP 404 for https://www.airhartaero.com/our-team |
| FAILED | 404 | `team` | `https://www.airhartaero.com/people` | HTTP 404 for https://www.airhartaero.com/people |
| FAILED | 404 | `team` | `https://www.airhartaero.com/about/people` | HTTP 404 for https://www.airhartaero.com/about/people |
| OK | 200 | `team` | `https://www.airhartaero.com/about` | https://airhartaero.com/about |
| FAILED | 404 | `team` | `https://www.airhartaero.com/company` | HTTP 404 for https://www.airhartaero.com/company |
| FAILED | 404 | `team` | `https://www.airhartaero.com/company/about` | HTTP 404 for https://www.airhartaero.com/company/about |
| FAILED | 404 | `team` | `https://www.airhartaero.com/about-us` | HTTP 404 for https://www.airhartaero.com/about-us |
| FAILED | 404 | `homepage` | `https://www.airhartaero.com/management` | HTTP 404 for https://www.airhartaero.com/management |
| FAILED | 404 | `team` | `https://www.airhartaero.com/company/management` | HTTP 404 for https://www.airhartaero.com/company/management |
| FAILED | 404 | `team` | `https://www.airhartaero.com/founders` | HTTP 404 for https://www.airhartaero.com/founders |
| OK | 200 | `contact` | `https://www.airhartaero.com/contact` | https://airhartaero.com/contact |
| FAILED | 404 | `contact` | `https://www.airhartaero.com/contact-us` | HTTP 404 for https://www.airhartaero.com/contact-us |
| OK | 200 | `homepage` | `https://www.airhartaero.com/careers` | https://airhartaero.com/careers |
| OK | 200 | `registry` | `https://www.ycombinator.com/companies/airhart-aeronautics` | https://www.ycombinator.com/companies/airhart-aeronautics |

**Recall diagnostics (pass 1)**

- LLM extracted: Nikita Ermoshkin, Nate Thuli, Soren Rademacher, Suleyman Barthe-Sukhera, Aravind Aanand, Bridger Caicedo, Lauren Saponaro, Christian Ruiz, Ben Diachun, Brendan Quinn, Jon Edwards
- Deterministic/heuristic extracted: Nikita Ermoshkin, Nate Thuli, Brendan Quinn, Startup Jobs
- Registry (YC founder cards) extracted: Nikita Ermoshkin
- Stored after classification: Nikita Ermoshkin, Nate Thuli, Brendan Quinn
- Rejected candidates: Soren Rademacher — designation is not a leadership role; Suleyman Barthe-Sukhera — designation is not a leadership role; Aravind Aanand — designation is not a leadership role; Bridger Caicedo — designation is not a leadership role; Lauren Saponaro — designation is not a leadership role; Christian Ruiz — designation is not a leadership role; Ben Diachun — designation is not a leadership role; Jon Edwards — designation is not a leadership role; Startup Jobs — designation looks like page copy

**Founder / leadership records (final state)**

| Name | Role class | Designation | Identity | Designation | Profile | Email | Contact status | Inserted in run 1? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Nate Thuli** | Leadership | President | `PARTIALLY_VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `CONTACT_FORM_AVAILABLE` | pre-existing |
| **Nikita Ermoshkin** | Founder | Co-founder & CEO/CTO | `VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `CONTACT_FORM_AVAILABLE` | pre-existing |
| **Brendan Quinn** | Founder | Co-founder | `VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `CONTACT_FORM_AVAILABLE` | pre-existing |

**Database IDs, timestamps and evidence**

- **Nate Thuli** · `founders.id = 889f399e-2cb0-4441-8b85-0df69270bb4c`
  - Evidence URL: `https://airhartaero.com/about`
  - Created: `2026-11-29T17:40:10.621755+05:30` · last verified: `2026-11-29T20:08:47.674563+05:30` · row updated: `2026-11-29T20:09:04.619863+05:30`
  - Extraction method: `llm+heuristic`
  - Public profile: `https://www.linkedin.com/in/nate-thuli/`
  - Email: status `unavailable` · verified public `none` · general/unverified `none`
  - Evidence excerpt:

    ```text
    er projects. Prior to SpaceX and Cornell, Nikita was a co-founder and systems architect at Carbon, where he worked on the development of Carbon's 3D printing technology and printer architecture.



     Nate Thuli

     President

     ')">

     Nate Thuli is President of Airhart Aeronautics, where he is helping lead the company’s mission to make personal aviation simpler, safer, and more human-centered. He is guiding A
    ```

- **Nikita Ermoshkin** · `founders.id = 326bab75-876f-45fd-aa7f-3f5eee11ba55`
  - Evidence URL: `https://airhartaero.com/about`
  - Created: `2026-11-28T13:11:50.830977+05:30` · last verified: `2026-11-29T20:08:47.674563+05:30` · row updated: `2026-11-29T20:09:04.531797+05:30`
  - Extraction method: `llm+heuristic+registry`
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

- **Brendan Quinn** · `founders.id = efadc125-3c14-42a5-ac3a-e670b1960505`
  - Evidence URL: `https://airhartaero.com/about`
  - Created: `2026-11-29T18:18:26.165328+05:30` · last verified: `2026-11-29T20:08:47.674563+05:30` · row updated: `2026-11-29T20:09:04.751614+05:30`
  - Extraction method: `llm+heuristic`
  - Public profile: `https://www.linkedin.com/in/brendanjohnquinn/`
  - Email: status `unavailable` · verified public `none` · general/unverified `none`
  - Evidence excerpt:

    ```text
    earch aircraft; world’s largest composites airplane, Stratolaunch; an all-electric personal air vehicle, BlackFly, and SA-2, product concept for electric vertical take-off & landing flying taxi.



     Brendan Quinn

     Co-founder

     ')">

     Brendan Quinn is a software engineer who specializes in low level software and embedded systems. He previously worked at Apple as a technical lead on the prototyping and emulat
    ```

**Run 1 outcome:** created 0 (—), updated 3, removed 0 (—).

---

### 2. Airweave

- **Startup ID:** `b85cdc97-8a48-4a63-8a18-7471c6fe1502`
- **Discovery source:** `yc_directory`
- **Source row:** `ac73d093-67b8-4ffb-b816-b6287ebf48ce` · `yc_directory` · `https://www.ycombinator.com/companies/airweave` · retrieved `2026-11-28T11:44:04.166123+05:30`
- **Source row:** `d48b303a-7064-4aa2-a3c5-96a2e589c159` · `website` · `https://airweave.ai` · retrieved `2026-11-28T11:58:08.842942+05:30`
- **Website:** `https://airweave.ai`
- **Industry:** AI / Data Retrieval
- **Founder discovery status:** `PARTIALLY_VERIFIED` · extraction method `llm` · checked at `2026-11-29T20:09:20.632595+05:30`
- **People identified:** 2 (2 founder-role, 0 leadership-role)
- **Pages fetched:** 4 OK / 18 failed in pass 1; 4 OK / 18 failed in pass 2
- **Pass 1 runtime:** 9665 ms · **Pass 2 runtime:** 13086 ms

**Fetched URLs and HTTP statuses (pass 1)**

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| OK | 200 | `homepage` | `https://airweave.ai` | https://airweave.ai |
| OK | 200 | `contact` | `https://airweave.ai/contact` | https://airweave.ai/contact |
| FAILED | 404 | `team` | `https://airweave.ai/about/leadership` | HTTP 404 for https://airweave.ai/about/leadership |
| FAILED | 404 | `team` | `https://airweave.ai/company/leadership` | HTTP 404 for https://airweave.ai/company/leadership |
| FAILED | 404 | `team` | `https://airweave.ai/leadership` | HTTP 404 for https://airweave.ai/leadership |
| FAILED | 404 | `team` | `https://airweave.ai/leadership-team` | HTTP 404 for https://airweave.ai/leadership-team |
| FAILED | 404 | `team` | `https://airweave.ai/team` | HTTP 404 for https://airweave.ai/team |
| FAILED | 404 | `team` | `https://airweave.ai/about/team` | HTTP 404 for https://airweave.ai/about/team |
| FAILED | 404 | `team` | `https://airweave.ai/company/team` | HTTP 404 for https://airweave.ai/company/team |
| FAILED | 404 | `team` | `https://airweave.ai/our-team` | HTTP 404 for https://airweave.ai/our-team |
| FAILED | 404 | `team` | `https://airweave.ai/people` | HTTP 404 for https://airweave.ai/people |
| FAILED | 404 | `team` | `https://airweave.ai/about/people` | HTTP 404 for https://airweave.ai/about/people |
| FAILED | 404 | `team` | `https://airweave.ai/about` | HTTP 404 for https://airweave.ai/about |
| FAILED | 404 | `team` | `https://airweave.ai/company` | HTTP 404 for https://airweave.ai/company |
| FAILED | 404 | `team` | `https://airweave.ai/company/about` | HTTP 404 for https://airweave.ai/company/about |
| FAILED | 404 | `team` | `https://airweave.ai/about-us` | HTTP 404 for https://airweave.ai/about-us |
| FAILED | 404 | `homepage` | `https://airweave.ai/management` | HTTP 404 for https://airweave.ai/management |
| FAILED | 404 | `team` | `https://airweave.ai/company/management` | HTTP 404 for https://airweave.ai/company/management |
| FAILED | 404 | `team` | `https://airweave.ai/founders` | HTTP 404 for https://airweave.ai/founders |
| FAILED | 404 | `contact` | `https://airweave.ai/contact-us` | HTTP 404 for https://airweave.ai/contact-us |
| OK | 200 | `homepage` | `https://airweave.ai/careers` | https://airweave.ai/careers |
| OK | 200 | `registry` | `https://www.ycombinator.com/companies/airweave` | https://www.ycombinator.com/companies/airweave |

**Recall diagnostics (pass 1)**

- LLM extracted: —
- Deterministic/heuristic extracted: Startup Jobs
- Registry (YC founder cards) extracted: Lennert Jansen, Rauf Akdemir
- Stored after classification: Lennert Jansen, Rauf Akdemir
- Rejected candidates: Startup Jobs — designation looks like page copy

**Founder / leadership records (final state)**

| Name | Role class | Designation | Identity | Designation | Profile | Email | Contact status | Inserted in run 1? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Lennert Jansen** | Founder | Founder/CEO | `PARTIALLY_VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `CONTACT_FORM_AVAILABLE` | pre-existing |
| **Rauf Akdemir** | Founder | Founder/CTO | `PARTIALLY_VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `CONTACT_FORM_AVAILABLE` | pre-existing |

**Database IDs, timestamps and evidence**

- **Lennert Jansen** · `founders.id = 1fa836c1-e327-4eee-9677-ab576e7eb48c`
  - Evidence URL: `https://www.ycombinator.com/companies/airweave`
  - Created: `2026-11-29T17:40:37.922790+05:30` · last verified: `2026-11-29T20:09:20.632595+05:30` · row updated: `2026-11-29T20:09:30.216993+05:30`
  - Extraction method: `registry`
  - Public profile: `https://www.ycombinator.com/founders/1896666-lennert-jansen`
  - Email: status `unavailable` · verified public `none` · general/unverified `none`
  - Evidence excerpt:

    ```text
    across workspaces. It connects to productivity tools, email, document stores, or any private data source and transforms their contents into searchable knowledge bases for agents.

     Active Founders

     Lennert Jansen Founder/CEO
     Building the context retrieval layer for agents


     Lennert Jansen Founder/CEO

     Building the context retrieval layer for agents


     Rauf Akdemir Founder/CTO
     Building Airweave, the dev
    ```

- **Rauf Akdemir** · `founders.id = 092d0a77-de1c-4c05-9981-b8d0e7742f89`
  - Evidence URL: `https://www.ycombinator.com/companies/airweave`
  - Created: `2026-11-29T17:40:37.979047+05:30` · last verified: `2026-11-29T20:09:20.632595+05:30` · row updated: `2026-11-29T20:09:30.295564+05:30`
  - Extraction method: `registry`
  - Public profile: `https://www.ycombinator.com/founders/1971956-rauf-akdemir`
  - Email: status `unavailable` · verified public `none` · general/unverified `none`
  - Evidence excerpt:

    ```text
    bases for agents.

     Active Founders

     Lennert Jansen Founder/CEO
     Building the context retrieval layer for agents


     Lennert Jansen Founder/CEO

     Building the context retrieval layer for agents


     Rauf Akdemir Founder/CTO
     Building Airweave, the dev tool that turns any app into agent knowledge.


     Rauf Akdemir Founder/CTO

     Building Airweave, the dev tool that turns any app into agent knowledge.

     Latest
    ```

**Run 1 outcome:** created 0 (—), updated 2, removed 0 (—).

---

### 3. Munito AI

- **Startup ID:** `ae3e5259-414f-47a1-bef7-406c157f3a07`
- **Discovery source:** `yc_directory`
- **Source row:** `cab67dc7-90c8-4d0e-91c6-eb44976d8772` · `yc_directory` · `https://www.ycombinator.com/companies/munito-ai` · retrieved `2026-11-28T11:44:04.195792+05:30`
- **Source row:** `bee561be-32d5-48c3-b64d-5b9a81b1cff2` · `website` · `https://munito.ai` · retrieved `2026-11-28T14:03:54.722347+05:30`
- **Website:** `https://munito.ai`
- **Industry:** Artificial Intelligence
- **Founder discovery status:** `PARTIALLY_VERIFIED` · extraction method `llm` · checked at `2026-11-29T20:09:43.407228+05:30`
- **People identified:** 1 (1 founder-role, 0 leadership-role)
- **Pages fetched:** 3 OK / 19 failed in pass 1; 3 OK / 19 failed in pass 2
- **Pass 1 runtime:** 27232 ms · **Pass 2 runtime:** 23886 ms

**Fetched URLs and HTTP statuses (pass 1)**

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| OK | 200 | `homepage` | `https://munito.ai` | https://munito.ai |
| FAILED | 404 | `team` | `https://munito.ai/about/leadership` | HTTP 404 for https://munito.ai/about/leadership |
| FAILED | 404 | `team` | `https://munito.ai/company/leadership` | HTTP 404 for https://munito.ai/company/leadership |
| FAILED | 404 | `team` | `https://munito.ai/leadership` | HTTP 404 for https://munito.ai/leadership |
| FAILED | 404 | `team` | `https://munito.ai/leadership-team` | HTTP 404 for https://munito.ai/leadership-team |
| FAILED | 404 | `team` | `https://munito.ai/team` | HTTP 404 for https://munito.ai/team |
| FAILED | 404 | `team` | `https://munito.ai/about/team` | HTTP 404 for https://munito.ai/about/team |
| FAILED | 404 | `team` | `https://munito.ai/company/team` | HTTP 404 for https://munito.ai/company/team |
| FAILED | 404 | `team` | `https://munito.ai/our-team` | HTTP 404 for https://munito.ai/our-team |
| FAILED | 404 | `team` | `https://munito.ai/people` | HTTP 404 for https://munito.ai/people |
| FAILED | 404 | `team` | `https://munito.ai/about/people` | HTTP 404 for https://munito.ai/about/people |
| FAILED | 404 | `team` | `https://munito.ai/about` | HTTP 404 for https://munito.ai/about |
| FAILED | 404 | `team` | `https://munito.ai/company` | HTTP 404 for https://munito.ai/company |
| FAILED | 404 | `team` | `https://munito.ai/company/about` | HTTP 404 for https://munito.ai/company/about |
| FAILED | 404 | `team` | `https://munito.ai/about-us` | HTTP 404 for https://munito.ai/about-us |
| FAILED | 404 | `homepage` | `https://munito.ai/management` | HTTP 404 for https://munito.ai/management |
| FAILED | 404 | `team` | `https://munito.ai/company/management` | HTTP 404 for https://munito.ai/company/management |
| FAILED | 404 | `team` | `https://munito.ai/founders` | HTTP 404 for https://munito.ai/founders |
| OK | 200 | `contact` | `https://munito.ai/contact` | https://munito.ai/contact |
| FAILED | 404 | `contact` | `https://munito.ai/contact-us` | HTTP 404 for https://munito.ai/contact-us |
| FAILED | 404 | `homepage` | `https://munito.ai/careers` | HTTP 404 for https://munito.ai/careers |
| OK | 200 | `registry` | `https://www.ycombinator.com/companies/munito-ai` | https://www.ycombinator.com/companies/munito-ai |

**Recall diagnostics (pass 1)**

- LLM extracted: Alexey Eryshev
- Deterministic/heuristic extracted: Startup Jobs
- Registry (YC founder cards) extracted: Alexey Eryshev
- Stored after classification: Alexey Eryshev
- Rejected candidates: Startup Jobs — designation looks like page copy

**Founder / leadership records (final state)**

| Name | Role class | Designation | Identity | Designation | Profile | Email | Contact status | Inserted in run 1? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Alexey Eryshev** | Founder | Founder/CEO | `PARTIALLY_VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `UNVERIFIED_EMAIL` | pre-existing |

**Database IDs, timestamps and evidence**

- **Alexey Eryshev** · `founders.id = 4b70cfcd-2812-46e1-930a-1edd5c151268`
  - Evidence URL: `https://www.ycombinator.com/companies/munito-ai`
  - Created: `2026-11-29T02:06:08.181624+05:30` · last verified: `2026-11-29T20:09:43.407228+05:30` · row updated: `2026-11-29T20:10:10.635414+05:30`
  - Extraction method: `llm+registry`
  - Public profile: `https://www.ycombinator.com/founders/2088690-alexey-eryshev`
  - Email: status `unavailable` · verified public `none` · general/unverified `support@munito.ai`
  - Evidence excerpt:

    ```text
    the former inference lead at Mistral AI, Munito AI is built on one belief: open and independent intelligence, both models and inference, is key to economic growth and prosperity.

     Active Founders

     Alexey Eryshev Founder/CEO
     Founder at Munito AI, open model AI cloud for Europe.
    I led inference at Mistral AI, where my team built the API and inference products, and I built Le Chat's Deep Research. Before that,
    ```

**Run 1 outcome:** created 0 (—), updated 1, removed 0 (—).

---

### 4. AirPair

- **Startup ID:** `18fd1988-c120-49f3-a14a-0700d1e309a9`
- **Discovery source:** `yc_directory`
- **Source row:** `386005b0-6383-439f-8aa4-bef7d7af29c4` · `yc_directory` · `https://www.ycombinator.com/companies/airpair` · retrieved `2026-11-28T11:44:04.184673+05:30`
- **Website:** `http://airpair.com`
- **Industry:** B2B
- **Founder discovery status:** `PARTIALLY_VERIFIED` · extraction method `llm` · checked at `2026-11-29T20:10:34.552594+05:30`
- **People identified:** 3 (3 founder-role, 0 leadership-role)
- **Pages fetched:** 1 OK / 22 failed in pass 1; 1 OK / 22 failed in pass 2
- **Pass 1 runtime:** 23557 ms · **Pass 2 runtime:** 20267 ms

**Fetched URLs and HTTP statuses (pass 1)**

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| FAILED | 503 | `homepage` | `http://airpair.com` | HTTP 503 for http://airpair.com |
| FAILED | 503 | `team` | `http://airpair.com/about/leadership` | HTTP 503 for http://airpair.com/about/leadership |
| FAILED | 503 | `team` | `http://airpair.com/company/leadership` | HTTP 503 for http://airpair.com/company/leadership |
| FAILED | 503 | `team` | `http://airpair.com/leadership` | HTTP 503 for http://airpair.com/leadership |
| FAILED | 503 | `team` | `http://airpair.com/leadership-team` | HTTP 503 for http://airpair.com/leadership-team |
| FAILED | 503 | `team` | `http://airpair.com/team` | HTTP 503 for http://airpair.com/team |
| FAILED | 503 | `team` | `http://airpair.com/about/team` | HTTP 503 for http://airpair.com/about/team |
| FAILED | 503 | `team` | `http://airpair.com/company/team` | HTTP 503 for http://airpair.com/company/team |
| FAILED | 503 | `team` | `http://airpair.com/our-team` | HTTP 503 for http://airpair.com/our-team |
| FAILED | 503 | `team` | `http://airpair.com/people` | HTTP 503 for http://airpair.com/people |
| FAILED | 503 | `team` | `http://airpair.com/about/people` | HTTP 503 for http://airpair.com/about/people |
| FAILED | 503 | `team` | `http://airpair.com/about` | HTTP 503 for http://airpair.com/about |
| FAILED | 503 | `team` | `http://airpair.com/company` | HTTP 503 for http://airpair.com/company |
| FAILED | 503 | `team` | `http://airpair.com/company/about` | HTTP 503 for http://airpair.com/company/about |
| FAILED | 503 | `team` | `http://airpair.com/about-us` | HTTP 503 for http://airpair.com/about-us |
| FAILED | 503 | `homepage` | `http://airpair.com/management` | HTTP 503 for http://airpair.com/management |
| FAILED | 503 | `team` | `http://airpair.com/company/management` | HTTP 503 for http://airpair.com/company/management |
| FAILED | 503 | `team` | `http://airpair.com/founders` | HTTP 503 for http://airpair.com/founders |
| FAILED | 503 | `contact` | `http://airpair.com/contact` | HTTP 503 for http://airpair.com/contact |
| FAILED | 503 | `contact` | `http://airpair.com/contact-us` | HTTP 503 for http://airpair.com/contact-us |
| FAILED | 503 | `homepage` | `http://airpair.com/careers` | HTTP 503 for http://airpair.com/careers |
| OK | 200 | `registry` | `https://www.ycombinator.com/companies/airpair` | https://www.ycombinator.com/companies/airpair |

**Recall diagnostics (pass 1)**

- LLM extracted: Maksim Ioffe, Jonathon Kresner, Igor Lebovic
- Deterministic/heuristic extracted: Startup Jobs
- Registry (YC founder cards) extracted: Maksim Ioffe, Jonathon Kresner, Igor Lebovic
- Stored after classification: Maksim Ioffe, Jonathon Kresner, Igor Lebovic
- Rejected candidates: Startup Jobs — designation looks like page copy

**Founder / leadership records (final state)**

| Name | Role class | Designation | Identity | Designation | Profile | Email | Contact status | Inserted in run 1? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Maksim Ioffe** | Founder | Founder/COO | `PARTIALLY_VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `PROFILE_ONLY` | pre-existing |
| **Jonathon Kresner** | Founder | Founder | `PARTIALLY_VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `PROFILE_ONLY` | pre-existing |
| **Igor Lebovic** | Founder | Founder/CMO | `PARTIALLY_VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `PROFILE_ONLY` | pre-existing |

**Database IDs, timestamps and evidence**

- **Maksim Ioffe** · `founders.id = fb07c365-c814-41b6-93df-a0f65476b6be`
  - Evidence URL: `https://www.ycombinator.com/companies/airpair`
  - Created: `2026-11-29T02:03:56.444683+05:30` · last verified: `2026-11-29T20:10:34.552594+05:30` · row updated: `2026-11-29T20:10:57.930533+05:30`
  - Extraction method: `llm+registry`
  - Public profile: `https://www.ycombinator.com/founders/41815-maksim-ioffe`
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
  - Created: `2026-11-29T02:03:56.472415+05:30` · last verified: `2026-11-29T20:10:34.552594+05:30` · row updated: `2026-11-29T20:10:58.046354+05:30`
  - Extraction method: `llm+registry`
  - Public profile: `https://www.ycombinator.com/founders/24357-jonathon-kresner`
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
  - Created: `2026-11-29T02:03:56.492109+05:30` · last verified: `2026-11-29T20:10:34.552594+05:30` · row updated: `2026-11-29T20:10:58.097493+05:30`
  - Extraction method: `llm+registry`
  - Public profile: `https://www.ycombinator.com/founders/27734-igor-lebovic`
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
- **Source row:** `082047ab-14e4-4c23-9e0f-d8ca1c19f540` · `yc_directory` · `https://www.ycombinator.com/companies/callbook-ai` · retrieved `2026-11-28T11:44:04.205250+05:30`
- **Source row:** `9f1b0b1d-0f1a-4e55-9e95-676e0026ff02` · `website` · `https://www.callbook.ai/` · retrieved `2026-11-28T14:04:44.720024+05:30`
- **Website:** `https://callbook.ai`
- **Industry:** Collections
- **Founder discovery status:** `PARTIALLY_VERIFIED` · extraction method `llm` · checked at `2026-11-29T20:11:18.401441+05:30`
- **People identified:** 2 (2 founder-role, 0 leadership-role)
- **Pages fetched:** 4 OK / 20 failed in pass 1; 4 OK / 20 failed in pass 2
- **Pass 1 runtime:** 27479 ms · **Pass 2 runtime:** 27282 ms

**Fetched URLs and HTTP statuses (pass 1)**

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| OK | 200 | `homepage` | `https://callbook.ai` | https://www.callbook.ai/ |
| OK | 200 | `homepage` | `https://www.callbook.ai/#customers` | https://www.callbook.ai/#customers |
| FAILED | 404 | `team` | `https://callbook.ai/about/leadership` | HTTP 404 for https://callbook.ai/about/leadership |
| FAILED | 404 | `team` | `https://callbook.ai/company/leadership` | HTTP 404 for https://callbook.ai/company/leadership |
| FAILED | 404 | `team` | `https://callbook.ai/leadership` | HTTP 404 for https://callbook.ai/leadership |
| FAILED | 404 | `team` | `https://callbook.ai/leadership-team` | HTTP 404 for https://callbook.ai/leadership-team |
| FAILED | 404 | `team` | `https://callbook.ai/team` | HTTP 404 for https://callbook.ai/team |
| FAILED | 404 | `team` | `https://callbook.ai/about/team` | HTTP 404 for https://callbook.ai/about/team |
| FAILED | 404 | `team` | `https://callbook.ai/company/team` | HTTP 404 for https://callbook.ai/company/team |
| FAILED | 404 | `team` | `https://callbook.ai/our-team` | HTTP 404 for https://callbook.ai/our-team |
| FAILED | 404 | `team` | `https://callbook.ai/people` | HTTP 404 for https://callbook.ai/people |
| FAILED | 404 | `team` | `https://callbook.ai/about/people` | HTTP 404 for https://callbook.ai/about/people |
| FAILED | 404 | `team` | `https://callbook.ai/about` | HTTP 404 for https://callbook.ai/about |
| FAILED | 404 | `team` | `https://callbook.ai/company` | HTTP 404 for https://callbook.ai/company |
| FAILED | 404 | `team` | `https://callbook.ai/company/about` | HTTP 404 for https://callbook.ai/company/about |
| FAILED | 404 | `team` | `https://callbook.ai/about-us` | HTTP 404 for https://callbook.ai/about-us |
| FAILED | 404 | `homepage` | `https://callbook.ai/management` | HTTP 404 for https://callbook.ai/management |
| FAILED | 404 | `team` | `https://callbook.ai/company/management` | HTTP 404 for https://callbook.ai/company/management |
| FAILED | 404 | `team` | `https://callbook.ai/founders` | HTTP 404 for https://callbook.ai/founders |
| FAILED | 404 | `contact` | `https://callbook.ai/contact` | HTTP 404 for https://callbook.ai/contact |
| FAILED | 404 | `contact` | `https://callbook.ai/contact-us` | HTTP 404 for https://callbook.ai/contact-us |
| FAILED | 404 | `homepage` | `https://callbook.ai/careers` | HTTP 404 for https://callbook.ai/careers |
| OK | 200 | `registry` | `https://www.ycombinator.com/companies/callbook-ai` | https://www.ycombinator.com/companies/callbook-ai |

**Recall diagnostics (pass 1)**

- LLM extracted: Diego Avellaneda, Daniel Martinez, Jon Xu
- Deterministic/heuristic extracted: Startup Jobs
- Registry (YC founder cards) extracted: Diego Avellaneda, Daniel Martinez
- Stored after classification: Diego Avellaneda, Daniel Martinez
- Rejected candidates: Jon Xu — designation is not a leadership role; Startup Jobs — designation looks like page copy

**Founder / leadership records (final state)**

| Name | Role class | Designation | Identity | Designation | Profile | Email | Contact status | Inserted in run 1? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Diego Avellaneda** | Founder | Founder/CEO | `PARTIALLY_VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `PROFILE_ONLY` | pre-existing |
| **Daniel Martinez** | Founder | Founder & Product | `PARTIALLY_VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `PROFILE_ONLY` | pre-existing |

**Database IDs, timestamps and evidence**

- **Diego Avellaneda** · `founders.id = 38ccb6d4-5dbf-4072-a4e8-1759a11559ba`
  - Evidence URL: `https://www.ycombinator.com/companies/callbook-ai`
  - Created: `2026-11-28T15:11:00.937282+05:30` · last verified: `2026-11-29T20:11:18.401441+05:30` · row updated: `2026-11-29T20:11:45.803295+05:30`
  - Extraction method: `llm+registry`
  - Public profile: `https://www.ycombinator.com/founders/2639620-diego-avellaneda`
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
  - Created: `2026-11-28T15:11:00.940112+05:30` · last verified: `2026-11-29T20:11:18.401441+05:30` · row updated: `2026-11-29T20:11:45.869047+05:30`
  - Extraction method: `llm+registry`
  - Public profile: `https://www.ycombinator.com/founders/325909-daniel-martinez`
  - Email: status `unavailable` · verified public `none` · general/unverified `none`
  - Evidence excerpt:

    ```text
    in IoT applying TinyML to real-time truck telemetry 6+ years in embedded ML. Former Senior Software Engineer at CI&T, where he built Audi's e-commerce car-purchasing platform. Second-time founder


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
- **Source row:** `3df27e79-e0cb-4292-bbf3-ae3b4eba1699` · `yc_directory` · `https://www.ycombinator.com/companies/shape-shapescale` · retrieved `2026-11-29T02:02:42.414169+05:30`
- **Source row:** `f78ae2f6-5211-4e81-85da-727f3dcef69c` · `website` · `https://shapescale.com` · retrieved `2026-11-29T04:28:54.969439+05:30`
- **Website:** `https://shapescale.com`
- **Industry:** Consumer
- **Founder discovery status:** `VERIFIED` · extraction method `llm` · checked at `2026-11-29T20:12:13.188988+05:30`
- **People identified:** 3 (2 founder-role, 1 leadership-role)
- **Pages fetched:** 6 OK / 18 failed in pass 1; 6 OK / 18 failed in pass 2
- **Pass 1 runtime:** 32141 ms · **Pass 2 runtime:** 31931 ms

**Fetched URLs and HTTP statuses (pass 1)**

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| OK | 200 | `homepage` | `https://shapescale.com` | https://shapescale.com |
| OK | 200 | `team` | `https://shapescale.com/company.html` | https://shapescale.com/company.html |
| OK | 200 | `homepage` | `https://shapescale.com/tech.html` | https://shapescale.com/tech.html |
| FAILED | 404 | `team` | `https://shapescale.com/about/leadership` | HTTP 404 for https://shapescale.com/about/leadership |
| FAILED | 404 | `team` | `https://shapescale.com/company/leadership` | HTTP 404 for https://shapescale.com/company/leadership |
| FAILED | 404 | `team` | `https://shapescale.com/leadership` | HTTP 404 for https://shapescale.com/leadership |
| FAILED | 404 | `team` | `https://shapescale.com/leadership-team` | HTTP 404 for https://shapescale.com/leadership-team |
| FAILED | 404 | `team` | `https://shapescale.com/team` | HTTP 404 for https://shapescale.com/team |
| FAILED | 404 | `team` | `https://shapescale.com/about/team` | HTTP 404 for https://shapescale.com/about/team |
| FAILED | 404 | `team` | `https://shapescale.com/company/team` | HTTP 404 for https://shapescale.com/company/team |
| FAILED | 404 | `team` | `https://shapescale.com/our-team` | HTTP 404 for https://shapescale.com/our-team |
| FAILED | 404 | `team` | `https://shapescale.com/people` | HTTP 404 for https://shapescale.com/people |
| FAILED | 404 | `team` | `https://shapescale.com/about/people` | HTTP 404 for https://shapescale.com/about/people |
| OK | 200 | `team` | `https://shapescale.com/about` | https://shapescale.com/company.html |
| FAILED | 404 | `team` | `https://shapescale.com/company` | HTTP 404 for https://shapescale.com/company |
| FAILED | 404 | `team` | `https://shapescale.com/company/about` | HTTP 404 for https://shapescale.com/company/about |
| FAILED | 404 | `team` | `https://shapescale.com/about-us` | HTTP 404 for https://shapescale.com/about-us |
| FAILED | 404 | `homepage` | `https://shapescale.com/management` | HTTP 404 for https://shapescale.com/management |
| FAILED | 404 | `team` | `https://shapescale.com/company/management` | HTTP 404 for https://shapescale.com/company/management |
| FAILED | 404 | `team` | `https://shapescale.com/founders` | HTTP 404 for https://shapescale.com/founders |
| FAILED | 404 | `contact` | `https://shapescale.com/contact` | HTTP 404 for https://shapescale.com/contact |
| FAILED | 404 | `contact` | `https://shapescale.com/contact-us` | HTTP 404 for https://shapescale.com/contact-us |
| OK | 200 | `homepage` | `https://shapescale.com/careers` | https://shapescale.com/careers/ |
| OK | 200 | `registry` | `https://www.ycombinator.com/companies/shape-shapescale` | https://www.ycombinator.com/companies/shape-shapescale |

**Recall diagnostics (pass 1)**

- LLM extracted: Alexandre Wayenberg, Martin Kessler, Lilla Laczo, Philippe Rétornaz, Feliks Yaretskiy, Alexander Lux, Xavier Ducourneau
- Deterministic/heuristic extracted: Alexandre Wayenberg, Martin Kessler, Philippe Rétornaz, Startup Jobs
- Registry (YC founder cards) extracted: Alexandre Wayenberg, Martin Kessler
- Stored after classification: Alexandre Wayenberg, Martin Kessler, Philippe Rétornaz
- Rejected candidates: Lilla Laczo — designation is not a leadership role; Feliks Yaretskiy — designation is not a leadership role; Alexander Lux — designation is not a leadership role; Xavier Ducourneau — designation is not a leadership role; Startup Jobs — designation looks like page copy

**Founder / leadership records (final state)**

| Name | Role class | Designation | Identity | Designation | Profile | Email | Contact status | Inserted in run 1? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Martin Kessler** | Founder | Founder & COO | `VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `CONTACT_FORM_AVAILABLE` | pre-existing |
| **Alexandre Wayenberg** | Founder | Founder & CEO | `VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `CONTACT_FORM_AVAILABLE` | pre-existing |
| **Philippe Rétornaz** | Leadership | Head of software | `PARTIALLY_VERIFIED` | `VERIFIED` | `NOT_FOUND` | `unavailable` | `CONTACT_FORM_AVAILABLE` | pre-existing |

**Database IDs, timestamps and evidence**

- **Martin Kessler** · `founders.id = ba702151-b37f-4ef0-8b9f-c18fffc5a2a0`
  - Evidence URL: `https://shapescale.com/company.html`
  - Created: `2026-11-29T03:54:34.827950+05:30` · last verified: `2026-11-29T20:12:13.188988+05:30` · row updated: `2026-11-29T20:12:45.262199+05:30`
  - Extraction method: `llm+heuristic+registry`
  - Public profile: `https://www.ycombinator.com/founders/81075-martin-kessler`
  - Email: status `unavailable` · verified public `none` · general/unverified `none`
  - Evidence excerpt:

    ```text
    g, and data science, we are dedicated to pushing boundaries and delivering products that inspire and improve lives.







     Our Team










     Alexandre Wayenberg

     Founder & CEO





     Martin Kessler

     Founder & COO





     Lilla Laczo

     Marketing





     Philippe Rétornaz

     Head of software





     Feliks Yaretskiy

     Senior backend engineer





     Alexander Lux

     Production engineer
    ```

- **Alexandre Wayenberg** · `founders.id = 59255944-45f5-4ea9-a7e7-394843a2c63e`
  - Evidence URL: `https://shapescale.com/company.html`
  - Created: `2026-11-29T03:54:34.815725+05:30` · last verified: `2026-11-29T20:12:13.188988+05:30` · row updated: `2026-11-29T20:12:45.215976+05:30`
  - Extraction method: `llm+heuristic+registry`
  - Public profile: `https://www.ycombinator.com/founders/80935-alexandre-wayenberg`
  - Email: status `unavailable` · verified public `none` · general/unverified `none`
  - Evidence excerpt:

    ```text
    alth. With a commitment to design, engineering, and data science, we are dedicated to pushing boundaries and delivering products that inspire and improve lives.







     Our Team










     Alexandre Wayenberg

     Founder & CEO





     Martin Kessler

     Founder & COO





     Lilla Laczo

     Marketing





     Philippe Rétornaz

     Head of software





     Feliks Yaretskiy

     Senior backend engineer





     Ale
    ```

- **Philippe Rétornaz** · `founders.id = c4de7738-5af0-41d0-93b3-d651c601089a`
  - Evidence URL: `https://shapescale.com/company.html`
  - Created: `2026-11-29T17:43:57.065875+05:30` · last verified: `2026-11-29T20:12:13.188988+05:30` · row updated: `2026-11-29T20:12:45.309377+05:30`
  - Extraction method: `llm+heuristic`
  - Public profile: none (`NOT_FOUND`)
  - Email: status `unavailable` · verified public `none` · general/unverified `none`
  - Evidence excerpt:

    ```text
    g products that inspire and improve lives.







     Our Team










     Alexandre Wayenberg

     Founder & CEO





     Martin Kessler

     Founder & COO





     Lilla Laczo

     Marketing





     Philippe Rétornaz

     Head of software





     Feliks Yaretskiy

     Senior backend engineer





     Alexander Lux

     Production engineer





     Xavier Ducourneau

     Marketing












     Origin Story
    ```

**Run 1 outcome:** created 0 (—), updated 3, removed 0 (—).

---

### 7. Aikido Technologies

- **Startup ID:** `28d1f9be-f1a8-453c-911a-e89f780d5485`
- **Discovery source:** `yc_directory`
- **Source row:** `d7b2b974-fbd2-4235-9430-7a1e97f9a483` · `yc_directory` · `https://www.ycombinator.com/companies/aikido-technologies` · retrieved `2026-11-28T11:44:04.148281+05:30`
- **Source row:** `b12ea304-577c-468e-8454-5ad8eea9d201` · `website` · `https://www.aikidotechnologies.com` · retrieved `2026-11-28T11:57:23.520232+05:30`
- **Website:** `https://www.aikidotechnologies.com`
- **Industry:** Data Centers
- **Founder discovery status:** `VERIFIED` · extraction method `llm` · checked at `2026-11-29T20:13:17.293457+05:30`
- **People identified:** 3 (3 founder-role, 0 leadership-role)
- **Pages fetched:** 3 OK / 19 failed in pass 1; 3 OK / 19 failed in pass 2
- **Pass 1 runtime:** 21910 ms · **Pass 2 runtime:** 13810 ms

**Fetched URLs and HTTP statuses (pass 1)**

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| OK | 200 | `homepage` | `https://www.aikidotechnologies.com` | https://www.aikidotechnologies.com |
| OK | 200 | `team` | `https://www.aikidotechnologies.com/about` | https://www.aikidotechnologies.com/about |
| FAILED | 404 | `team` | `https://www.aikidotechnologies.com/about/leadership` | HTTP 404 for https://www.aikidotechnologies.com/about/leadership |
| FAILED | 404 | `team` | `https://www.aikidotechnologies.com/company/leadership` | HTTP 404 for https://www.aikidotechnologies.com/company/leadership |
| FAILED | 404 | `team` | `https://www.aikidotechnologies.com/leadership` | HTTP 404 for https://www.aikidotechnologies.com/leadership |
| FAILED | 404 | `team` | `https://www.aikidotechnologies.com/leadership-team` | HTTP 404 for https://www.aikidotechnologies.com/leadership-team |
| FAILED | 404 | `team` | `https://www.aikidotechnologies.com/team` | HTTP 404 for https://www.aikidotechnologies.com/team |
| FAILED | 404 | `team` | `https://www.aikidotechnologies.com/about/team` | HTTP 404 for https://www.aikidotechnologies.com/about/team |
| FAILED | 404 | `team` | `https://www.aikidotechnologies.com/company/team` | HTTP 404 for https://www.aikidotechnologies.com/company/team |
| FAILED | 404 | `team` | `https://www.aikidotechnologies.com/our-team` | HTTP 404 for https://www.aikidotechnologies.com/our-team |
| FAILED | 404 | `team` | `https://www.aikidotechnologies.com/people` | HTTP 404 for https://www.aikidotechnologies.com/people |
| FAILED | 404 | `team` | `https://www.aikidotechnologies.com/about/people` | HTTP 404 for https://www.aikidotechnologies.com/about/people |
| FAILED | 404 | `team` | `https://www.aikidotechnologies.com/company` | HTTP 404 for https://www.aikidotechnologies.com/company |
| FAILED | 404 | `team` | `https://www.aikidotechnologies.com/company/about` | HTTP 404 for https://www.aikidotechnologies.com/company/about |
| FAILED | 404 | `team` | `https://www.aikidotechnologies.com/about-us` | HTTP 404 for https://www.aikidotechnologies.com/about-us |
| FAILED | 404 | `homepage` | `https://www.aikidotechnologies.com/management` | HTTP 404 for https://www.aikidotechnologies.com/management |
| FAILED | 404 | `team` | `https://www.aikidotechnologies.com/company/management` | HTTP 404 for https://www.aikidotechnologies.com/company/management |
| FAILED | 404 | `team` | `https://www.aikidotechnologies.com/founders` | HTTP 404 for https://www.aikidotechnologies.com/founders |
| FAILED | 404 | `contact` | `https://www.aikidotechnologies.com/contact` | HTTP 404 for https://www.aikidotechnologies.com/contact |
| FAILED | 404 | `contact` | `https://www.aikidotechnologies.com/contact-us` | HTTP 404 for https://www.aikidotechnologies.com/contact-us |
| FAILED | 404 | `homepage` | `https://www.aikidotechnologies.com/careers` | HTTP 404 for https://www.aikidotechnologies.com/careers |
| OK | 200 | `registry` | `https://www.ycombinator.com/companies/aikido-technologies` | https://www.ycombinator.com/companies/aikido-technologies |

**Recall diagnostics (pass 1)**

- LLM extracted: Sam Kanner, Bingbin Yu, James Reeves
- Deterministic/heuristic extracted: Sam Kanner, Bingbin Yu, James Reeves, Startup Jobs
- Registry (YC founder cards) extracted: Sam Kanner, James Reeves, Bingbin Yu
- Stored after classification: Sam Kanner, Bingbin Yu, James Reeves
- Rejected candidates: Startup Jobs — designation looks like page copy

**Founder / leadership records (final state)**

| Name | Role class | Designation | Identity | Designation | Profile | Email | Contact status | Inserted in run 1? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Bingbin Yu** | Founder | Founder; Chief Engineer, Platforms | `VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `UNVERIFIED_EMAIL` | pre-existing |
| **Sam Kanner** | Founder | Founder/CEO | `VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `UNVERIFIED_EMAIL` | pre-existing |
| **James Reeves** | Founder | Founder; Chief Engineer, Wind Turbines | `VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `UNVERIFIED_EMAIL` | pre-existing |

**Database IDs, timestamps and evidence**

- **Bingbin Yu** · `founders.id = bceeb043-ff94-4d3c-a4ad-107e9bc57ba4`
  - Evidence URL: `https://www.aikidotechnologies.com/about`
  - Created: `2026-11-29T17:20:07.554763+05:30` · last verified: `2026-11-29T20:13:17.293457+05:30` · row updated: `2026-11-29T20:13:39.188865+05:30`
  - Extraction method: `llm+heuristic+registry`
  - Public profile: `https://www.linkedin.com/in/bingbin-yu/`
  - Email: status `unavailable` · verified public `none` · general/unverified `info@aikidotechnologies.com`
  - Evidence excerpt:

    ```text
    f Executive Officer
     PhD University of California Berkeley. Go Bears. Former Head of R&D at Principle Power. Enjoys debugging OrcaFlex simulations. Likes running, swimming and enjoying the ocean.


     Bingbin Yu
     Chief Engineer, Platforms
     PhD University of Michigan. Go Blue. Former Head of Hydrodynamics Analysis at Principle Power. Enjoys running OrcaFlex simulations and ballasting operations. Likes listeni
    ```

- **Sam Kanner** · `founders.id = 617c0aeb-bccc-49ea-935f-0344a1d7516e`
  - Evidence URL: `https://www.aikidotechnologies.com/about`
  - Created: `2026-11-28T13:01:58.571366+05:30` · last verified: `2026-11-29T20:13:17.293457+05:30` · row updated: `2026-11-29T20:13:39.176809+05:30`
  - Extraction method: `llm+heuristic+registry`
  - Public profile: `https://www.linkedin.com/in/sam-kanner/`
  - Email: status `unavailable` · verified public `none` · general/unverified `info@aikidotechnologies.com`
  - Evidence excerpt:

    ```text
    derpin our society.
    we come to work every day thrilled to build technologies that enable a clean and abundant future.

    we need to deploy a lot. And we'll need LOTS of Help To Get There.

     Our team
     Sam Kanner
     Chief Executive Officer
     PhD University of California Berkeley. Go Bears. Former Head of R&D at Principle Power. Enjoys debugging OrcaFlex simulations. Likes running, swimming and enjoying the ocean
    ```

- **James Reeves** · `founders.id = 5df011fb-65cf-4b2d-86e7-894c88a1b100`
  - Evidence URL: `https://www.aikidotechnologies.com/about`
  - Created: `2026-11-29T17:24:15.018912+05:30` · last verified: `2026-11-29T20:13:17.293457+05:30` · row updated: `2026-11-29T20:13:39.201298+05:30`
  - Extraction method: `llm+heuristic+registry`
  - Public profile: `https://www.linkedin.com/in/james-o-reeves/`
  - Email: status `unavailable` · verified public `none` · general/unverified `info@aikidotechnologies.com`
  - Evidence excerpt:

    ```text
    of Michigan. Go Blue. Former Head of Hydrodynamics Analysis at Principle Power. Enjoys running OrcaFlex simulations and ballasting operations. Likes listening to music and dancing with her kids.


     James Reeves
     Chief Engineer, Wind Turbines
     Aerospace engineer by training. Recovering helicopter designer and stock car racer. Enjoys building OrcaFlex simulation models. Likes flying drones, playing his guitar
    ```

**Run 1 outcome:** created 0 (—), updated 3, removed 0 (—).

---

### 8. Airbyte

- **Startup ID:** `d52a0713-9af1-49ed-a7f4-a885953fbea2`
- **Discovery source:** `yc_directory`
- **Source row:** `4e0f4f8f-d4ad-40ba-89df-800325249b6b` · `yc_directory` · `https://www.ycombinator.com/companies/airbyte` · retrieved `2026-11-28T11:44:04.157606+05:30`
- **Source row:** `ce16270d-5f7d-40c7-8d79-badb9d62dad7` · `website` · `https://airbyte.com/` · retrieved `2026-11-28T11:57:50.516493+05:30`
- **Website:** `https://airbyte.com/`
- **Industry:** Data Integration
- **Founder discovery status:** `VERIFIED` · extraction method `llm` · checked at `2026-11-29T20:13:53.038338+05:30`
- **People identified:** 2 (2 founder-role, 0 leadership-role)
- **Pages fetched:** 6 OK / 18 failed in pass 1; 6 OK / 18 failed in pass 2
- **Pass 1 runtime:** 19933 ms · **Pass 2 runtime:** 18358 ms

**Fetched URLs and HTTP statuses (pass 1)**

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| OK | 200 | `homepage` | `https://airbyte.com` | https://airbyte.com |
| OK | 200 | `team` | `https://airbyte.com/company/talk-to-sales` | https://airbyte.com/company/talk-to-sales |
| OK | 200 | `team` | `https://airbyte.com/company/about-us` | https://airbyte.com/company/about-us |
| FAILED | 404 | `team` | `https://airbyte.com/about/leadership` | HTTP 404 for https://airbyte.com/about/leadership |
| FAILED | 404 | `team` | `https://airbyte.com/company/leadership` | HTTP 404 for https://airbyte.com/company/leadership |
| FAILED | 404 | `team` | `https://airbyte.com/leadership` | HTTP 404 for https://airbyte.com/leadership |
| FAILED | 404 | `team` | `https://airbyte.com/leadership-team` | HTTP 404 for https://airbyte.com/leadership-team |
| FAILED | 404 | `team` | `https://airbyte.com/team` | HTTP 404 for https://airbyte.com/team |
| FAILED | 404 | `team` | `https://airbyte.com/about/team` | HTTP 404 for https://airbyte.com/about/team |
| FAILED | 404 | `team` | `https://airbyte.com/company/team` | HTTP 404 for https://airbyte.com/company/team |
| FAILED | 404 | `team` | `https://airbyte.com/our-team` | HTTP 404 for https://airbyte.com/our-team |
| FAILED | 404 | `team` | `https://airbyte.com/people` | HTTP 404 for https://airbyte.com/people |
| FAILED | 404 | `team` | `https://airbyte.com/about/people` | HTTP 404 for https://airbyte.com/about/people |
| FAILED | 404 | `team` | `https://airbyte.com/about` | HTTP 404 for https://airbyte.com/about |
| FAILED | 404 | `team` | `https://airbyte.com/company` | HTTP 404 for https://airbyte.com/company |
| FAILED | 404 | `team` | `https://airbyte.com/company/about` | HTTP 404 for https://airbyte.com/company/about |
| OK | 200 | `team` | `https://airbyte.com/about-us` | https://airbyte.com/company/about-us |
| FAILED | 404 | `homepage` | `https://airbyte.com/management` | HTTP 404 for https://airbyte.com/management |
| FAILED | 404 | `team` | `https://airbyte.com/company/management` | HTTP 404 for https://airbyte.com/company/management |
| FAILED | 404 | `team` | `https://airbyte.com/founders` | HTTP 404 for https://airbyte.com/founders |
| FAILED | 404 | `contact` | `https://airbyte.com/contact` | HTTP 404 for https://airbyte.com/contact |
| FAILED | 404 | `contact` | `https://airbyte.com/contact-us` | HTTP 404 for https://airbyte.com/contact-us |
| OK | 200 | `homepage` | `https://airbyte.com/careers` | https://airbyte.com/company/careers |
| OK | 200 | `registry` | `https://www.ycombinator.com/companies/airbyte` | https://www.ycombinator.com/companies/airbyte |

**Recall diagnostics (pass 1)**

- LLM extracted: Michel Tricot, Jean Lafleur
- Deterministic/heuristic extracted: Michel Tricot, Jean Lafleur, Sean Carver, Mondor La Grange, Explore Connector Builder, Startup Jobs
- Registry (YC founder cards) extracted: Michel Tricot, Jean Lafleur
- Stored after classification: Michel Tricot, Jean Lafleur
- Rejected candidates: Sean Carver — byline names another company (PetDesk); Mondor La Grange — byline names another company (BI and Data Engineering); Explore Connector Builder — byline names another company (Data Engineering Manager, Peloton); Startup Jobs — designation looks like page copy

**Founder / leadership records (final state)**

| Name | Role class | Designation | Identity | Designation | Profile | Email | Contact status | Inserted in run 1? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Michel Tricot** | Founder | CEO and Co-Founder | `VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `CONTACT_FORM_AVAILABLE` | pre-existing |
| **Jean Lafleur** | Founder | COO and Co-Founder | `VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `CONTACT_FORM_AVAILABLE` | pre-existing |

**Database IDs, timestamps and evidence**

- **Michel Tricot** · `founders.id = 2c1938fc-c8e3-4ceb-8da9-2a13566fbb02`
  - Evidence URL: `https://airbyte.com/company/about-us`
  - Created: `2026-11-29T03:55:18.265849+05:30` · last verified: `2026-11-29T20:13:53.038338+05:30` · row updated: `2026-11-29T20:14:12.900564+05:30`
  - Extraction method: `llm+heuristic+registry`
  - Public profile: `https://www.ycombinator.com/founders/413863-michel-tricot`
  - Email: status `unavailable` · verified public `none` · general/unverified `security@airbyte.io`
  - Evidence excerpt:

    ```text
    d actionable to everyone, everywhere.
     We started with bringing data to humans. Now we're building the data and action layer for AI Agents.
     CHECK OUT OPEN ROLES JOIN THE COMMUNITY



    The Problem

     Michel Tricot spent seven years at LiveRamp building and scaling over 1,000 data connectors that moved hundreds of terabytes every day. The pattern was always the same: every company rebuilt the same integrations
    ```

- **Jean Lafleur** · `founders.id = e37a51c2-5042-4000-b835-2b0d69295ac3`
  - Evidence URL: `https://airbyte.com/company/about-us`
  - Created: `2026-11-29T03:55:18.277070+05:30` · last verified: `2026-11-29T20:13:53.038338+05:30` · row updated: `2026-11-29T20:14:12.960065+05:30`
  - Extraction method: `llm+heuristic+registry`
  - Public profile: `https://www.ycombinator.com/founders/407884-jean-lafleur`
  - Email: status `unavailable` · verified public `none` · general/unverified `security@airbyte.io`
  - Evidence excerpt:

    ```text
    lost the same engineering hours to the same solved problems. Data integration was the plumbing that every data team needed
    and nobody wanted to build.




     The Pivot

     In January 2020, Michel and Jean Lafleur joined Y Combinator's W20 batch as a "pre-idea" company: two founders with deep experience in a problem space, looking for the right product. Their first idea targeted marketing teams. Then COVID hit
    ```

**Run 1 outcome:** created 0 (—), updated 2, removed 0 (—).

---

### 9. AICE

- **Startup ID:** `88eed6e8-6b89-4dd6-905e-299d90329771`
- **Discovery source:** `yc_directory`
- **Source row:** `e534cd70-9fc7-4031-bc14-ace76944df3c` · `yc_directory` · `https://www.ycombinator.com/companies/aice` · retrieved `2026-11-28T11:44:04.164723+05:30`
- **Source row:** `ff830cc4-ac6f-4704-b78c-aeb509e3dd14` · `website` · `https://aicepower.com` · retrieved `2026-11-28T11:58:04.195677+05:30`
- **Website:** `https://aicepower.com`
- **Industry:** Defense
- **Founder discovery status:** `VERIFIED` · extraction method `llm` · checked at `2026-11-29T20:14:31.359219+05:30`
- **People identified:** 2 (2 founder-role, 0 leadership-role)
- **Pages fetched:** 5 OK / 18 failed in pass 1; 5 OK / 18 failed in pass 2
- **Pass 1 runtime:** 23960 ms · **Pass 2 runtime:** 21533 ms

**Fetched URLs and HTTP statuses (pass 1)**

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| OK | 200 | `homepage` | `https://aicepower.com` | https://aicepower.com |
| OK | 200 | `team` | `https://aicepower.com/company` | https://aicepower.com/company |
| OK | 200 | `homepage` | `https://aicepower.com/updates` | https://aicepower.com/updates |
| FAILED | 404 | `team` | `https://aicepower.com/about/leadership` | HTTP 404 for https://aicepower.com/about/leadership |
| FAILED | 404 | `team` | `https://aicepower.com/company/leadership` | HTTP 404 for https://aicepower.com/company/leadership |
| FAILED | 404 | `team` | `https://aicepower.com/leadership` | HTTP 404 for https://aicepower.com/leadership |
| FAILED | 404 | `team` | `https://aicepower.com/leadership-team` | HTTP 404 for https://aicepower.com/leadership-team |
| FAILED | 404 | `team` | `https://aicepower.com/team` | HTTP 404 for https://aicepower.com/team |
| FAILED | 404 | `team` | `https://aicepower.com/about/team` | HTTP 404 for https://aicepower.com/about/team |
| FAILED | 404 | `team` | `https://aicepower.com/company/team` | HTTP 404 for https://aicepower.com/company/team |
| FAILED | 404 | `team` | `https://aicepower.com/our-team` | HTTP 404 for https://aicepower.com/our-team |
| FAILED | 404 | `team` | `https://aicepower.com/people` | HTTP 404 for https://aicepower.com/people |
| FAILED | 404 | `team` | `https://aicepower.com/about/people` | HTTP 404 for https://aicepower.com/about/people |
| FAILED | 404 | `team` | `https://aicepower.com/about` | HTTP 404 for https://aicepower.com/about |
| FAILED | 404 | `team` | `https://aicepower.com/company/about` | HTTP 404 for https://aicepower.com/company/about |
| FAILED | 404 | `team` | `https://aicepower.com/about-us` | HTTP 404 for https://aicepower.com/about-us |
| FAILED | 404 | `homepage` | `https://aicepower.com/management` | HTTP 404 for https://aicepower.com/management |
| FAILED | 404 | `team` | `https://aicepower.com/company/management` | HTTP 404 for https://aicepower.com/company/management |
| FAILED | 404 | `team` | `https://aicepower.com/founders` | HTTP 404 for https://aicepower.com/founders |
| FAILED | 404 | `contact` | `https://aicepower.com/contact` | HTTP 404 for https://aicepower.com/contact |
| FAILED | 404 | `contact` | `https://aicepower.com/contact-us` | HTTP 404 for https://aicepower.com/contact-us |
| OK | 200 | `homepage` | `https://aicepower.com/careers` | https://aicepower.com/careers |
| OK | 200 | `registry` | `https://www.ycombinator.com/companies/aice` | https://www.ycombinator.com/companies/aice |

**Recall diagnostics (pass 1)**

- LLM extracted: Grégoire Chomette, Rémi Bouteiller, Nicolas Dessaigne
- Deterministic/heuristic extracted: Grégoire Chomette, Rémi Bouteiller, Startup Jobs
- Registry (YC founder cards) extracted: Gregoire Chomette, Rémi Bouteiller
- Stored after classification: Grégoire Chomette, Rémi Bouteiller
- Rejected candidates: Nicolas Dessaigne — designation is not a leadership role; Startup Jobs — designation looks like page copy

**Founder / leadership records (final state)**

| Name | Role class | Designation | Identity | Designation | Profile | Email | Contact status | Inserted in run 1? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Rémi Bouteiller** | Founder | Co-founder & CTO | `VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `UNVERIFIED_EMAIL` | pre-existing |
| **Grégoire Chomette** | Founder | Co-founder & CEO | `VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `UNVERIFIED_EMAIL` | pre-existing |

**Database IDs, timestamps and evidence**

- **Rémi Bouteiller** · `founders.id = 40dfccd8-c156-4c94-88fe-3fbc8733a0df`
  - Evidence URL: `https://aicepower.com`
  - Created: `2026-11-28T11:58:20.446173+05:30` · last verified: `2026-11-29T20:14:31.359219+05:30` · row updated: `2026-11-29T20:14:55.308285+05:30`
  - Extraction method: `llm+heuristic+registry`
  - Public profile: `https://www.ycombinator.com/founders/2324173-rémi-bouteiller`
  - Email: status `unavailable` · verified public `none` · general/unverified `contact@aicepower.com`
  - Evidence excerpt:

    ```text
    ng.



     04 The company
     Technical founders. One system.
     AICE combines defense simulation, embedded systems, autonomy, and hardware industrialization in one founding team.


     Grégoire Chomette and Rémi Bouteiller · AICE co-founders Co-founder & CEO
     Grégoire Chomette
     MIT aerospace engineer. Built military drone simulation systems and worked with NASA's Planetary Defense group.

     Co-founder & CTO
     Rémi Boutei
    ```

- **Grégoire Chomette** · `founders.id = 1a530bb9-3e02-4c5d-9f80-b10eecd1a862`
  - Evidence URL: `https://aicepower.com`
  - Created: `2026-11-28T11:58:20.442904+05:30` · last verified: `2026-11-29T20:14:31.359219+05:30` · row updated: `2026-11-29T20:14:55.276913+05:30`
  - Extraction method: `llm+heuristic+registry`
  - Public profile: `https://www.ycombinator.com/founders/3424825-gregoire-chomette`
  - Email: status `unavailable` · verified public `none` · general/unverified `contact@aicepower.com`
  - Evidence excerpt:

    ```text
    and hardware engineering.



     04 The company
     Technical founders. One system.
     AICE combines defense simulation, embedded systems, autonomy, and hardware industrialization in one founding team.


     Grégoire Chomette and Rémi Bouteiller · AICE co-founders Co-founder & CEO
     Grégoire Chomette
     MIT aerospace engineer. Built military drone simulation systems and worked with NASA's Planetary Defense group.

     Co-founde
    ```

**Run 1 outcome:** created 0 (—), updated 2, removed 0 (—).

---

### 10. Outschool

- **Startup ID:** `80ed0af0-f225-4bdb-84b4-9b15b615c1fa`
- **Discovery source:** `yc_directory`
- **Source row:** `d08895c0-09e3-4a7d-8acf-cfb011134902` · `yc_directory` · `https://www.ycombinator.com/companies/outschool` · retrieved `2026-11-29T02:02:42.307441+05:30`
- **Website:** `http://outschool.com`
- **Industry:** Education
- **Founder discovery status:** `VERIFIED` · extraction method `llm` · checked at `2026-11-29T20:15:16.875548+05:30`
- **People identified:** 2 (1 founder-role, 1 leadership-role)
- **Pages fetched:** 23 OK / 0 failed in pass 1; 23 OK / 0 failed in pass 2
- **Pass 1 runtime:** 26694 ms · **Pass 2 runtime:** 23347 ms

**Fetched URLs and HTTP statuses (pass 1)**

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| OK | 200 | `homepage` | `http://outschool.com` | https://outschool.com/ |
| OK | 200 | `team` | `http://outschool.com/about/leadership` | https://outschool.com/about/leadership |
| OK | 200 | `team` | `http://outschool.com/company/leadership` | https://outschool.com/company/leadership |
| OK | 200 | `team` | `http://outschool.com/leadership` | https://outschool.com/teachership |
| OK | 200 | `team` | `http://outschool.com/leadership-team` | https://outschool.com/teachership-team |
| OK | 200 | `team` | `http://outschool.com/team` | https://outschool.com/team |
| OK | 200 | `team` | `http://outschool.com/about/team` | https://outschool.com/about/team |
| OK | 200 | `team` | `http://outschool.com/company/team` | https://outschool.com/company/team |
| OK | 200 | `team` | `http://outschool.com/our-team` | https://outschool.com/our-team |
| OK | 200 | `team` | `http://outschool.com/people` | https://outschool.com/people |
| OK | 200 | `team` | `http://outschool.com/about/people` | https://outschool.com/about/people |
| OK | 200 | `team` | `http://outschool.com/about` | https://outschool.com/about |
| OK | 200 | `team` | `http://outschool.com/company` | https://outschool.com/company |
| OK | 200 | `team` | `http://outschool.com/company/about` | https://outschool.com/company/about |
| OK | 200 | `team` | `http://outschool.com/about-us` | https://outschool.com/about-us |
| OK | 200 | `homepage` | `http://outschool.com/management` | https://outschool.com/management |
| OK | 200 | `team` | `http://outschool.com/company/management` | https://outschool.com/company/management |
| OK | 200 | `team` | `http://outschool.com/founders` | https://outschool.com/founders |
| OK | 200 | `contact` | `http://outschool.com/contact` | https://outschool.com/contact |
| OK | 200 | `contact` | `http://outschool.com/contact-us` | https://outschool.com/contact-us |
| OK | 200 | `homepage` | `http://outschool.com/careers` | https://outschool.com/careers |
| OK | 200 | `registry` | `https://www.ycombinator.com/companies/outschool` | https://www.ycombinator.com/companies/outschool |

**Recall diagnostics (pass 1)**

- LLM extracted: Brian Co
- Deterministic/heuristic extracted: Startup Jobs
- Registry (YC founder cards) extracted: Nicholas Grandy
- Stored after classification: Brian Co, Nicholas Grandy
- Rejected candidates: Startup Jobs — designation looks like page copy

**Founder / leadership records (final state)**

| Name | Role class | Designation | Identity | Designation | Profile | Email | Contact status | Inserted in run 1? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Brian Co** | Leadership | CEO | `VERIFIED` | `VERIFIED` | `NOT_FOUND` | `unavailable` | `CONTACT_NOT_FOUND` | pre-existing |
| **Nicholas Grandy** | Founder | Founder | `PARTIALLY_VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `PROFILE_ONLY` | pre-existing |

**Database IDs, timestamps and evidence**

- **Brian Co** · `founders.id = e05882d5-ef40-4847-a32c-5e95c98a6ad5`
  - Evidence URL: `https://outschool.com/careers`
  - Created: `2026-11-29T03:55:57.221537+05:30` · last verified: `2026-11-29T20:15:16.875548+05:30` · row updated: `2026-11-29T20:15:43.507810+05:30`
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
     Browse C
    ```

- **Nicholas Grandy** · `founders.id = 5663d2b1-a717-4893-ac77-c016a2deb4e8`
  - Evidence URL: `https://www.ycombinator.com/companies/outschool`
  - Created: `2026-11-29T17:47:09.926469+05:30` · last verified: `2026-11-29T20:15:16.875548+05:30` · row updated: `2026-11-29T20:15:43.568128+05:30`
  - Extraction method: `registry`
  - Public profile: `https://www.ycombinator.com/founders/35502-nicholas-grandy`
  - Email: status `unavailable` · verified public `none` · general/unverified `none`
  - Evidence excerpt:

    ```text
    ? If you truly succeed, what will be different about the world?


     Outschool

     Founded: 2015
     Batch: Winter 2016
     Team Size: 107
     Status:
    Active
     Location: San Francisco





     Founders

     Nicholas Grandy Founder


     Nicholas Grandy Founder

     Footer
     Y Combinator Make something people want.

     Programs
     YC Program
     Startup School
     Work at a Startup
     Co-Founder Matching

     Resources
     Startup Directo
    ```

**Run 1 outcome:** created 0 (—), updated 2, removed 0 (—).

---

### 11. Airthium

- **Startup ID:** `6225992a-808b-449d-a78a-99b7e15d2ee6`
- **Discovery source:** `yc_directory`
- **Source row:** `d7cc6c85-14cf-4dee-8873-e969d05042af` · `yc_directory` · `https://www.ycombinator.com/companies/airthium` · retrieved `2026-11-28T11:44:04.177429+05:30`
- **Source row:** `4c94a39d-c374-4943-a997-17008c833f2c` · `website` · `https://airthium.com/` · retrieved `2026-11-28T13:09:13.915313+05:30`
- **Website:** `http://www.airthium.com`
- **Industry:** Energy
- **Founder discovery status:** `VERIFIED` · extraction method `llm` · checked at `2026-11-29T20:16:06.937226+05:30`
- **People identified:** 2 (2 founder-role, 0 leadership-role)
- **Pages fetched:** 4 OK / 20 failed in pass 1; 4 OK / 20 failed in pass 2
- **Pass 1 runtime:** 22314 ms · **Pass 2 runtime:** 10470 ms

**Fetched URLs and HTTP statuses (pass 1)**

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| OK | 200 | `homepage` | `http://www.airthium.com` | https://airthium.com/ |
| OK | 200 | `team` | `https://airthium.com/#team` | https://airthium.com/#team |
| FAILED | 404 | `team` | `http://www.airthium.com/about/leadership` | HTTP 404 for http://www.airthium.com/about/leadership |
| FAILED | 404 | `team` | `http://www.airthium.com/company/leadership` | HTTP 404 for http://www.airthium.com/company/leadership |
| FAILED | 404 | `team` | `http://www.airthium.com/leadership` | HTTP 404 for http://www.airthium.com/leadership |
| FAILED | 404 | `team` | `http://www.airthium.com/leadership-team` | HTTP 404 for http://www.airthium.com/leadership-team |
| FAILED | 404 | `team` | `http://www.airthium.com/team` | HTTP 404 for http://www.airthium.com/team |
| FAILED | 404 | `team` | `http://www.airthium.com/about/team` | HTTP 404 for http://www.airthium.com/about/team |
| FAILED | 404 | `team` | `http://www.airthium.com/company/team` | HTTP 404 for http://www.airthium.com/company/team |
| FAILED | 404 | `team` | `http://www.airthium.com/our-team` | HTTP 404 for http://www.airthium.com/our-team |
| FAILED | 404 | `team` | `http://www.airthium.com/people` | HTTP 404 for http://www.airthium.com/people |
| FAILED | 404 | `team` | `http://www.airthium.com/about/people` | HTTP 404 for http://www.airthium.com/about/people |
| FAILED | 404 | `team` | `http://www.airthium.com/about` | HTTP 404 for http://www.airthium.com/about |
| FAILED | 404 | `team` | `http://www.airthium.com/company` | HTTP 404 for http://www.airthium.com/company |
| FAILED | 404 | `team` | `http://www.airthium.com/company/about` | HTTP 404 for http://www.airthium.com/company/about |
| FAILED | 404 | `team` | `http://www.airthium.com/about-us` | HTTP 404 for http://www.airthium.com/about-us |
| FAILED | 404 | `homepage` | `http://www.airthium.com/management` | HTTP 404 for http://www.airthium.com/management |
| FAILED | 404 | `team` | `http://www.airthium.com/company/management` | HTTP 404 for http://www.airthium.com/company/management |
| FAILED | 404 | `team` | `http://www.airthium.com/founders` | HTTP 404 for http://www.airthium.com/founders |
| FAILED | 404 | `contact` | `http://www.airthium.com/contact` | HTTP 404 for http://www.airthium.com/contact |
| FAILED | 404 | `contact` | `http://www.airthium.com/contact-us` | HTTP 404 for http://www.airthium.com/contact-us |
| FAILED | 404 | `homepage` | `http://www.airthium.com/careers` | HTTP 404 for http://www.airthium.com/careers |
| OK | 200 | `registry` | `https://www.ycombinator.com/companies/airthium` | https://www.ycombinator.com/companies/airthium |

**Recall diagnostics (pass 1)**

- LLM extracted: Andreï KLOCHKO, Franck LAHAYE, Laurent Carlier, Jonathan Howes, Philippe Kavafyan, John O'Donnell, Jérôme Pecresse, Cédric Robert
- Deterministic/heuristic extracted: Andreï KLOCHKO, Franck LAHAYE, Laurent Carlier, Jonathan Howes, Philippe Kavafyan, John O'Donnell, Jérôme Pecresse, Cédric Robert, Andreï KLOCHKO, Franck LAHAYE, Laurent Carlier, Jonathan Howes, Philippe Kavafyan, John O'Donnell, Jérôme Pecresse, Cédric Robert, Startup Jobs
- Registry (YC founder cards) extracted: Andrei Klochko, Franck Lahaye
- Stored after classification: Andreï KLOCHKO, Franck LAHAYE
- Rejected candidates: Laurent Carlier — byline names another company (LCI Group); Jonathan Howes — byline names another company (Isentropic Ltd.); Philippe Kavafyan — byline names another company (Aker Offshore Wind); John O'Donnell — byline names another company (Rondo); Jérôme Pecresse — byline names another company (Rio Tinto Aluminium); Cédric Robert — byline names another company (PF Invest); Startup Jobs — designation looks like page copy

**Founder / leadership records (final state)**

| Name | Role class | Designation | Identity | Designation | Profile | Email | Contact status | Inserted in run 1? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Andreï KLOCHKO** | Founder | CEO / CSO, Co-founder | `VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `UNVERIFIED_EMAIL` | pre-existing |
| **Franck LAHAYE** | Founder | COO, Co-founder | `VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `UNVERIFIED_EMAIL` | pre-existing |

**Database IDs, timestamps and evidence**

- **Andreï KLOCHKO** · `founders.id = d5a76fe1-9ab9-49cf-acfe-6de9967eb35d`
  - Evidence URL: `https://airthium.com/#team`
  - Created: `2026-11-29T17:47:57.472011+05:30` · last verified: `2026-11-29T20:16:06.937226+05:30` · row updated: `2026-11-29T20:16:29.202549+05:30`
  - Extraction method: `llm+heuristic+registry`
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

- **Franck LAHAYE** · `founders.id = fbf0a287-82c3-4eb8-8b9c-fddeed6deaa1`
  - Evidence URL: `https://airthium.com/#team`
  - Created: `2026-11-29T17:47:57.494473+05:30` · last verified: `2026-11-29T20:16:06.937226+05:30` · row updated: `2026-11-29T20:16:29.239659+05:30`
  - Extraction method: `llm+heuristic+registry`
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

**Run 1 outcome:** created 0 (—), updated 2, removed 0 (—).

---

### 12. FutureAdvisor

- **Startup ID:** `cdd6fdbe-e204-460d-a6c5-8309c446f84d`
- **Discovery source:** `yc_directory`
- **Source row:** `784af4cc-d7e3-495f-9754-20968765b27d` · `yc_directory` · `https://www.ycombinator.com/companies/futureadvisor` · retrieved `2026-11-29T02:02:42.266801+05:30`
- **Website:** `http://futureadvisor.com`
- **Industry:** Fintech
- **Founder discovery status:** `PARTIALLY_VERIFIED` · extraction method `llm` · checked at `2026-11-29T20:16:39.750049+05:30`
- **People identified:** 1 (1 founder-role, 0 leadership-role)
- **Pages fetched:** 1 OK / 22 failed in pass 1; 1 OK / 22 failed in pass 2
- **Pass 1 runtime:** 5971 ms · **Pass 2 runtime:** 7292 ms

**Fetched URLs and HTTP statuses (pass 1)**

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| FAILED | — | `homepage` | `http://futureadvisor.com` | [Errno 11001] getaddrinfo failed |
| FAILED | — | `team` | `http://futureadvisor.com/about/leadership` | [Errno 11001] getaddrinfo failed |
| FAILED | — | `team` | `http://futureadvisor.com/company/leadership` | [Errno 11001] getaddrinfo failed |
| FAILED | — | `team` | `http://futureadvisor.com/leadership` | [Errno 11001] getaddrinfo failed |
| FAILED | — | `team` | `http://futureadvisor.com/leadership-team` | [Errno 11001] getaddrinfo failed |
| FAILED | — | `team` | `http://futureadvisor.com/team` | [Errno 11001] getaddrinfo failed |
| FAILED | — | `team` | `http://futureadvisor.com/about/team` | [Errno 11001] getaddrinfo failed |
| FAILED | — | `team` | `http://futureadvisor.com/company/team` | [Errno 11001] getaddrinfo failed |
| FAILED | — | `team` | `http://futureadvisor.com/our-team` | [Errno 11001] getaddrinfo failed |
| FAILED | — | `team` | `http://futureadvisor.com/people` | [Errno 11001] getaddrinfo failed |
| FAILED | — | `team` | `http://futureadvisor.com/about/people` | [Errno 11001] getaddrinfo failed |
| FAILED | — | `team` | `http://futureadvisor.com/about` | [Errno 11001] getaddrinfo failed |
| FAILED | — | `team` | `http://futureadvisor.com/company` | [Errno 11001] getaddrinfo failed |
| FAILED | — | `team` | `http://futureadvisor.com/company/about` | [Errno 11001] getaddrinfo failed |
| FAILED | — | `team` | `http://futureadvisor.com/about-us` | [Errno 11001] getaddrinfo failed |
| FAILED | — | `homepage` | `http://futureadvisor.com/management` | [Errno 11001] getaddrinfo failed |
| FAILED | — | `team` | `http://futureadvisor.com/company/management` | [Errno 11001] getaddrinfo failed |
| FAILED | — | `team` | `http://futureadvisor.com/founders` | [Errno 11001] getaddrinfo failed |
| FAILED | — | `contact` | `http://futureadvisor.com/contact` | [Errno 11001] getaddrinfo failed |
| FAILED | — | `contact` | `http://futureadvisor.com/contact-us` | [Errno 11001] getaddrinfo failed |
| FAILED | — | `homepage` | `http://futureadvisor.com/careers` | [Errno 11001] getaddrinfo failed |
| OK | 200 | `registry` | `https://www.ycombinator.com/companies/futureadvisor` | https://www.ycombinator.com/companies/futureadvisor |

**Recall diagnostics (pass 1)**

- LLM extracted: Bo Lu
- Deterministic/heuristic extracted: Startup Jobs
- Registry (YC founder cards) extracted: Bo Lu
- Stored after classification: Bo Lu
- Rejected candidates: Startup Jobs — designation looks like page copy

**Founder / leadership records (final state)**

| Name | Role class | Designation | Identity | Designation | Profile | Email | Contact status | Inserted in run 1? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Bo Lu** | Founder | Founder/CEO | `PARTIALLY_VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `PROFILE_ONLY` | pre-existing |

**Database IDs, timestamps and evidence**

- **Bo Lu** · `founders.id = 14bfc27f-ec29-4771-8c15-f8ff5f2d69e2`
  - Evidence URL: `https://www.ycombinator.com/companies/futureadvisor`
  - Created: `2026-11-29T03:56:31.280369+05:30` · last verified: `2026-11-29T20:16:39.750049+05:30` · row updated: `2026-11-29T20:16:45.709399+05:30`
  - Extraction method: `llm+registry`
  - Public profile: `https://www.ycombinator.com/founders/21015-bo-lu`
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

**Run 1 outcome:** created 0 (—), updated 1, removed 0 (—).

---

### 13. TetraScience

- **Startup ID:** `7fc5936f-ffc6-4c10-92a4-e40a814e7dd8`
- **Discovery source:** `yc_directory`
- **Source row:** `978cf3a3-7cb2-477b-82a5-cafd19644df3` · `yc_directory` · `https://www.ycombinator.com/companies/tetrascience` · retrieved `2026-11-29T02:02:42.391292+05:30`
- **Website:** `https://www.tetrascience.com`
- **Industry:** Healthcare
- **Founder discovery status:** `VERIFIED` · extraction method `llm` · checked at `2026-11-29T20:16:53.038236+05:30`
- **People identified:** 7 (2 founder-role, 5 leadership-role)
- **Pages fetched:** 7 OK / 16 failed in pass 1; 7 OK / 16 failed in pass 2
- **Pass 1 runtime:** 18508 ms · **Pass 2 runtime:** 10675 ms

**Fetched URLs and HTTP statuses (pass 1)**

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| OK | 200 | `homepage` | `https://www.tetrascience.com` | https://www.tetrascience.com |
| OK | 200 | `team` | `https://www.tetrascience.com/company/events` | https://www.tetrascience.com/company/events |
| OK | 200 | `contact` | `https://www.tetrascience.com/contact-us` | https://www.tetrascience.com/contact-us |
| OK | 200 | `team` | `https://www.tetrascience.com/company/about` | https://www.tetrascience.com/company/about |
| FAILED | 404 | `team` | `https://www.tetrascience.com/about/leadership` | HTTP 404 for https://www.tetrascience.com/about/leadership |
| FAILED | 404 | `team` | `https://www.tetrascience.com/company/leadership` | HTTP 404 for https://www.tetrascience.com/company/leadership |
| FAILED | 404 | `team` | `https://www.tetrascience.com/leadership` | HTTP 404 for https://www.tetrascience.com/leadership |
| FAILED | 404 | `team` | `https://www.tetrascience.com/leadership-team` | HTTP 404 for https://www.tetrascience.com/leadership-team |
| FAILED | 404 | `team` | `https://www.tetrascience.com/team` | HTTP 404 for https://www.tetrascience.com/team |
| FAILED | 404 | `team` | `https://www.tetrascience.com/about/team` | HTTP 404 for https://www.tetrascience.com/about/team |
| FAILED | 404 | `team` | `https://www.tetrascience.com/company/team` | HTTP 404 for https://www.tetrascience.com/company/team |
| FAILED | 404 | `team` | `https://www.tetrascience.com/our-team` | HTTP 404 for https://www.tetrascience.com/our-team |
| FAILED | 404 | `team` | `https://www.tetrascience.com/people` | HTTP 404 for https://www.tetrascience.com/people |
| FAILED | 404 | `team` | `https://www.tetrascience.com/about/people` | HTTP 404 for https://www.tetrascience.com/about/people |
| OK | 200 | `team` | `https://www.tetrascience.com/about` | https://www.tetrascience.com/company/about |
| FAILED | 404 | `team` | `https://www.tetrascience.com/company` | HTTP 404 for https://www.tetrascience.com/company |
| FAILED | 404 | `team` | `https://www.tetrascience.com/about-us` | HTTP 404 for https://www.tetrascience.com/about-us |
| FAILED | 404 | `homepage` | `https://www.tetrascience.com/management` | HTTP 404 for https://www.tetrascience.com/management |
| FAILED | 404 | `team` | `https://www.tetrascience.com/company/management` | HTTP 404 for https://www.tetrascience.com/company/management |
| FAILED | 404 | `team` | `https://www.tetrascience.com/founders` | HTTP 404 for https://www.tetrascience.com/founders |
| FAILED | 404 | `contact` | `https://www.tetrascience.com/contact` | HTTP 404 for https://www.tetrascience.com/contact |
| OK | 200 | `homepage` | `https://www.tetrascience.com/careers` | https://apply.workable.com/tetrascience/ |
| OK | 200 | `registry` | `https://www.ycombinator.com/companies/tetrascience` | https://www.ycombinator.com/companies/tetrascience |

**Recall diagnostics (pass 1)**

- LLM extracted: Ken Fountain
- Deterministic/heuristic extracted: Patrick Grady, Siping Wang, James Orsillo, Ellen DiPasquale, Matt Studney, Naveen Kondapalli, Jim Villa, Nicole Glazer, Startup Jobs
- Registry (YC founder cards) extracted: Siping Wang
- Stored after classification: Ken Fountain, Patrick Grady, Siping Wang, James Orsillo, Ellen DiPasquale, Matt Studney, Naveen Kondapalli
- Rejected candidates: Jim Villa — byline names another company (Research Strategy & Operations); Nicole Glazer — byline names another company (Digital and Technology); Startup Jobs — designation looks like page copy

**Founder / leadership records (final state)**

| Name | Role class | Designation | Identity | Designation | Profile | Email | Contact status | Inserted in run 1? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **James Orsillo** | Leadership | Chief Financial Officer | `PARTIALLY_VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `CONTACT_FORM_AVAILABLE` | pre-existing |
| **Matt Studney** | Leadership | Chief Customer Officer | `PARTIALLY_VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `CONTACT_FORM_AVAILABLE` | pre-existing |
| **Patrick Grady** | Founder | Founder, Chairman, and CEO | `VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `CONTACT_FORM_AVAILABLE` | pre-existing |
| **Naveen Kondapalli** | Leadership | Chief Development Officer | `PARTIALLY_VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `CONTACT_FORM_AVAILABLE` | pre-existing |
| **Siping Wang** | Founder | Founder and Field CTO | `VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `CONTACT_FORM_AVAILABLE` | pre-existing |
| **Ken Fountain** | Leadership | vice president, scientific applications | `PARTIALLY_VERIFIED` | `VERIFIED` | `NOT_FOUND` | `unavailable` | `CONTACT_FORM_AVAILABLE` | pre-existing |
| **Ellen DiPasquale** | Leadership | Chief Human Resources Officer | `PARTIALLY_VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `CONTACT_FORM_AVAILABLE` | pre-existing |

**Database IDs, timestamps and evidence**

- **James Orsillo** · `founders.id = 9297d4df-0df5-4652-8413-fe33c0c58baf`
  - Evidence URL: `https://www.tetrascience.com/company/about`
  - Created: `2026-11-29T17:17:15.672659+05:30` · last verified: `2026-11-29T20:16:53.038236+05:30` · row updated: `2026-11-29T20:17:11.363926+05:30`
  - Extraction method: `heuristic`
  - Public profile: `https://www.linkedin.com/in/jamesorsillo/`
  - Email: status `unavailable` · verified public `none` · general/unverified `none`
  - Evidence excerpt:

    ```text
    ne intellectual horsepower with curiosity and humility to keep learning and evolving.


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
     Chief Customer Officer


     Simon Meffan-Main
     General Manager


     Naveen Kondapalli
     Chief Development O
    ```

- **Matt Studney** · `founders.id = bb393592-d34c-4f6b-b8e9-74df75065e31`
  - Evidence URL: `https://www.tetrascience.com/company/about`
  - Created: `2026-11-29T17:17:15.515824+05:30` · last verified: `2026-11-29T20:16:53.038236+05:30` · row updated: `2026-11-29T20:17:11.478120+05:30`
  - Extraction method: `heuristic`
  - Public profile: `https://www.linkedin.com/in/matt-studney-3595914/`
  - Email: status `unavailable` · verified public `none` · general/unverified `none`
  - Evidence excerpt:

    ```text
    rship




     Patrick Grady
     Founder, Chairman, and CEO


     Siping “Spin” Wang
     Founder and Field CTO


     James Orsillo
     Chief Financial Officer


     Ellen DiPasquale
     Chief Human Resources Officer


     Matt Studney
     Chief Customer Officer


     Simon Meffan-Main
     General Manager


     Naveen Kondapalli
     Chief Development Officer


     Alan Millar
     VP, Tetra Partner Network


     Ken Fountain
     VP, Scientific Application
    ```

- **Patrick Grady** · `founders.id = 981d1067-41e5-461b-aa89-b7ea81721e7b`
  - Evidence URL: `https://www.tetrascience.com/company/about`
  - Created: `2026-11-29T17:17:15.611249+05:30` · last verified: `2026-11-29T20:16:53.038236+05:30` · row updated: `2026-11-29T20:17:11.186587+05:30`
  - Extraction method: `heuristic`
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

- **Naveen Kondapalli** · `founders.id = 585a35fe-6abd-4531-8f53-fd2b903337db`
  - Evidence URL: `https://www.tetrascience.com/company/about`
  - Created: `2026-11-29T17:17:15.735878+05:30` · last verified: `2026-11-29T20:16:53.038236+05:30` · row updated: `2026-11-29T20:17:11.534229+05:30`
  - Extraction method: `heuristic`
  - Public profile: `https://www.linkedin.com/in/naveenkondapalli/`
  - Email: status `unavailable` · verified public `none` · general/unverified `none`
  - Evidence excerpt:

    ```text
    ounder and Field CTO


     James Orsillo
     Chief Financial Officer


     Ellen DiPasquale
     Chief Human Resources Officer


     Matt Studney
     Chief Customer Officer


     Simon Meffan-Main
     General Manager


     Naveen Kondapalli
     Chief Development Officer


     Alan Millar
     VP, Tetra Partner Network


     Ken Fountain
     VP, Scientific Applications


     Our investors







     Join our team

     The success or failure of our missio
    ```

- **Siping Wang** · `founders.id = 48e73504-7a93-44bd-b6a5-55b7225de505`
  - Evidence URL: `https://www.tetrascience.com/company/about`
  - Created: `2026-11-29T17:17:15.642439+05:30` · last verified: `2026-11-29T20:16:53.038236+05:30` · row updated: `2026-11-29T20:17:11.308396+05:30`
  - Extraction method: `heuristic+registry`
  - Public profile: `https://www.linkedin.com/in/siping-wang-205a3247/`
  - Email: status `unavailable` · verified public `none` · general/unverified `none`
  - Evidence excerpt:

    ```text
    that enable significant achievements. We combine intellectual horsepower with curiosity and humility to keep learning and evolving.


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
     Chief Customer Officer


     Simon Meffan-Main
     General Ma
    ```

- **Ken Fountain** · `founders.id = c7928558-b958-4f2b-889f-959990505154`
  - Evidence URL: `https://www.tetrascience.com/company/events`
  - Created: `2026-11-29T18:53:12.375072+05:30` · last verified: `2026-11-29T20:16:53.038236+05:30` · row updated: `2026-11-29T20:17:11.131451+05:30`
  - Extraction method: `llm`
  - Public profile: none (`NOT_FOUND`)
  - Email: status `unavailable` · verified public `none` · general/unverified `none`
  - Evidence excerpt:

    ```text
    For a few highlights from the webinar, read this Q&A blog post with industry experts and webinar participants Prof. Dr. Christoph Herwig, senior scientific advisor, Körber Business Area Pharma, and Ken Fountain, vice president, scientific applications, at TetraScience.

     bioprocess-purification-development
     scientific-it, science, quality-and-regulatory
     data-replatforming, data-replatforming, data-engineer
    ```

- **Ellen DiPasquale** · `founders.id = bc55a0fb-2848-47a7-a097-69103ceb47af`
  - Evidence URL: `https://www.tetrascience.com/company/about`
  - Created: `2026-11-29T17:17:15.703949+05:30` · last verified: `2026-11-29T20:16:53.038236+05:30` · row updated: `2026-11-29T20:17:11.423649+05:30`
  - Extraction method: `heuristic`
  - Public profile: `https://www.linkedin.com/in/ellen-dipasquale-j-d-29b850/`
  - Email: status `unavailable` · verified public `none` · general/unverified `none`
  - Evidence excerpt:

    ```text
    nd humility to keep learning and evolving.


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
     Chief Customer Officer


     Simon Meffan-Main
     General Manager


     Naveen Kondapalli
     Chief Development Officer


     Alan Millar
     VP, Tetra Partner Netw
    ```

**Run 1 outcome:** created 0 (—), updated 7, removed 0 (—).

---

### 14. Oklo

- **Startup ID:** `9dfa80d3-00bb-431b-aa80-85c6fb29ab4d`
- **Discovery source:** `yc_directory`
- **Source row:** `c828eadd-1a37-4c59-ac8e-d0abdfc1c6c5` · `yc_directory` · `https://www.ycombinator.com/companies/oklo` · retrieved `2026-11-29T02:02:42.152655+05:30`
- **Website:** `http://oklo.com`
- **Industry:** Industrials
- **Founder discovery status:** `VERIFIED` · extraction method `llm` · checked at `2026-11-29T20:17:22.243526+05:30`
- **People identified:** 6 (3 founder-role, 3 leadership-role)
- **Pages fetched:** 11 OK / 15 failed in pass 1; 11 OK / 15 failed in pass 2
- **Pass 1 runtime:** 31463 ms · **Pass 2 runtime:** 27744 ms

**Fetched URLs and HTTP statuses (pass 1)**

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| OK | 200 | `homepage` | `http://oklo.com` | https://oklo.com/ |
| OK | 200 | `team` | `https://oklo.com/about` | https://oklo.com/about |
| OK | 200 | `team` | `https://oklo.com/about/company-overview` | https://oklo.com/about/company-overview |
| OK | 200 | `team` | `https://oklo.com/about/leadership` | https://oklo.com/about/leadership |
| OK | 200 | `team` | `http://oklo.com/about/leadership` | https://oklo.com/about/leadership |
| FAILED | 404 | `team` | `http://oklo.com/company/leadership` | HTTP 404 for http://oklo.com/company/leadership |
| OK | 200 | `team` | `http://oklo.com/leadership` | https://oklo.com/about/leadership |
| FAILED | 404 | `team` | `http://oklo.com/leadership-team` | HTTP 404 for http://oklo.com/leadership-team |
| FAILED | 404 | `team` | `http://oklo.com/team` | HTTP 404 for http://oklo.com/team |
| FAILED | 404 | `team` | `http://oklo.com/about/team` | HTTP 404 for http://oklo.com/about/team |
| FAILED | 404 | `team` | `http://oklo.com/company/team` | HTTP 404 for http://oklo.com/company/team |
| FAILED | 404 | `team` | `http://oklo.com/our-team` | HTTP 404 for http://oklo.com/our-team |
| FAILED | 404 | `team` | `http://oklo.com/people` | HTTP 404 for http://oklo.com/people |
| FAILED | 404 | `team` | `http://oklo.com/about/people` | HTTP 404 for http://oklo.com/about/people |
| OK | 200 | `team` | `http://oklo.com/about` | https://oklo.com/about |
| FAILED | 404 | `team` | `http://oklo.com/company` | HTTP 404 for http://oklo.com/company |
| FAILED | 404 | `team` | `http://oklo.com/company/about` | HTTP 404 for http://oklo.com/company/about |
| FAILED | 404 | `team` | `http://oklo.com/about-us` | HTTP 404 for http://oklo.com/about-us |
| FAILED | 404 | `homepage` | `http://oklo.com/management` | HTTP 404 for http://oklo.com/management |
| FAILED | 404 | `team` | `http://oklo.com/company/management` | HTTP 404 for http://oklo.com/company/management |
| FAILED | 404 | `team` | `http://oklo.com/founders` | HTTP 404 for http://oklo.com/founders |
| OK | 200 | `contact` | `http://oklo.com/contact` | https://oklo.com/about |
| FAILED | 404 | `contact` | `http://oklo.com/contact-us` | HTTP 404 for http://oklo.com/contact-us |
| OK | 200 | `homepage` | `http://oklo.com/careers` | https://oklo.com/about/careers |
| OK | 200 | `registry` | `https://www.ycombinator.com/companies/oklo` | https://www.ycombinator.com/companies/oklo |

**Recall diagnostics (pass 1)**

- LLM extracted: Jacob DeWitte, Caroline DeWitte, R. Craig Bealmear, Alexandra Renner, Bill Goodwin, John Hanson, Vivek Narayanadas, Erik Lassen, Michael Dixon, David A. Christian, Lieutenant General John Jansen, Derek Kan, Richard W. Kinzley, Michael Klein, David Park, Mark Peters, Daniel B. Poneman, Michael Thompson
- Deterministic/heuristic extracted: Jacob DeWitte, Caroline DeWitte, R. Craig Bealmear, Alexandra Renner, Bill Goodwin, John Hanson, Vivek Narayanadas, Erik Lassen, Michael Dixon, Startup Jobs
- Registry (YC founder cards) extracted: Jacob DeWitte, Caroline Cochran
- Stored after classification: Jacob DeWitte, Caroline DeWitte, R. Craig Bealmear, Alexandra Renner, Bill Goodwin, Caroline Cochran
- Rejected candidates: John Hanson — byline names another company (Staff); Vivek Narayanadas — designation is not a leadership role; Erik Lassen — byline names another company (Engineering); Michael Dixon — byline names another company (Accounting and Controller); David A. Christian — designation is not a leadership role; Lieutenant General John Jansen — designation is not a leadership role; Derek Kan — designation is not a leadership role; Richard W. Kinzley — designation is not a leadership role; Michael Klein — designation is not a leadership role; David Park — designation is not a leadership role; Mark Peters — designation is not a leadership role; Daniel B. Poneman — designation is not a leadership role; Michael Thompson — designation is not a leadership role; Startup Jobs — designation looks like page copy

**Founder / leadership records (final state)**

| Name | Role class | Designation | Identity | Designation | Profile | Email | Contact status | Inserted in run 1? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Jacob DeWitte** | Founder | Co-founder and CEO; Chairman & Board Member | `VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `PROFILE_ONLY` | pre-existing |
| **Caroline DeWitte** | Founder | Co-founder and COO; Board Member | `VERIFIED` | `VERIFIED` | `NOT_FOUND` | `unavailable` | `CONTACT_NOT_FOUND` | pre-existing |
| **Bill Goodwin** | Leadership | Chief Strategy Officer | `PARTIALLY_VERIFIED` | `VERIFIED` | `NOT_FOUND` | `unavailable` | `CONTACT_NOT_FOUND` | pre-existing |
| **Caroline Cochran** | Founder | Founder | `VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `PROFILE_ONLY` | pre-existing |
| **R. Craig Bealmear** | Leadership | Chief Financial Officer | `PARTIALLY_VERIFIED` | `VERIFIED` | `NOT_FOUND` | `unavailable` | `CONTACT_NOT_FOUND` | pre-existing |
| **Alexandra Renner** | Leadership | Chief Product Officer | `PARTIALLY_VERIFIED` | `VERIFIED` | `NOT_FOUND` | `unavailable` | `CONTACT_NOT_FOUND` | pre-existing |

**Database IDs, timestamps and evidence**

- **Jacob DeWitte** · `founders.id = 694331a0-1738-495a-bc32-9ffe5b471c49`
  - Evidence URL: `https://oklo.com/about/leadership`
  - Created: `2026-11-29T03:57:09.496440+05:30` · last verified: `2026-11-29T20:17:22.243526+05:30` · row updated: `2026-11-29T20:17:53.279771+05:30`
  - Extraction method: `llm+heuristic+registry`
  - Public profile: `https://www.ycombinator.com/founders/67609-jacob-dewitte`
  - Email: status `unavailable` · verified public `none` · general/unverified `none`
  - Evidence excerpt:

    ```text
    ear delivery model focused on delivering clean power, securing fuel, and producing critical materials for healthcare, industrial, space, defense, and research applications.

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
  - Created: `2026-11-29T03:57:09.516333+05:30` · last verified: `2026-11-29T20:17:22.243526+05:30` · row updated: `2026-11-29T20:17:53.364389+05:30`
  - Extraction method: `llm+heuristic`
  - Public profile: none (`NOT_FOUND`)
  - Email: status `unavailable` · verified public `none` · general/unverified `none`
  - Evidence excerpt:

    ```text
    ng clean power, securing fuel, and producing critical materials for healthcare, industrial, space, defense, and research applications.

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

- **Bill Goodwin** · `founders.id = 10c7357e-d5a2-4550-ac78-f97dea3a1511`
  - Evidence URL: `https://oklo.com/about/leadership`
  - Created: `2026-11-29T17:49:29.011397+05:30` · last verified: `2026-11-29T20:17:22.243526+05:30` · row updated: `2026-11-29T20:17:53.611651+05:30`
  - Extraction method: `llm+heuristic`
  - Public profile: none (`NOT_FOUND`)
  - Email: status `unavailable` · verified public `none` · general/unverified `none`
  - Evidence excerpt:

    ```text
    s.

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


     Vivek Narayanadas
     General Counsel and Corporate Secretary


     Erik Lassen
     Vice President of Engineering


     Michael Dixon
     Vice President
    ```

- **Caroline Cochran** · `founders.id = 8c7b22d8-e4fd-4191-8e59-dc5b59bccd3f`
  - Evidence URL: `https://oklo.com/about/leadership`
  - Created: `2026-11-29T17:49:29.059402+05:30` · last verified: `2026-11-29T20:17:22.243526+05:30` · row updated: `2026-11-29T20:17:53.694917+05:30`
  - Extraction method: `registry`
  - Public profile: `https://www.ycombinator.com/founders/73306-caroline-cochran`
  - Email: status `unavailable` · verified public `none` · general/unverified `none`
  - Evidence excerpt:

    ```text
    diation testing facilities.
     Jacob earned his B.S. in nuclear engineering from the University of Florida and his S.M. and Ph.D. in nuclear engineering at MIT.

     Caroline DeWitte , Co-founder and COO
     Caroline Cochran co-founded Oklo and has served as its Chief Operating Officer and a member of the Oklo Board since its inception in July 2013.
     Caroline has been a founder in multiple organizations, and she was one
    ```

- **R. Craig Bealmear** · `founders.id = 8e8874c3-d5ed-4cbf-b589-768d9b7676e0`
  - Evidence URL: `https://oklo.com/about/leadership`
  - Created: `2026-11-29T17:49:28.910357+05:30` · last verified: `2026-11-29T20:17:22.243526+05:30` · row updated: `2026-11-29T20:17:53.446279+05:30`
  - Extraction method: `llm+heuristic`
  - Public profile: none (`NOT_FOUND`)
  - Email: status `unavailable` · verified public `none` · general/unverified `none`
  - Evidence excerpt:

    ```text
    ing critical materials for healthcare, industrial, space, defense, and research applications.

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


     Vivek Narayanadas
     General Counsel and Corporate Secr
    ```

- **Alexandra Renner** · `founders.id = bd82dc6f-560b-4caa-9e56-be9ca6645ab9`
  - Evidence URL: `https://oklo.com/about/leadership`
  - Created: `2026-11-29T17:49:28.958768+05:30` · last verified: `2026-11-29T20:17:22.243526+05:30` · row updated: `2026-11-29T20:17:53.530953+05:30`
  - Extraction method: `llm+heuristic`
  - Public profile: none (`NOT_FOUND`)
  - Email: status `unavailable` · verified public `none` · general/unverified `none`
  - Evidence excerpt:

    ```text
    al, space, defense, and research applications.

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


     Vivek Narayanadas
     General Counsel and Corporate Secretary


     Erik Lassen
     Vice President of Engin
    ```

**Run 1 outcome:** created 0 (—), updated 6, removed 0 (—).

---

### 15. AI Insurance

- **Startup ID:** `0e5b4abe-5966-44aa-a164-0240ebb91ce1`
- **Discovery source:** `yc_directory`
- **Source row:** `3f68e394-9dc1-4fce-a81c-37656e8139bc` · `yc_directory` · `https://www.ycombinator.com/companies/ai-insurance` · retrieved `2026-11-28T11:44:04.158999+05:30`
- **Source row:** `e926004c-98c2-4060-af88-0fa1bc8e6198` · `website` · `https://aiinsurance.io/` · retrieved `2026-11-28T15:12:21.769980+05:30`
- **Website:** `https://www.aiinsurance.io`
- **Industry:** Insurtech; insurance management software
- **Founder discovery status:** `PARTIALLY_VERIFIED` · extraction method `llm` · checked at `2026-11-29T20:18:21.481515+05:30`
- **People identified:** 1 (1 founder-role, 0 leadership-role)
- **Pages fetched:** 9 OK / 19 failed in pass 1; 9 OK / 19 failed in pass 2
- **Pass 1 runtime:** 32761 ms · **Pass 2 runtime:** 31701 ms

**Fetched URLs and HTTP statuses (pass 1)**

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| OK | 200 | `homepage` | `https://www.aiinsurance.io` | https://aiinsurance.io/ |
| OK | 200 | `team` | `https://aiinsurance.io/about-us` | https://aiinsurance.io/about-us |
| OK | 200 | `homepage` | `https://aiinsurance.io/features/submission-parsing` | https://aiinsurance.io/features/submission-parsing |
| OK | 200 | `homepage` | `https://aiinsurance.io/features/bordereaux-parsing` | https://aiinsurance.io/features/bordereaux-parsing |
| OK | 200 | `homepage` | `https://aiinsurance.io/features/claims-management-software` | https://aiinsurance.io/features/claims-management-software |
| OK | 200 | `homepage` | `https://aiinsurance.io/use-cases/mga-insurance-software` | https://aiinsurance.io/use-cases/mga-insurance-software |
| FAILED | 404 | `team` | `https://www.aiinsurance.io/about/leadership` | HTTP 404 for https://www.aiinsurance.io/about/leadership |
| FAILED | 404 | `team` | `https://www.aiinsurance.io/company/leadership` | HTTP 404 for https://www.aiinsurance.io/company/leadership |
| FAILED | 404 | `team` | `https://www.aiinsurance.io/leadership` | HTTP 404 for https://www.aiinsurance.io/leadership |
| FAILED | 404 | `team` | `https://www.aiinsurance.io/leadership-team` | HTTP 404 for https://www.aiinsurance.io/leadership-team |
| FAILED | 404 | `team` | `https://www.aiinsurance.io/team` | HTTP 404 for https://www.aiinsurance.io/team |
| FAILED | 404 | `team` | `https://www.aiinsurance.io/about/team` | HTTP 404 for https://www.aiinsurance.io/about/team |
| FAILED | 404 | `team` | `https://www.aiinsurance.io/company/team` | HTTP 404 for https://www.aiinsurance.io/company/team |
| FAILED | 404 | `team` | `https://www.aiinsurance.io/our-team` | HTTP 404 for https://www.aiinsurance.io/our-team |
| FAILED | 404 | `team` | `https://www.aiinsurance.io/people` | HTTP 404 for https://www.aiinsurance.io/people |
| FAILED | 404 | `team` | `https://www.aiinsurance.io/about/people` | HTTP 404 for https://www.aiinsurance.io/about/people |
| FAILED | 404 | `team` | `https://www.aiinsurance.io/about` | HTTP 404 for https://www.aiinsurance.io/about |
| FAILED | 404 | `team` | `https://www.aiinsurance.io/company` | HTTP 404 for https://www.aiinsurance.io/company |
| FAILED | 404 | `team` | `https://www.aiinsurance.io/company/about` | HTTP 404 for https://www.aiinsurance.io/company/about |
| OK | 200 | `team` | `https://www.aiinsurance.io/about-us` | https://aiinsurance.io/about-us |
| FAILED | 404 | `homepage` | `https://www.aiinsurance.io/management` | HTTP 404 for https://www.aiinsurance.io/management |
| FAILED | 404 | `team` | `https://www.aiinsurance.io/company/management` | HTTP 404 for https://www.aiinsurance.io/company/management |
| FAILED | 404 | `team` | `https://www.aiinsurance.io/founders` | HTTP 404 for https://www.aiinsurance.io/founders |
| FAILED | 404 | `contact` | `https://www.aiinsurance.io/contact` | HTTP 404 for https://www.aiinsurance.io/contact |
| FAILED | 404 | `contact` | `https://www.aiinsurance.io/contact-us` | HTTP 404 for https://www.aiinsurance.io/contact-us |
| FAILED | 404 | `homepage` | `https://www.aiinsurance.io/careers` | HTTP 404 for https://www.aiinsurance.io/careers |
| OK | 200 | `registry` | `https://www.ycombinator.com/companies/ai-insurance` | https://www.ycombinator.com/companies/ai-insurance |

**Recall diagnostics (pass 1)**

- LLM extracted: —
- Deterministic/heuristic extracted: Michael Richards, Julie Bordo, Robert Bates, Christopher Murray, CPA, Startup Jobs
- Registry (YC founder cards) extracted: Cameron MacArthur
- Stored after classification: Cameron MacArthur
- Rejected candidates: Michael Richards — byline names another company (Westwood Insurance Group); Julie Bordo — byline names another company (PCH Mutual RRG); Robert Bates — byline names another company (Magnolia LTC); Christopher Murray, CPA — byline names another company (Caitlin Morgan Insurance Services); Startup Jobs — designation looks like page copy

**Founder / leadership records (final state)**

| Name | Role class | Designation | Identity | Designation | Profile | Email | Contact status | Inserted in run 1? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Cameron MacArthur** | Founder | Founder | `PARTIALLY_VERIFIED` | `VERIFIED` | `VERIFIED` | `unavailable` | `UNVERIFIED_EMAIL` | pre-existing |

**Database IDs, timestamps and evidence**

- **Cameron MacArthur** · `founders.id = 483ec663-2e72-4918-89d6-8b6d059da712`
  - Evidence URL: `https://www.ycombinator.com/companies/ai-insurance`
  - Created: `2026-11-29T17:50:34.672167+05:30` · last verified: `2026-11-29T20:18:21.481515+05:30` · row updated: `2026-11-29T20:18:54.231312+05:30`
  - Extraction method: `registry`
  - Public profile: `https://www.ycombinator.com/founders/294572-cameron-macarthur`
  - Email: status `unavailable` · verified public `none` · general/unverified `info@aiinsurance.io`
  - Evidence excerpt:

    ```text
    insurance companies that waste $238 Billion dollars annually.


     AI Insurance

     Founded: 2018
     Batch: Winter 2019
     Team Size: 16
     Status:
    Active
     Location: New York City, NY



     Founders

     Cameron MacArthur Founder


     Cameron MacArthur Founder

     Footer
     Y Combinator Make something people want.

     Programs
     YC Program
     Startup School
     Work at a Startup
     Co-Founder Matching

     Resources
     Startup Direc
    ```

**Run 1 outcome:** created 0 (—), updated 1, removed 0 (—).

---

### 16. cofoundy

- **Startup ID:** `dd020d46-7f93-431e-aaf3-6b946ae7538f`
- **Discovery source:** `github`
- **Source row:** `2abb4629-fbb3-473f-88e4-4d490d0d111c` · `github` · `https://github.com/cofoundy/brand-skills` · retrieved `2026-11-28T11:43:59.412967+05:30`
- **Website:** `https://cofoundy.dev`
- **Industry:** artificial intelligence
- **Founder discovery status:** `NOT_FOUND` · extraction method `llm` · checked at `2026-11-29T20:19:25.974256+05:30`
- **People identified:** 0 (0 founder-role, 0 leadership-role)
- **Pages fetched:** 1 OK / 20 failed in pass 1; 1 OK / 20 failed in pass 2
- **Pass 1 runtime:** 12532 ms · **Pass 2 runtime:** 10180 ms

**Fetched URLs and HTTP statuses (pass 1)**

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| OK | 200 | `homepage` | `https://cofoundy.dev` | https://cofoundy.dev |
| FAILED | 404 | `team` | `https://cofoundy.dev/about/leadership` | HTTP 404 for https://cofoundy.dev/about/leadership |
| FAILED | 404 | `team` | `https://cofoundy.dev/company/leadership` | HTTP 404 for https://cofoundy.dev/company/leadership |
| FAILED | 404 | `team` | `https://cofoundy.dev/leadership` | HTTP 404 for https://cofoundy.dev/leadership |
| FAILED | 404 | `team` | `https://cofoundy.dev/leadership-team` | HTTP 404 for https://cofoundy.dev/leadership-team |
| FAILED | 404 | `team` | `https://cofoundy.dev/team` | HTTP 404 for https://cofoundy.dev/team |
| FAILED | 404 | `team` | `https://cofoundy.dev/about/team` | HTTP 404 for https://cofoundy.dev/about/team |
| FAILED | 404 | `team` | `https://cofoundy.dev/company/team` | HTTP 404 for https://cofoundy.dev/company/team |
| FAILED | 404 | `team` | `https://cofoundy.dev/our-team` | HTTP 404 for https://cofoundy.dev/our-team |
| FAILED | 404 | `team` | `https://cofoundy.dev/people` | HTTP 404 for https://cofoundy.dev/people |
| FAILED | 404 | `team` | `https://cofoundy.dev/about/people` | HTTP 404 for https://cofoundy.dev/about/people |
| FAILED | 404 | `team` | `https://cofoundy.dev/about` | HTTP 404 for https://cofoundy.dev/about |
| FAILED | 404 | `team` | `https://cofoundy.dev/company` | HTTP 404 for https://cofoundy.dev/company |
| FAILED | 404 | `team` | `https://cofoundy.dev/company/about` | HTTP 404 for https://cofoundy.dev/company/about |
| FAILED | 404 | `team` | `https://cofoundy.dev/about-us` | HTTP 404 for https://cofoundy.dev/about-us |
| FAILED | 404 | `homepage` | `https://cofoundy.dev/management` | HTTP 404 for https://cofoundy.dev/management |
| FAILED | 404 | `team` | `https://cofoundy.dev/company/management` | HTTP 404 for https://cofoundy.dev/company/management |
| FAILED | 404 | `team` | `https://cofoundy.dev/founders` | HTTP 404 for https://cofoundy.dev/founders |
| FAILED | 404 | `contact` | `https://cofoundy.dev/contact` | HTTP 404 for https://cofoundy.dev/contact |
| FAILED | 404 | `contact` | `https://cofoundy.dev/contact-us` | HTTP 404 for https://cofoundy.dev/contact-us |
| FAILED | 404 | `homepage` | `https://cofoundy.dev/careers` | HTTP 404 for https://cofoundy.dev/careers |

**Recall diagnostics (pass 1)**

- LLM extracted: —
- Deterministic/heuristic extracted: —
- Registry (YC founder cards) extracted: —
- Stored after classification: —

**No founder rows.** The pipeline returned `NOT_FOUND`; no placeholder person was created and no name was guessed.

**Run 1 outcome:** created 0 (—), updated 0, removed 0 (—).

---

### 17. AIDevGTM

- **Startup ID:** `0bdc78b8-0120-4736-921b-fc0b8de01bb2`
- **Discovery source:** `github`
- **Source row:** `94b73cf1-73ca-44db-a89a-459e79b8ec44` · `github` · `https://github.com/AIDevGTM/gtm-cofounder` · retrieved `2026-11-28T11:43:59.414328+05:30`
- **Source row:** `3324fa87-a904-4cdb-8dd5-fb873aaefe0a` · `website` · `https://gtmcofounder.com` · retrieved `2026-11-28T11:57:18.252311+05:30`
- **Website:** `https://gtmcofounder.com`
- **Industry:** Developer Tools and AI
- **Founder discovery status:** `NOT_FOUND` · extraction method `llm` · checked at `2026-11-29T20:19:48.734448+05:30`
- **People identified:** 0 (0 founder-role, 0 leadership-role)
- **Pages fetched:** 5 OK / 18 failed in pass 1; 5 OK / 18 failed in pass 2
- **Pass 1 runtime:** 21643 ms · **Pass 2 runtime:** 15748 ms

**Fetched URLs and HTTP statuses (pass 1)**

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| OK | 200 | `homepage` | `https://gtmcofounder.com` | https://gtmcofounder.com |
| OK | 200 | `team` | `https://gtmcofounder.com/` | https://gtmcofounder.com/ |
| OK | 200 | `team` | `https://gtmcofounder.com/profile` | https://gtmcofounder.com/profile |
| FAILED | 404 | `team` | `https://gtmcofounder.com/about/leadership` | HTTP 404 for https://gtmcofounder.com/about/leadership |
| FAILED | 404 | `team` | `https://gtmcofounder.com/company/leadership` | HTTP 404 for https://gtmcofounder.com/company/leadership |
| FAILED | 404 | `team` | `https://gtmcofounder.com/leadership` | HTTP 404 for https://gtmcofounder.com/leadership |
| FAILED | 404 | `team` | `https://gtmcofounder.com/leadership-team` | HTTP 404 for https://gtmcofounder.com/leadership-team |
| FAILED | 404 | `team` | `https://gtmcofounder.com/team` | HTTP 404 for https://gtmcofounder.com/team |
| FAILED | 404 | `team` | `https://gtmcofounder.com/about/team` | HTTP 404 for https://gtmcofounder.com/about/team |
| FAILED | 404 | `team` | `https://gtmcofounder.com/company/team` | HTTP 404 for https://gtmcofounder.com/company/team |
| FAILED | 404 | `team` | `https://gtmcofounder.com/our-team` | HTTP 404 for https://gtmcofounder.com/our-team |
| FAILED | 404 | `team` | `https://gtmcofounder.com/people` | HTTP 404 for https://gtmcofounder.com/people |
| FAILED | 404 | `team` | `https://gtmcofounder.com/about/people` | HTTP 404 for https://gtmcofounder.com/about/people |
| OK | 200 | `team` | `https://gtmcofounder.com/about` | https://gtmcofounder.com/about |
| FAILED | 404 | `team` | `https://gtmcofounder.com/company` | HTTP 404 for https://gtmcofounder.com/company |
| FAILED | 404 | `team` | `https://gtmcofounder.com/company/about` | HTTP 404 for https://gtmcofounder.com/company/about |
| FAILED | 404 | `team` | `https://gtmcofounder.com/about-us` | HTTP 404 for https://gtmcofounder.com/about-us |
| FAILED | 404 | `team` | `https://gtmcofounder.com/management` | HTTP 404 for https://gtmcofounder.com/management |
| FAILED | 404 | `team` | `https://gtmcofounder.com/company/management` | HTTP 404 for https://gtmcofounder.com/company/management |
| FAILED | 404 | `team` | `https://gtmcofounder.com/founders` | HTTP 404 for https://gtmcofounder.com/founders |
| OK | 200 | `team` | `https://gtmcofounder.com/contact` | https://gtmcofounder.com/contact |
| FAILED | 404 | `team` | `https://gtmcofounder.com/contact-us` | HTTP 404 for https://gtmcofounder.com/contact-us |
| FAILED | 404 | `team` | `https://gtmcofounder.com/careers` | HTTP 404 for https://gtmcofounder.com/careers |

**Recall diagnostics (pass 1)**

- LLM extracted: Shane O'Connor
- Deterministic/heuristic extracted: Shane O'Connor, QC Growth
- Registry (YC founder cards) extracted: —
- Stored after classification: —
- Rejected candidates: Shane O'Connor — designation looks like page copy; QC Growth — byline names another company (Founder of The GTM Co-Founder)

**No founder rows.** The pipeline returned `NOT_FOUND`; no placeholder person was created and no name was guessed.

**Run 1 outcome:** created 0 (—), updated 0, removed 0 (—).

---

### 18. the-penguins-club

- **Startup ID:** `ef311d3f-04c2-491f-b65a-3af1899f7046`
- **Discovery source:** `github`
- **Source row:** `51cf5bc4-31eb-430a-8cdc-e4461bea10db` · `github` · `https://github.com/the-penguins-club/bd-startups` · retrieved `2026-11-28T11:43:59.395983+05:30`
- **Source row:** `0a8322af-a81e-41bf-9898-e76106017563` · `website` · `https://the-penguins-club.github.io/bd-startups/` · retrieved `2026-11-28T11:50:06.289994+05:30`
- **Website:** `https://the-penguins-club.github.io/bd-startups/`
- **Industry:** Media
- **Founder discovery status:** `NOT_FOUND` · extraction method `llm` · checked at `2026-11-29T20:20:26.171570+05:30`
- **People identified:** 0 (0 founder-role, 0 leadership-role)
- **Pages fetched:** 2 OK / 20 failed in pass 1; 2 OK / 20 failed in pass 2
- **Pass 1 runtime:** 13026 ms · **Pass 2 runtime:** 6624 ms

**Fetched URLs and HTTP statuses (pass 1)**

| Outcome | HTTP | Kind | URL | Final URL / error |
| --- | ---: | --- | --- | --- |
| OK | 200 | `homepage` | `https://the-penguins-club.github.io/bd-startups` | https://the-penguins-club.github.io/bd-startups/ |
| FAILED | 404 | `team` | `https://the-penguins-club.github.io/bd-startups/about/leadership` | HTTP 404 for https://the-penguins-club.github.io/bd-startups/about/leadership |
| FAILED | 404 | `team` | `https://the-penguins-club.github.io/bd-startups/company/leadership` | HTTP 404 for https://the-penguins-club.github.io/bd-startups/company/leadership |
| FAILED | 404 | `team` | `https://the-penguins-club.github.io/bd-startups/leadership` | HTTP 404 for https://the-penguins-club.github.io/bd-startups/leadership |
| FAILED | 404 | `team` | `https://the-penguins-club.github.io/bd-startups/leadership-team` | HTTP 404 for https://the-penguins-club.github.io/bd-startups/leadership-team |
| FAILED | 404 | `team` | `https://the-penguins-club.github.io/bd-startups/team` | HTTP 404 for https://the-penguins-club.github.io/bd-startups/team |
| FAILED | 404 | `team` | `https://the-penguins-club.github.io/bd-startups/about/team` | HTTP 404 for https://the-penguins-club.github.io/bd-startups/about/team |
| FAILED | 404 | `team` | `https://the-penguins-club.github.io/bd-startups/company/team` | HTTP 404 for https://the-penguins-club.github.io/bd-startups/company/team |
| FAILED | 404 | `team` | `https://the-penguins-club.github.io/bd-startups/our-team` | HTTP 404 for https://the-penguins-club.github.io/bd-startups/our-team |
| FAILED | 404 | `team` | `https://the-penguins-club.github.io/bd-startups/people` | HTTP 404 for https://the-penguins-club.github.io/bd-startups/people |
| FAILED | 404 | `team` | `https://the-penguins-club.github.io/bd-startups/about/people` | HTTP 404 for https://the-penguins-club.github.io/bd-startups/about/people |
| FAILED | 404 | `team` | `https://the-penguins-club.github.io/bd-startups/about` | HTTP 404 for https://the-penguins-club.github.io/bd-startups/about |
| FAILED | 404 | `team` | `https://the-penguins-club.github.io/bd-startups/company` | HTTP 404 for https://the-penguins-club.github.io/bd-startups/company |
| FAILED | 404 | `team` | `https://the-penguins-club.github.io/bd-startups/company/about` | HTTP 404 for https://the-penguins-club.github.io/bd-startups/company/about |
| FAILED | 404 | `team` | `https://the-penguins-club.github.io/bd-startups/about-us` | HTTP 404 for https://the-penguins-club.github.io/bd-startups/about-us |
| FAILED | 404 | `homepage` | `https://the-penguins-club.github.io/bd-startups/management` | HTTP 404 for https://the-penguins-club.github.io/bd-startups/management |
| FAILED | 404 | `team` | `https://the-penguins-club.github.io/bd-startups/company/management` | HTTP 404 for https://the-penguins-club.github.io/bd-startups/company/management |
| FAILED | 404 | `team` | `https://the-penguins-club.github.io/bd-startups/founders` | HTTP 404 for https://the-penguins-club.github.io/bd-startups/founders |
| FAILED | 404 | `contact` | `https://the-penguins-club.github.io/bd-startups/contact` | HTTP 404 for https://the-penguins-club.github.io/bd-startups/contact |
| FAILED | 404 | `contact` | `https://the-penguins-club.github.io/bd-startups/contact-us` | HTTP 404 for https://the-penguins-club.github.io/bd-startups/contact-us |
| FAILED | 404 | `homepage` | `https://the-penguins-club.github.io/bd-startups/careers` | HTTP 404 for https://the-penguins-club.github.io/bd-startups/careers |

**Recall diagnostics (pass 1)**

- LLM extracted: —
- Deterministic/heuristic extracted: —
- Registry (YC founder cards) extracted: —
- Stored after classification: —

**No founder rows.** The pipeline returned `NOT_FOUND`; no placeholder person was created and no name was guessed.

**Run 1 outcome:** created 0 (—), updated 0, removed 0 (—).

---

### 19. slay

- **Startup ID:** `63cc468c-7613-4f8b-a71b-050500c54fcf`
- **Discovery source:** `product_hunt`
- **Source row:** `7fb7262f-941c-46e3-8815-c88337f05fd3` · `product_hunt` · `https://www.producthunt.com/products/slay-3` · retrieved `2026-11-28T12:59:59.303676+05:30`
- **Website:** none stored
- **Industry:** artificial intelligence
- **Founder discovery status:** `NOT_FOUND` · extraction method `—` · checked at `2026-11-29T20:20:45.870757+05:30`
- **People identified:** 0 (0 founder-role, 0 leadership-role)
- **Pages fetched:** 0 OK / 0 failed in pass 1; 0 OK / 0 failed in pass 2
- **Pass 1 runtime:** 1 ms · **Pass 2 runtime:** 1 ms

**Fetched URLs and HTTP statuses (pass 1)**

_No page was fetched: the company has no stored website and no non-listing source URL._

**Recall diagnostics (pass 1)**

- LLM extracted: —
- Deterministic/heuristic extracted: —
- Registry (YC founder cards) extracted: —
- Stored after classification: —

**No founder rows.** The pipeline returned `NOT_FOUND`; no placeholder person was created and no name was guessed.

**Run 1 outcome:** created 0 (—), updated 0, removed 0 (—).

---

### 20. Machine Learning Reply

- **Startup ID:** `64ad73d0-f49f-4b82-bb32-6b1a5e90fca2`
- **Discovery source:** `arbeitnow`
- **Source row:** `17865c6c-7202-4849-b7c2-7c840d52852e` · `arbeitnow` · `https://www.arbeitnow.com/jobs/companies/machine-learning-reply/devops-ml-engineer-munich-426412` · retrieved `2026-11-28T11:44:01.187754+05:30`
- **Website:** none stored
- **Industry:** artificial intelligence
- **Founder discovery status:** `NOT_FOUND` · extraction method `—` · checked at `2026-11-29T20:20:45.896633+05:30`
- **People identified:** 0 (0 founder-role, 0 leadership-role)
- **Pages fetched:** 0 OK / 0 failed in pass 1; 0 OK / 0 failed in pass 2
- **Pass 1 runtime:** 2 ms · **Pass 2 runtime:** 1 ms

**Fetched URLs and HTTP statuses (pass 1)**

_No page was fetched: the company has no stored website and no non-listing source URL._

**Recall diagnostics (pass 1)**

- LLM extracted: —
- Deterministic/heuristic extracted: —
- Registry (YC founder cards) extracted: —
- Stored after classification: —

**No founder rows.** The pipeline returned `NOT_FOUND`; no placeholder person was created and no name was guessed.

**Run 1 outcome:** created 0 (—), updated 0, removed 0 (—).

---

## 4. Aggregate metrics (Phase 4)

| # | Metric | Value |
| ---: | --- | ---: |
| 1 | Total startups tested | 20 |
| 2 | Startups whose website was successfully researched (≥1 successful fetch) | 18 |
| 3 | Startups with at least one founder-role row | 15 |
| 4 | Startups with at least one founder or leadership row | 15 |
| 5 | Founder-role rows in final state | 29 |
| 6 | Leadership-role rows in final state | 11 |
| 7 | People with evidence-backed designations | 40 / 40 |
| 8 | People with a public profile link | 33 |
| 9 | People with a publicly verified email | 0 |
| 10 | Startups where no person could be identified | 5 |
| 11 | Failed page fetches (pass 1 / pass 2) | 319 / 319 |
| 12 | Duplicate founder records prevented in pass 2 | True |
| 13 | Provider chat calls / structured LLM / fallbacks | 36 / 36 / 0 |

### Required percentages

| Metric | Formula | Result |
| --- | --- | ---: |
| Founder identification rate (startup has a founder-role row) | 15 / 20 × 100 | **75.0%** |
| Founder-role share of people rows | 29 / 40 × 100 | **72.5%** |
| Evidence coverage | 40 / 40 × 100 | **100.0%** |
| Profile coverage | 33 / 40 × 100 | **82.5%** |
| Email coverage | 0 / 40 × 100 | **0.0%** |

Website-researchable subset (18 startups with a stored website):

- Founder identification rate among website-researchable startups: **83.3%** (15/18).
- Successful page fetches: **103** in pass 1, **103** in pass 2.

### New inserts vs pre-existing records

| Measure | Count |
| --- | ---: |
| Founder rows present before pass 1 (pre-existing) | 40 |
| Founder rows inserted by pass 1 | 0 |
| Founder rows removed by pass 1 (no longer evidenced) | 0 |
| Founder rows in final state | 40 |

Pre-existing rows are never counted as newly discovered; the per-startup tables mark each row `new` or `pre-existing`.

The same harness had already been executed while these pipeline changes were being developed, so the final 40 rows were present when the reported two-pass run started. The run still fetched every source again: pass 2 created 0 rows, removed 0 rows, and advanced `last_verified_at` for all 40 rows. The **Recall diagnostics** block in each startup section shows which extractor (LLM, deterministic parser, or registry cards) supplied each stored person in this run.

---

## 5. Repeatability test (Phase 5)

| Check | Result |
| --- | --- |
| Founder rows created in pass 2 | **0** |
| Founder rows removed in pass 2 | **0** |
| Startups whose founder ID set was unchanged | **20/20** |
| Founder rows whose `last_verified_at` advanced in pass 2 | **40/40** |
| Founder rows whose evidence URL matches a page fetched in pass 2 | **40/40** |
| Founder rows whose public email changed between passes | **0** |

| Startup | Pass 1 founders | Pass 2 created | Pass 2 updated | ID set stable |
| --- | ---: | ---: | ---: | --- |
| Airhart Aeronautics | 3 | 0 | 3 | yes |
| Airweave | 2 | 0 | 2 | yes |
| Munito AI | 1 | 0 | 1 | yes |
| AirPair | 3 | 0 | 3 | yes |
| Callbook AI | 2 | 0 | 2 | yes |
| Shape (ShapeScale) | 3 | 0 | 3 | yes |
| Aikido Technologies | 3 | 0 | 3 | yes |
| Airbyte | 2 | 0 | 2 | yes |
| AICE | 2 | 0 | 2 | yes |
| Outschool | 2 | 0 | 2 | yes |
| Airthium | 2 | 0 | 2 | yes |
| FutureAdvisor | 1 | 0 | 1 | yes |
| TetraScience | 7 | 0 | 7 | yes |
| Oklo | 6 | 0 | 6 | yes |
| AI Insurance | 1 | 0 | 1 | yes |
| cofoundy | 0 | 0 | 0 | yes |
| AIDevGTM | 0 | 0 | 0 | yes |
| the-penguins-club | 0 | 0 | 0 | yes |
| slay | 0 | 0 | 0 | yes |
| Machine Learning Reply | 0 | 0 | 0 | yes |

Pass 2 re-ran the identical service on the identical 20 startups. Zero new founder rows were created, every ID set stayed stable, and `last_verified_at` advanced for the rows that were re-evidenced — existing founders are updated, not duplicated.

## 6. Persistence verification

After both passes the harness closed its session and re-read every founder row by primary key: **40/40** rows found, missing `[]`.

A second, independent check ran in a **brand-new Python process** (`python -m scripts.founder_persistence_check`, checked at `2026-11-29T14:51:13.285183+00:00`), building a new engine and session: **40/40** founder rows re-read, missing `[]`, mismatched `[]`, orphaned `[]` → **PERSISTED**.

| Startup | Founder | `founders.id` | Re-read identity | Re-read contact |
| --- | --- | --- | --- | --- |
| Aikido Technologies | Bingbin Yu | `bceeb043-ff94-4d3c-a4ad-107e9bc57ba4` | `VERIFIED` | `UNVERIFIED_EMAIL` |
| Airthium | Andreï KLOCHKO | `d5a76fe1-9ab9-49cf-acfe-6de9967eb35d` | `VERIFIED` | `UNVERIFIED_EMAIL` |
| Callbook AI | Diego Avellaneda | `38ccb6d4-5dbf-4072-a4e8-1759a11559ba` | `PARTIALLY_VERIFIED` | `PROFILE_ONLY` |
| AirPair | Maksim Ioffe | `fb07c365-c814-41b6-93df-a0f65476b6be` | `PARTIALLY_VERIFIED` | `PROFILE_ONLY` |
| TetraScience | James Orsillo | `9297d4df-0df5-4652-8413-fe33c0c58baf` | `PARTIALLY_VERIFIED` | `CONTACT_FORM_AVAILABLE` |
| AICE | Rémi Bouteiller | `40dfccd8-c156-4c94-88fe-3fbc8733a0df` | `VERIFIED` | `UNVERIFIED_EMAIL` |
| Munito AI | Alexey Eryshev | `4b70cfcd-2812-46e1-930a-1edd5c151268` | `PARTIALLY_VERIFIED` | `UNVERIFIED_EMAIL` |
| Outschool | Brian Co | `e05882d5-ef40-4847-a32c-5e95c98a6ad5` | `VERIFIED` | `CONTACT_NOT_FOUND` |
| AirPair | Igor Lebovic | `265bff25-d9fa-4926-87e0-09fc69d9015c` | `PARTIALLY_VERIFIED` | `PROFILE_ONLY` |
| FutureAdvisor | Bo Lu | `14bfc27f-ec29-4771-8c15-f8ff5f2d69e2` | `PARTIALLY_VERIFIED` | `PROFILE_ONLY` |
| Shape (ShapeScale) | Martin Kessler | `ba702151-b37f-4ef0-8b9f-c18fffc5a2a0` | `VERIFIED` | `CONTACT_FORM_AVAILABLE` |
| TetraScience | Naveen Kondapalli | `585a35fe-6abd-4531-8f53-fd2b903337db` | `PARTIALLY_VERIFIED` | `CONTACT_FORM_AVAILABLE` |
| Aikido Technologies | Sam Kanner | `617c0aeb-bccc-49ea-935f-0344a1d7516e` | `VERIFIED` | `UNVERIFIED_EMAIL` |
| Oklo | Jacob DeWitte | `694331a0-1738-495a-bc32-9ffe5b471c49` | `VERIFIED` | `PROFILE_ONLY` |
| TetraScience | Patrick Grady | `981d1067-41e5-461b-aa89-b7ea81721e7b` | `VERIFIED` | `CONTACT_FORM_AVAILABLE` |
| TetraScience | Matt Studney | `bb393592-d34c-4f6b-b8e9-74df75065e31` | `PARTIALLY_VERIFIED` | `CONTACT_FORM_AVAILABLE` |
| Oklo | Caroline DeWitte | `7231e7ba-c51b-4b5d-b4a9-4111f9199347` | `VERIFIED` | `CONTACT_NOT_FOUND` |
| Oklo | Bill Goodwin | `10c7357e-d5a2-4550-ac78-f97dea3a1511` | `PARTIALLY_VERIFIED` | `CONTACT_NOT_FOUND` |
| Airhart Aeronautics | Nate Thuli | `889f399e-2cb0-4441-8b85-0df69270bb4c` | `PARTIALLY_VERIFIED` | `CONTACT_FORM_AVAILABLE` |
| Oklo | Caroline Cochran | `8c7b22d8-e4fd-4191-8e59-dc5b59bccd3f` | `VERIFIED` | `PROFILE_ONLY` |
| Airweave | Lennert Jansen | `1fa836c1-e327-4eee-9677-ab576e7eb48c` | `PARTIALLY_VERIFIED` | `CONTACT_FORM_AVAILABLE` |
| Airweave | Rauf Akdemir | `092d0a77-de1c-4c05-9981-b8d0e7742f89` | `PARTIALLY_VERIFIED` | `CONTACT_FORM_AVAILABLE` |
| AirPair | Jonathon Kresner | `d37d7b9b-c13c-476b-9a09-68588f7923b8` | `PARTIALLY_VERIFIED` | `PROFILE_ONLY` |
| Shape (ShapeScale) | Alexandre Wayenberg | `59255944-45f5-4ea9-a7e7-394843a2c63e` | `VERIFIED` | `CONTACT_FORM_AVAILABLE` |
| Shape (ShapeScale) | Philippe Rétornaz | `c4de7738-5af0-41d0-93b3-d651c601089a` | `PARTIALLY_VERIFIED` | `CONTACT_FORM_AVAILABLE` |
| Airthium | Franck LAHAYE | `fbf0a287-82c3-4eb8-8b9c-fddeed6deaa1` | `VERIFIED` | `UNVERIFIED_EMAIL` |
| Outschool | Nicholas Grandy | `5663d2b1-a717-4893-ac77-c016a2deb4e8` | `PARTIALLY_VERIFIED` | `PROFILE_ONLY` |
| TetraScience | Siping Wang | `48e73504-7a93-44bd-b6a5-55b7225de505` | `VERIFIED` | `CONTACT_FORM_AVAILABLE` |
| Oklo | R. Craig Bealmear | `8e8874c3-d5ed-4cbf-b589-768d9b7676e0` | `PARTIALLY_VERIFIED` | `CONTACT_NOT_FOUND` |
| Oklo | Alexandra Renner | `bd82dc6f-560b-4caa-9e56-be9ca6645ab9` | `PARTIALLY_VERIFIED` | `CONTACT_NOT_FOUND` |
| Airhart Aeronautics | Nikita Ermoshkin | `326bab75-876f-45fd-aa7f-3f5eee11ba55` | `VERIFIED` | `CONTACT_FORM_AVAILABLE` |
| Callbook AI | Daniel Martinez | `18e001ae-c8a3-42de-b407-76e8a9c3a0a1` | `PARTIALLY_VERIFIED` | `PROFILE_ONLY` |
| AICE | Grégoire Chomette | `1a530bb9-3e02-4c5d-9f80-b10eecd1a862` | `VERIFIED` | `UNVERIFIED_EMAIL` |
| Aikido Technologies | James Reeves | `5df011fb-65cf-4b2d-86e7-894c88a1b100` | `VERIFIED` | `UNVERIFIED_EMAIL` |
| AI Insurance | Cameron MacArthur | `483ec663-2e72-4918-89d6-8b6d059da712` | `PARTIALLY_VERIFIED` | `UNVERIFIED_EMAIL` |
| TetraScience | Ken Fountain | `c7928558-b958-4f2b-889f-959990505154` | `PARTIALLY_VERIFIED` | `CONTACT_FORM_AVAILABLE` |
| TetraScience | Ellen DiPasquale | `bc55a0fb-2848-47a7-a097-69103ceb47af` | `PARTIALLY_VERIFIED` | `CONTACT_FORM_AVAILABLE` |
| Airbyte | Michel Tricot | `2c1938fc-c8e3-4ceb-8da9-2a13566fbb02` | `VERIFIED` | `CONTACT_FORM_AVAILABLE` |
| Airhart Aeronautics | Brendan Quinn | `efadc125-3c14-42a5-ac3a-e670b1960505` | `VERIFIED` | `CONTACT_FORM_AVAILABLE` |
| Airbyte | Jean Lafleur | `e37a51c2-5042-4000-b835-2b0d69295ac3` | `VERIFIED` | `CONTACT_FORM_AVAILABLE` |

## 7. Errors and limitations

**Pipeline errors:** none — all 40 pass executions completed without an exception.

**Unreachable / failed sources (honest reporting):**

- **Airhart Aeronautics:** `https://www.airhartaero.com/about/leadership` → 404 (HTTP 404 for https://www.airhartaero.com/about/leadership); `https://www.airhartaero.com/company/leadership` → 404 (HTTP 404 for https://www.airhartaero.com/company/leadership); `https://www.airhartaero.com/leadership` → 404 (HTTP 404 for https://www.airhartaero.com/leadership); `https://www.airhartaero.com/leadership-team` → 404 (HTTP 404 for https://www.airhartaero.com/leadership-team); `https://www.airhartaero.com/team` → 404 (HTTP 404 for https://www.airhartaero.com/team); `https://www.airhartaero.com/about/team` → 404 (HTTP 404 for https://www.airhartaero.com/about/team) (+11 more)
- **Airweave:** `https://airweave.ai/about/leadership` → 404 (HTTP 404 for https://airweave.ai/about/leadership); `https://airweave.ai/company/leadership` → 404 (HTTP 404 for https://airweave.ai/company/leadership); `https://airweave.ai/leadership` → 404 (HTTP 404 for https://airweave.ai/leadership); `https://airweave.ai/leadership-team` → 404 (HTTP 404 for https://airweave.ai/leadership-team); `https://airweave.ai/team` → 404 (HTTP 404 for https://airweave.ai/team); `https://airweave.ai/about/team` → 404 (HTTP 404 for https://airweave.ai/about/team) (+12 more)
- **Munito AI:** `https://munito.ai/about/leadership` → 404 (HTTP 404 for https://munito.ai/about/leadership); `https://munito.ai/company/leadership` → 404 (HTTP 404 for https://munito.ai/company/leadership); `https://munito.ai/leadership` → 404 (HTTP 404 for https://munito.ai/leadership); `https://munito.ai/leadership-team` → 404 (HTTP 404 for https://munito.ai/leadership-team); `https://munito.ai/team` → 404 (HTTP 404 for https://munito.ai/team); `https://munito.ai/about/team` → 404 (HTTP 404 for https://munito.ai/about/team) (+13 more)
- **AirPair:** `http://airpair.com` → 503 (HTTP 503 for http://airpair.com); `http://airpair.com/about/leadership` → 503 (HTTP 503 for http://airpair.com/about/leadership); `http://airpair.com/company/leadership` → 503 (HTTP 503 for http://airpair.com/company/leadership); `http://airpair.com/leadership` → 503 (HTTP 503 for http://airpair.com/leadership); `http://airpair.com/leadership-team` → 503 (HTTP 503 for http://airpair.com/leadership-team); `http://airpair.com/team` → 503 (HTTP 503 for http://airpair.com/team) (+15 more)
- **Callbook AI:** `https://callbook.ai/about/leadership` → 404 (HTTP 404 for https://callbook.ai/about/leadership); `https://callbook.ai/company/leadership` → 404 (HTTP 404 for https://callbook.ai/company/leadership); `https://callbook.ai/leadership` → 404 (HTTP 404 for https://callbook.ai/leadership); `https://callbook.ai/leadership-team` → 404 (HTTP 404 for https://callbook.ai/leadership-team); `https://callbook.ai/team` → 404 (HTTP 404 for https://callbook.ai/team); `https://callbook.ai/about/team` → 404 (HTTP 404 for https://callbook.ai/about/team) (+14 more)
- **Shape (ShapeScale):** `https://shapescale.com/about/leadership` → 404 (HTTP 404 for https://shapescale.com/about/leadership); `https://shapescale.com/company/leadership` → 404 (HTTP 404 for https://shapescale.com/company/leadership); `https://shapescale.com/leadership` → 404 (HTTP 404 for https://shapescale.com/leadership); `https://shapescale.com/leadership-team` → 404 (HTTP 404 for https://shapescale.com/leadership-team); `https://shapescale.com/team` → 404 (HTTP 404 for https://shapescale.com/team); `https://shapescale.com/about/team` → 404 (HTTP 404 for https://shapescale.com/about/team) (+12 more)
- **Aikido Technologies:** `https://www.aikidotechnologies.com/about/leadership` → 404 (HTTP 404 for https://www.aikidotechnologies.com/about/leader…); `https://www.aikidotechnologies.com/company/leadership` → 404 (HTTP 404 for https://www.aikidotechnologies.com/company/lead…); `https://www.aikidotechnologies.com/leadership` → 404 (HTTP 404 for https://www.aikidotechnologies.com/leadership); `https://www.aikidotechnologies.com/leadership-team` → 404 (HTTP 404 for https://www.aikidotechnologies.com/leadership-t…); `https://www.aikidotechnologies.com/team` → 404 (HTTP 404 for https://www.aikidotechnologies.com/team); `https://www.aikidotechnologies.com/about/team` → 404 (HTTP 404 for https://www.aikidotechnologies.com/about/team) (+13 more)
- **Airbyte:** `https://airbyte.com/about/leadership` → 404 (HTTP 404 for https://airbyte.com/about/leadership); `https://airbyte.com/company/leadership` → 404 (HTTP 404 for https://airbyte.com/company/leadership); `https://airbyte.com/leadership` → 404 (HTTP 404 for https://airbyte.com/leadership); `https://airbyte.com/leadership-team` → 404 (HTTP 404 for https://airbyte.com/leadership-team); `https://airbyte.com/team` → 404 (HTTP 404 for https://airbyte.com/team); `https://airbyte.com/about/team` → 404 (HTTP 404 for https://airbyte.com/about/team) (+12 more)
- **AICE:** `https://aicepower.com/about/leadership` → 404 (HTTP 404 for https://aicepower.com/about/leadership); `https://aicepower.com/company/leadership` → 404 (HTTP 404 for https://aicepower.com/company/leadership); `https://aicepower.com/leadership` → 404 (HTTP 404 for https://aicepower.com/leadership); `https://aicepower.com/leadership-team` → 404 (HTTP 404 for https://aicepower.com/leadership-team); `https://aicepower.com/team` → 404 (HTTP 404 for https://aicepower.com/team); `https://aicepower.com/about/team` → 404 (HTTP 404 for https://aicepower.com/about/team) (+12 more)
- **Airthium:** `http://www.airthium.com/about/leadership` → 404 (HTTP 404 for http://www.airthium.com/about/leadership); `http://www.airthium.com/company/leadership` → 404 (HTTP 404 for http://www.airthium.com/company/leadership); `http://www.airthium.com/leadership` → 404 (HTTP 404 for http://www.airthium.com/leadership); `http://www.airthium.com/leadership-team` → 404 (HTTP 404 for http://www.airthium.com/leadership-team); `http://www.airthium.com/team` → 404 (HTTP 404 for http://www.airthium.com/team); `http://www.airthium.com/about/team` → 404 (HTTP 404 for http://www.airthium.com/about/team) (+14 more)
- **FutureAdvisor:** `http://futureadvisor.com` → no status ([Errno 11001] getaddrinfo failed); `http://futureadvisor.com/about/leadership` → no status ([Errno 11001] getaddrinfo failed); `http://futureadvisor.com/company/leadership` → no status ([Errno 11001] getaddrinfo failed); `http://futureadvisor.com/leadership` → no status ([Errno 11001] getaddrinfo failed); `http://futureadvisor.com/leadership-team` → no status ([Errno 11001] getaddrinfo failed); `http://futureadvisor.com/team` → no status ([Errno 11001] getaddrinfo failed) (+15 more)
- **TetraScience:** `https://www.tetrascience.com/about/leadership` → 404 (HTTP 404 for https://www.tetrascience.com/about/leadership); `https://www.tetrascience.com/company/leadership` → 404 (HTTP 404 for https://www.tetrascience.com/company/leadership); `https://www.tetrascience.com/leadership` → 404 (HTTP 404 for https://www.tetrascience.com/leadership); `https://www.tetrascience.com/leadership-team` → 404 (HTTP 404 for https://www.tetrascience.com/leadership-team); `https://www.tetrascience.com/team` → 404 (HTTP 404 for https://www.tetrascience.com/team); `https://www.tetrascience.com/about/team` → 404 (HTTP 404 for https://www.tetrascience.com/about/team) (+10 more)
- **Oklo:** `http://oklo.com/company/leadership` → 404 (HTTP 404 for http://oklo.com/company/leadership); `http://oklo.com/leadership-team` → 404 (HTTP 404 for http://oklo.com/leadership-team); `http://oklo.com/team` → 404 (HTTP 404 for http://oklo.com/team); `http://oklo.com/about/team` → 404 (HTTP 404 for http://oklo.com/about/team); `http://oklo.com/company/team` → 404 (HTTP 404 for http://oklo.com/company/team); `http://oklo.com/our-team` → 404 (HTTP 404 for http://oklo.com/our-team) (+9 more)
- **AI Insurance:** `https://www.aiinsurance.io/about/leadership` → 404 (HTTP 404 for https://www.aiinsurance.io/about/leadership); `https://www.aiinsurance.io/company/leadership` → 404 (HTTP 404 for https://www.aiinsurance.io/company/leadership); `https://www.aiinsurance.io/leadership` → 404 (HTTP 404 for https://www.aiinsurance.io/leadership); `https://www.aiinsurance.io/leadership-team` → 404 (HTTP 404 for https://www.aiinsurance.io/leadership-team); `https://www.aiinsurance.io/team` → 404 (HTTP 404 for https://www.aiinsurance.io/team); `https://www.aiinsurance.io/about/team` → 404 (HTTP 404 for https://www.aiinsurance.io/about/team) (+13 more)
- **cofoundy:** `https://cofoundy.dev/about/leadership` → 404 (HTTP 404 for https://cofoundy.dev/about/leadership); `https://cofoundy.dev/company/leadership` → 404 (HTTP 404 for https://cofoundy.dev/company/leadership); `https://cofoundy.dev/leadership` → 404 (HTTP 404 for https://cofoundy.dev/leadership); `https://cofoundy.dev/leadership-team` → 404 (HTTP 404 for https://cofoundy.dev/leadership-team); `https://cofoundy.dev/team` → 404 (HTTP 404 for https://cofoundy.dev/team); `https://cofoundy.dev/about/team` → 404 (HTTP 404 for https://cofoundy.dev/about/team) (+14 more)
- **AIDevGTM:** `https://gtmcofounder.com/about/leadership` → 404 (HTTP 404 for https://gtmcofounder.com/about/leadership); `https://gtmcofounder.com/company/leadership` → 404 (HTTP 404 for https://gtmcofounder.com/company/leadership); `https://gtmcofounder.com/leadership` → 404 (HTTP 404 for https://gtmcofounder.com/leadership); `https://gtmcofounder.com/leadership-team` → 404 (HTTP 404 for https://gtmcofounder.com/leadership-team); `https://gtmcofounder.com/team` → 404 (HTTP 404 for https://gtmcofounder.com/team); `https://gtmcofounder.com/about/team` → 404 (HTTP 404 for https://gtmcofounder.com/about/team) (+12 more)
- **the-penguins-club:** `https://the-penguins-club.github.io/bd-startups/about/leadership` → 404 (HTTP 404 for https://the-penguins-club.github.io/bd-startups…); `https://the-penguins-club.github.io/bd-startups/company/leadership` → 404 (HTTP 404 for https://the-penguins-club.github.io/bd-startups…); `https://the-penguins-club.github.io/bd-startups/leadership` → 404 (HTTP 404 for https://the-penguins-club.github.io/bd-startups…); `https://the-penguins-club.github.io/bd-startups/leadership-team` → 404 (HTTP 404 for https://the-penguins-club.github.io/bd-startups…); `https://the-penguins-club.github.io/bd-startups/team` → 404 (HTTP 404 for https://the-penguins-club.github.io/bd-startups…); `https://the-penguins-club.github.io/bd-startups/about/team` → 404 (HTTP 404 for https://the-penguins-club.github.io/bd-startups…) (+14 more)

**Structural limitations observed in the live data:**

- No company website is stored for **slay** (`product_hunt`), **Machine Learning Reply** (`arbeitnow`); no page can be fetched for them, so the pipeline reports `NOT_FOUND` rather than inventing a founder.
- `github` rows are often individual project pages rather than companies; a repository page usually has no leadership grid, which is reported as `NOT_FOUND`.
- No public, person-specific email was found in this sample. No address was guessed; `public_email` stays empty and `contact_status` falls back to `PROFILE_ONLY`, `CONTACT_FORM_AVAILABLE`, `UNVERIFIED_EMAIL` or `CONTACT_NOT_FOUND`.
- LinkedIn profile pages themselves are not fetched (automated access is blocked); profile URLs are `href`s present on the company's own page or on the YC founder card beside that person.
- The pipeline stores founder **and** executive contacts. Each row is labelled by its role text: 29 founder-role rows and 11 leadership-role rows. Advisors, board members and investors are rejected, not stored as founders.
- Every stored designation is adjacent to the person's name in the fetched evidence.
- Candidates correctly excluded as non-founder / non-leadership roles (engineers, advisors, customers, press-name variants): Airhart Aeronautics: **Soren Rademacher** (designation is not a leadership role); Airhart Aeronautics: **Suleyman Barthe-Sukhera** (designation is not a leadership role); Airhart Aeronautics: **Aravind Aanand** (designation is not a leadership role); Airhart Aeronautics: **Bridger Caicedo** (designation is not a leadership role); Airhart Aeronautics: **Lauren Saponaro** (designation is not a leadership role); Airhart Aeronautics: **Christian Ruiz** (designation is not a leadership role); Airhart Aeronautics: **Ben Diachun** (designation is not a leadership role); Airhart Aeronautics: **Jon Edwards** (designation is not a leadership role); Callbook AI: **Jon Xu** (designation is not a leadership role); Shape (ShapeScale): **Lilla Laczo** (designation is not a leadership role) ….
- Page chrome/navigation correctly rejected as people: Airhart Aeronautics: **Startup Jobs** (designation looks like page copy); Airweave: **Startup Jobs** (designation looks like page copy); Munito AI: **Startup Jobs** (designation looks like page copy); AirPair: **Startup Jobs** (designation looks like page copy); Callbook AI: **Startup Jobs** (designation looks like page copy); Shape (ShapeScale): **Startup Jobs** (designation looks like page copy) ….
- No candidate was dropped because a fetched page failed to name them.

### Pipeline improvements applied before this validation

1. **HTML decoding.** `strip_html` now uses `html.unescape`, so numeric and named entities (`Founder &#38; CEO`, `&#8220;Spin&#8221;`, `O&#x27;Donnell`) are decoded before matching. Page decoding tries UTF-8, the declared charset, then Windows-1252 instead of inserting replacement characters.
2. **Name extraction.** Matching is token-based and Unicode-aware: accents (`Andreï KLOCHKO`), middle initials (`R. Craig Bealmear`), apostrophes (`O'Donnell`) and a quoted nickname (`Siping “Spin” Wang` -> `Siping Wang`) no longer hide a real person.
3. **Registry recall.** YC company pages are parsed deterministically as structured founder cards (`/founders/{id}-{slug}`), so a model pass that returns only the first founder can no longer drop co-founders.
4. **Founder role preservation.** When the company page gives an operating title (`Chief Engineer, Platforms`) and the registry says `Founder`, the two are merged instead of demoting the person to leadership-only.
5. **Executive classification.** COO/CFO/CPO/CMO/CRO/CHRO/Chief-* roles now rank as leadership, while advisor/investor/board wording with no founder or executive term is rejected.
6. **Additional public sources.** When the company site contains no leadership signal, the pipeline follows company-owned newsroom/press/blog links from the homepage and searches those pages for people. Registry pages remain a separate third-party public source.
7. **Contact integrity.** Email and profile links are read from the person's own HTML block (or a page address whose local part names that person). Role mailboxes are never promoted to a personal address, and no address is constructed from a name.
8. **Retention policy.** A previously verified founder is never deleted because one pass failed to fetch or re-extract them. Rows are removed only on positive contradiction (a testimonial byline for another company, or an advisors/investors section).
9. **Accent-insensitive identity.** Name keys fold diacritics, so `Andreï KLOCHKO` and `Andrei Klochko`, or `Grégoire` and `Gregoire`, merge into one person instead of two rows.
10. **Precision guards.** Generic industry words no longer make a customer's company look like the startup (`Caitlin Morgan Insurance Services` is not `AI Insurance`), press/news pages are not treated as team pages, and a press-page name variant is folded into the primary-source founder rather than adding a second row.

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
- The harness selected startup names only; every founder attribute came from fetched pages (company site, company newsroom/press page, or the public YC registry card).
- A person is stored only when their name appears on a fetched page and the extracted role is a founder/executive role; role adjacency is graded separately (`designation_verification_status`). Matching is token-based and Unicode-aware, so HTML encoding, accents and quoted nicknames do not hide a name. Role phrases, leading articles, product titles, advisor/investor sections and testimonial bylines naming another company are rejected.
- Emails are only stored when published verbatim beside that person (or when the address's local part names them); no address is ever constructed from a name pattern.
- A previously verified founder is retained across a discovery miss; only positive contradicting evidence removes a pipeline-owned row.
- `NOT_FOUND` is recorded when no public founder is identifiable; no placeholder is created.

## 10. Appendix — execution log

```text
run_id=8a758868-a81f-424a-a614-529215cfe38e
started_at=2026-11-29T14:38:47.409743+00:00
provider=bynara model=gpt-6-luna embeddings=local-hash (set BYNARA_EMBEDDING_MODEL for remote embeddings) db=postgresql+psycopg
selected 20 startups
  yc_directory: quota=15 pool=88 -> Airhart Aeronautics, Airweave, Munito AI, AirPair, Callbook AI, Shape (ShapeScale), Aikido Technologies, Airbyte, AICE, Outschool, Airthium, FutureAdvisor, TetraScience, Oklo, AI Insurance
  github: quota=3 pool=16 -> cofoundy, AIDevGTM, the-penguins-club
  product_hunt: quota=1 pool=33 -> slay
  arbeitnow: quota=1 pool=69 -> Machine Learning Reply
[01] Airhart Aeronautics (132b0384-e9ae-4513-9f3c-f7ec5f1003cc) source=yc_directory website=https://www.airhartaero.com/
    pass 1: status=VERIFIED founders=3 created=0 updated=3 pages=5 fetches=25 llm_calls=1 fallbacks=0 17082 ms
    pass 2: status=VERIFIED founders=3 created=0 updated=3 pages=5 fetches=25 llm_calls=1 fallbacks=0 15852 ms
[02] Airweave (b85cdc97-8a48-4a63-8a18-7471c6fe1502) source=yc_directory website=https://airweave.ai
    pass 1: status=PARTIALLY_VERIFIED founders=2 created=0 updated=2 pages=4 fetches=22 llm_calls=1 fallbacks=0 9665 ms
    pass 2: status=PARTIALLY_VERIFIED founders=2 created=0 updated=2 pages=4 fetches=22 llm_calls=1 fallbacks=0 13086 ms
[03] Munito AI (ae3e5259-414f-47a1-bef7-406c157f3a07) source=yc_directory website=https://munito.ai
    pass 1: status=PARTIALLY_VERIFIED founders=1 created=0 updated=1 pages=3 fetches=22 llm_calls=1 fallbacks=0 27232 ms
    pass 2: status=PARTIALLY_VERIFIED founders=1 created=0 updated=1 pages=3 fetches=22 llm_calls=1 fallbacks=0 23886 ms
[04] AirPair (18fd1988-c120-49f3-a14a-0700d1e309a9) source=yc_directory website=http://airpair.com
    pass 1: status=PARTIALLY_VERIFIED founders=3 created=0 updated=3 pages=1 fetches=23 llm_calls=1 fallbacks=0 23557 ms
    pass 2: status=PARTIALLY_VERIFIED founders=3 created=0 updated=3 pages=1 fetches=23 llm_calls=1 fallbacks=0 20267 ms
[05] Callbook AI (9e9f0f97-1a03-42bc-a9f4-d05716b782f5) source=yc_directory website=https://callbook.ai
    pass 1: status=PARTIALLY_VERIFIED founders=2 created=0 updated=2 pages=3 fetches=24 llm_calls=1 fallbacks=0 27479 ms
    pass 2: status=PARTIALLY_VERIFIED founders=2 created=0 updated=2 pages=3 fetches=24 llm_calls=1 fallbacks=0 27282 ms
[06] Shape (ShapeScale) (7d53d31d-1c5d-410d-a179-4e58d618c342) source=yc_directory website=https://shapescale.com
    pass 1: status=VERIFIED founders=3 created=0 updated=3 pages=5 fetches=24 llm_calls=1 fallbacks=0 32141 ms
    pass 2: status=VERIFIED founders=3 created=0 updated=3 pages=5 fetches=24 llm_calls=1 fallbacks=0 31931 ms
[07] Aikido Technologies (28d1f9be-f1a8-453c-911a-e89f780d5485) source=yc_directory website=https://www.aikidotechnologies.com
    pass 1: status=VERIFIED founders=3 created=0 updated=3 pages=3 fetches=22 llm_calls=1 fallbacks=0 21910 ms
    pass 2: status=VERIFIED founders=3 created=0 updated=3 pages=3 fetches=22 llm_calls=1 fallbacks=0 13810 ms
[08] Airbyte (d52a0713-9af1-49ed-a7f4-a885953fbea2) source=yc_directory website=https://airbyte.com/
    pass 1: status=VERIFIED founders=2 created=0 updated=2 pages=5 fetches=24 llm_calls=1 fallbacks=0 19933 ms
    pass 2: status=VERIFIED founders=2 created=0 updated=2 pages=5 fetches=24 llm_calls=1 fallbacks=0 18358 ms
[09] AICE (88eed6e8-6b89-4dd6-905e-299d90329771) source=yc_directory website=https://aicepower.com
    pass 1: status=VERIFIED founders=2 created=0 updated=2 pages=5 fetches=23 llm_calls=1 fallbacks=0 23960 ms
    pass 2: status=VERIFIED founders=2 created=0 updated=2 pages=5 fetches=23 llm_calls=1 fallbacks=0 21533 ms
[10] Outschool (80ed0af0-f225-4bdb-84b4-9b15b615c1fa) source=yc_directory website=http://outschool.com
    pass 1: status=VERIFIED founders=2 created=0 updated=2 pages=2 fetches=23 llm_calls=1 fallbacks=0 26694 ms
    pass 2: status=VERIFIED founders=2 created=0 updated=2 pages=2 fetches=23 llm_calls=1 fallbacks=0 23347 ms
[11] Airthium (6225992a-808b-449d-a78a-99b7e15d2ee6) source=yc_directory website=http://www.airthium.com
    pass 1: status=VERIFIED founders=2 created=0 updated=2 pages=3 fetches=24 llm_calls=1 fallbacks=0 22314 ms
    pass 2: status=VERIFIED founders=2 created=0 updated=2 pages=3 fetches=24 llm_calls=1 fallbacks=0 10470 ms
[12] FutureAdvisor (cdd6fdbe-e204-460d-a6c5-8309c446f84d) source=yc_directory website=http://futureadvisor.com
    pass 1: status=PARTIALLY_VERIFIED founders=1 created=0 updated=1 pages=1 fetches=23 llm_calls=1 fallbacks=0 5971 ms
    pass 2: status=PARTIALLY_VERIFIED founders=1 created=0 updated=1 pages=1 fetches=23 llm_calls=1 fallbacks=0 7292 ms
[13] TetraScience (7fc5936f-ffc6-4c10-92a4-e40a814e7dd8) source=yc_directory website=https://www.tetrascience.com
    pass 1: status=VERIFIED founders=7 created=0 updated=7 pages=5 fetches=23 llm_calls=1 fallbacks=0 18508 ms
    pass 2: status=VERIFIED founders=7 created=0 updated=7 pages=5 fetches=23 llm_calls=1 fallbacks=0 10675 ms
[14] Oklo (9dfa80d3-00bb-431b-aa80-85c6fb29ab4d) source=yc_directory website=http://oklo.com
    pass 1: status=VERIFIED founders=6 created=0 updated=6 pages=6 fetches=26 llm_calls=1 fallbacks=0 31463 ms
    pass 2: status=VERIFIED founders=6 created=0 updated=6 pages=6 fetches=26 llm_calls=1 fallbacks=0 27744 ms
[15] AI Insurance (0e5b4abe-5966-44aa-a164-0240ebb91ce1) source=yc_directory website=https://www.aiinsurance.io
    pass 1: status=PARTIALLY_VERIFIED founders=1 created=0 updated=1 pages=7 fetches=28 llm_calls=1 fallbacks=0 32761 ms
    pass 2: status=PARTIALLY_VERIFIED founders=1 created=0 updated=1 pages=7 fetches=28 llm_calls=1 fallbacks=0 31701 ms
[16] cofoundy (dd020d46-7f93-431e-aaf3-6b946ae7538f) source=github website=https://cofoundy.dev
    pass 1: status=NOT_FOUND founders=0 created=0 updated=0 pages=1 fetches=21 llm_calls=1 fallbacks=0 12532 ms
    pass 2: status=NOT_FOUND founders=0 created=0 updated=0 pages=1 fetches=21 llm_calls=1 fallbacks=0 10180 ms
[17] AIDevGTM (0bdc78b8-0120-4736-921b-fc0b8de01bb2) source=github website=https://gtmcofounder.com
    pass 1: status=NOT_FOUND founders=0 created=0 updated=0 pages=5 fetches=23 llm_calls=1 fallbacks=0 21643 ms
    pass 2: status=NOT_FOUND founders=0 created=0 updated=0 pages=5 fetches=23 llm_calls=1 fallbacks=0 15748 ms
[18] the-penguins-club (ef311d3f-04c2-491f-b65a-3af1899f7046) source=github website=https://the-penguins-club.github.io/bd-startups/
    pass 1: status=NOT_FOUND founders=0 created=0 updated=0 pages=1 fetches=22 llm_calls=1 fallbacks=0 13026 ms
    pass 2: status=NOT_FOUND founders=0 created=0 updated=0 pages=1 fetches=22 llm_calls=1 fallbacks=0 6624 ms
[19] slay (63cc468c-7613-4f8b-a71b-050500c54fcf) source=product_hunt website=(none)
    pass 1: status=NOT_FOUND founders=0 created=None updated=None pages=0 fetches=0 llm_calls=0 fallbacks=0 1 ms
    pass 2: status=NOT_FOUND founders=0 created=None updated=None pages=0 fetches=0 llm_calls=0 fallbacks=0 1 ms
[20] Machine Learning Reply (64ad73d0-f49f-4b82-bb32-6b1a5e90fca2) source=arbeitnow website=(none)
    pass 1: status=NOT_FOUND founders=0 created=None updated=None pages=0 fetches=0 llm_calls=0 fallbacks=0 2 ms
    pass 2: status=NOT_FOUND founders=0 created=None updated=None pages=0 fetches=0 llm_calls=0 fallbacks=0 1 ms
persistence check: 40/40 founder rows re-read by ID in a new session
```
