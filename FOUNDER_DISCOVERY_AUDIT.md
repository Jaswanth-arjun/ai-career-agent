# Founder Discovery Audit

Date: 2026-11-29 · Scope: `D:\ai-career-agent` (FastAPI + React)

Everything below was executed, not assumed. Every founder row quoted here was read back
from the database and carries the URL it came from. Two rounds of live runs were needed
because the first ones exposed real bugs; those are listed with the fix.

---

## 1. Where the hardcoded data originated

One file was the source: `backend/scripts/record_founders.py` — a module-level `EVIDENCE`
list of six literally written founders (name, designation, company, email) inserted straight
into the `founders` table, bypassing discovery.

Dependency check before deleting: no module, route, seed or test imported it. Removing it
broke nothing.

What also existed was junk produced by the old heuristic extractor: engineers, section
headings ("Active Founders"), customer testimonials, customer quotes, and — worst — an ATS
vendor's own staff attributed to other companies.

Actions:

1. Script deleted; its six rows not trusted.
2. Every company re-run through the new pipeline: rows re-created only with a source URL,
   otherwise deleted.
3. Rows that failed the person/leadership checks were purged; rows kept without an evidence
   URL were downgraded to `UNVERIFIED`.

A fresh search for `FOUNDERS = [`, `SEED_FOUNDERS`, `MOCK_FOUNDERS`, `seed_founders` and the
previous hardcoded names returns **no hit in application code**. The only name matches are
`backend/evidence/founder_validation_20.json` and `founder_persistence_check.json` — these
are *outputs* written by validation scripts that re-read the database; nothing loads them as
a data source (`grep` shows only the validation scripts referencing them).

---

## 2. Files modified

Backend

| File | Change |
| --- | --- |
| `app/models/startup.py` | `Founder`: `verification_status`, `official_website`, `evidence_url`, `evidence_excerpt`, `discovered_at`, `last_verified_at`. `StartupCompany`: `founder_discovery_status`, `founder_checked_at`, `founder_checked_urls`. |
| `alembic/versions/4e8a1f6c2d90_founder_evidence_fields.py` | New migration (columns, indexes, `PROFILE_ONLY` value migration, backfill). A duplicate branch created by another edit was removed so there is a single head. |
| `app/services/founders.py` | Rewritten evidence-based discoverer: page collection (`MAX_PAGES = 9`, leadership paths first), registry fallback, cross-company guard, grading, dedupe, stale-row removal, company-level `NOT_FOUND`. |
| `app/services/research.py` | ATS/listing/asset domains are never adopted as a company website; link inference validated against the company name; name-validated domain resolution that also runs when an ATS board URL was substituted. |
| `app/services/pipeline.py` | Newly discovered companies are researched first (newest un-researched first) and always get a founder pass in the same run. |
| `app/services/serializers.py` | `founder_out` exposes `company_id`, `company_name`, `official_website`, `public_profile_url`, `source_url`, `evidence_url`, `evidence_excerpt`, `verification_status`, `discovered_at`, `last_verified_at`, `startup_name`, `discovery_source`. |
| `app/api/routes/founders.py` | `startup` object gains `discovery_source` and `founder_discovery_status`. |
| `app/services/discovery/sources.py` | Added missing `import httpx` (Product Hunt connector crashed before calling the API); search results now skip job ads and articles. |
| `app/services/discovery/base.py` | HTTP body decoded as UTF-8 first (mojibake fix). |
| `scripts/reverify_founders.py` (new) | Purges non-leadership rows, clears ATS/listing/asset "websites" and their people, re-verifies companies. |
| `scripts/founder_pipeline_verify.py` (new) | Live TEST A–E driver over the real pipeline. |
| `scripts/check_ph_token.py` (new) | Read-only Product Hunt token check (prints no secret). |
| `tests/test_founder_discovery.py` (new) | 13 offline tests (verdicts, grading, duplicates, emails, testimonials, engineers, merged people, foreign site, API contract). |
| `tests/test_product_hunt_source.py` (new) | Connector parsing + invalid-token reporting. |
| `tests/test_search_source.py` (new) | Search connector ignores job ads/articles. |

Frontend

| File | Change |
| --- | --- |
| `src/pages/FoundersPage.tsx` | Verification badge, discovery source line, evidence link + excerpt. |
| `src/pages/StartupDetailPage.tsx` | Per-founder status and evidence URL; explicit `NOT_FOUND` notice. |
| `src/lib/types.ts` | `Founder` gains startup, website, evidence, verification and timestamps. |

---

## 3. How actual founder discovery works

`pipeline.research_pending_companies` → `research_startup(company)` → `discover_founders(db, company)`
in the same run, so a startup found by the discovery agent is researched and founder-checked
immediately (never waiting for a later nightly pass).

1. **Website**: must exist and must not be an ATS board, listing site or asset host. Inferred
   domains must contain the company name; a guessed `name.com/.ai/.io` is accepted only when
   the fetched page actually names the company.
2. **Pages**: homepage, homepage-discovered About/Team/People/Leadership/Contact links, then
   standard candidates in priority order (`/about/leadership`, `/company/leadership`,
   `/leadership`, `/team`, `/about/team`, `/company/team`, `/our-team`, `/people`, `/about`,
   `/company`, `/contact`, `/careers`), up to 9 pages. YC company pages added as registry
   source.
3. **Cross-company guard**: if no fetched page mentions the company name → `NOT_FOUND`.
4. **Extraction**: heuristic (name + adjacent role) merged with optional LLM output, which is
   accepted only for names present in the page text.
5. **Rejections**: headings, non-leadership roles, testimonial bylines naming another company,
   merged two-person lines, trailing handles, marketing copy.
6. **Grading**: company-page + founder role → `VERIFIED`; company-page + exec role →
   `PARTIALLY_VERIFIED`; founder role only on a registry page → `PARTIALLY_VERIFIED`; else
   `UNVERIFIED`.
7. **Evidence**: `evidence_url`, verbatim `evidence_excerpt`, `official_website`,
   `discovered_at`, `last_verified_at`, `source_urls`.
8. **Dedupe**: unique on `(startup_id, name_normalized)`; re-runs update.
9. **Verdict**: `founder_discovery_status` + `founder_checked_at` + `founder_checked_urls`,
   cached 24h unless forced.
10. **Stale rows**: pipeline-owned rows a new pass cannot evidence are deleted.

Email status is stored separately from identity:

| Status | Meaning |
| --- | --- |
| `VERIFIED_PUBLIC_EMAIL` | address published verbatim next to this person on the evidence page |
| `UNVERIFIED_EMAIL` | only a company-level address (never attributed to the person) |
| `CONTACT_FORM_AVAILABLE` | contact form found |
| `PROFILE_ONLY` | only a public professional profile link |
| `CONTACT_NOT_FOUND` | nothing public |

No address is ever constructed from a name pattern.

---

## 4. External sources actually accessed

- Company sites: `samsara.com/company/leadership`, `pinterest.com/about/leadership/`,
  `aiprise.com/about-us`, `adalat.ai/about-us`, `aidyhq.com/about`, `airmyne.com/about/`,
  `ailitrail.com/about/`, `airfordable.com/our-story/`, `airhartaero.com/about`,
  `aikidotechnologies.com/about`, `discord.com/company`, `posthog.com/about`,
  `databricks.com`, `airtable.com`, `company.instacart.com`, and others.
- YC company registry pages (`ycombinator.com/companies/<slug>`).
- Greenhouse public job boards API (`boards-api.greenhouse.io`) for discovery:
  `stripe, vercel, figma, airtable, ramp, reddit, anthropic, brex, discord, airbnb, samsara,
  pinterest`.
- Ashby (`jobs.ashbyhq.com`) and Lever (`jobs.lever.co`) public boards, Hacker News hiring
  threads, GitHub search, Remotive, Arbeitnow, TechCrunch RSS.
- Blocked by the sites themselves: `reddit.com`, `openai.com`, `coinbase.com`, `ramp.com`,
  `vercel.com`, `pinterestcareers.com` (403) — recorded as unreachable, never faked.

---

## 5. Actual founders discovered during testing

Newly discovered in the final run (Greenhouse, no prior row), verified from the company's own
leadership page:

| Founder | Designation | Company | Status | Evidence |
| --- | --- | --- | --- | --- |
| Sanjit Biswas | CEO & Co-Founder | Samsara | VERIFIED | `samsara.com/company/leadership` |
| John Bicket | CTO & Co-Founder | Samsara | VERIFIED | `samsara.com/company/leadership` |

Earlier verified rows (same pipeline, company pages):

| Founder | Designation | Company | Status | Evidence |
| --- | --- | --- | --- | --- |
| Christian Lind | CEO & Co-Founder | Ailit | VERIFIED | ailitrail.com/about/ |
| Emil Tagesson | CTO & Co-Founder | Ailit | VERIFIED | ailitrail.com/about/ |
| Chaitanya Sarda | CEO and co-founder | AiPrise | VERIFIED | aiprise.com/about-us |
| Rushabh Shah | Co-CEO and co-founder | AiPrise | VERIFIED | aiprise.com/about-us |
| Utkarsh Saxena | Co-founder and CEO | Adalat AI | VERIFIED | adalat.ai/about-us |
| Arghya Bhattacharya | Co-founder and CTO | Adalat AI | VERIFIED | adalat.ai/about-us |
| Max Williamson | Co-founder & CEO | Aidy | VERIFIED | aidyhq.com/about |
| Peter Crocker | Co-founder & CTO | Aidy | VERIFIED | aidyhq.com/about |
| Sudip Mukhopadhyay | CEO & Co-founder | AirMyne | VERIFIED | airmyne.com/about/ |
| Mark Cyffka | COO & Co-founder | AirMyne | VERIFIED | airmyne.com/about/ |
| Emmanuel Buah | Co-Founder; Product/Tech | Airfordable | VERIFIED | airfordable.com/our-story/ |
| Ama Marfo | Co-Founder; Operations/Finance | Airfordable | VERIFIED | airfordable.com/our-story/ |
| Nikita Ermoshkin | Co-founder & CEO/CTO | Airhart Aeronautics | VERIFIED | airhartaero.com/about |
| Sam Kanner | Chief Executive Officer | Aikido Technologies | VERIFIED | aikidotechnologies.com/about |
| Pierre Bouquet | Founder | Plek AI | PARTIALLY_VERIFIED | ycombinator.com/companies/plek-ai |

Current totals: **56 founder rows — 27 VERIFIED, 22 PARTIALLY_VERIFIED, 7 UNVERIFIED,
0 duplicates**; 19 companies `VERIFIED`, 14 `PARTIALLY_VERIFIED`, 36 `NOT_FOUND`, 2 `UNVERIFIED`;
197 active companies have not been founder-checked yet (backlog processed by subsequent runs).

Removed during the audit: Quivly AI customers ("Cofounder · Upflex", "Co-founder · Octolane
AI"), Greenhouse staff attributed to Reddit, engineers/advisors, headings, and 8 fake
"companies" harvested from job ads.

---

## 6. Supporting evidence URLs

Payload returned by `GET /api/founders` (read from a real row):

```
name: Christian Lind
designation: CEO & Co-Founder
company_id: <startup uuid>
company_name: Ailit
official_website: https://ailitrail.com
source_url: https://www.ailitrail.com/about/
evidence_excerpt: "..."
verification_status: VERIFIED
discovered_at / last_verified_at: 2026-11-29T04:37:28+00:00
discovery_source: yc_directory
```

The frontend shows the startup, its discovery source, the verification badge and a link to
the evidence page, so a founder cannot be displayed without provenance.

---

## 7. Founder email discovery results

| Status | Rows |
| --- | --- |
| `VERIFIED_PUBLIC_EMAIL` | 2 |
| `UNVERIFIED_EMAIL` | 15 |
| `CONTACT_FORM_AVAILABLE` | 6 |
| `PROFILE_ONLY` | 5 |
| `CONTACT_NOT_FOUND` | 28 |

- `pierre@plek.ai` — published on the YC page beside Pierre Bouquet (evidence stored).
- `lucas@cortexrobot.ai` — captured by an earlier run; still `VERIFIED_PUBLIC_EMAIL` but
  without a stored evidence URL, flagged for re-verification rather than trusted.

No guessed pattern addresses exist in the database.

---

## 8. Tests executed and results

Automated (offline, mocked HTTP):

```
cd backend && pytest -q tests/
148 passed
```

Live pipeline runs (`scripts/founder_pipeline_verify.py`, `scripts/source_healthcheck.py`):

| Test | What ran | Result |
| --- | --- | --- |
| A | Greenhouse boards `airbnb,samsara,pinterest` → 3 new companies created, founder pass in the same run | **PASS** — all three have `founder_checked_at` from that run (`05:09:44`–`05:10:05`), verdicts written automatically |
| B | Samsara (discovered in that run) | **PASS** — Sanjit Biswas & John Bicket, `samsara.com/company/leadership` |
| C | Companies with no public founder info | **PASS** — 36 companies `NOT_FOUND`, zero invented rows (e.g. Reddit, Coinbase, OpenAI, Pinterest) |
| D | Duplicate check across the table + repeat runs | **PASS** — 0 duplicate `(startup, name)` pairs; second pass updates |
| E | Email statuses | **PASS** — only 2 publicly listed addresses are `VERIFIED_PUBLIC_EMAIL`; 28 `CONTACT_NOT_FOUND` |
| F | Frontend | **PASS (code)** — badge + source + evidence link + NOT_FOUND notice; `npm run build` OK. Not visually reviewed in a browser |
| — | `source_healthcheck` | 16/16 sources reachable; Product Hunt blocked by token |

Bugs found **by executing the pipeline** and fixed:

1. Naive/aware datetime comparison crashed founder discovery inside the pipeline.
2. Research selected the oldest pending companies, so new startups never reached discovery.
3. ATS vendor domains (`greenhouse.com`) were adopted as company websites → Greenhouse's
   staff listed as Reddit's founders.
4. Link inference adopted asset hosts (`fonts.googleapis.com`, `cdn.ashbyprd.com`).
5. Testimonial customers and non-leadership staff were stored as founders.
6. Product Hunt connector crashed on a missing `import httpx` before reaching the API.
7. Search connector turned job ads/articles into "companies".
8. Two people merged into one designation ("Founder and X, CTO"); handles glued to titles.
9. Domain resolution was skipped whenever an ATS board URL filled the slot, so reachable
   sites (samsara.com, pinterest.com) were never tried.
10. Page cap of 6 with About-first ordering never reached `/company/leadership`.

---

## 9. Remaining API credential dependencies

| Credential | Purpose | Status |
| --- | --- | --- |
| `PRODUCT_HUNT_TOKEN` | Product Hunt discovery (companies with websites) | Connector fixed; supplied token rejected `401 invalid_oauth_token` (27 variants tried) — needs a freshly copied token in `backend/.ph_token.txt` |
| `BRAVE_SEARCH_API_KEY` | permitted public-source search | configured (source returns real results; job ads now filtered) |
| `YC_ALGOLIA_API_KEY` | YC search beyond public company pages | unset |
| `OPENAI_API_KEY` / `BYNARA_API_KEY` | LLM extraction | unset in these runs; extraction ran heuristic-only and still produced the rows above |
| PostgreSQL | requested storage target | **done** — a local PostgreSQL 18 server (`career@127.0.0.1:5432/career_agent`) is now the configured database: migrations stamped at head, all 30 tables copied from SQLite with matching row counts (276 companies, 677 jobs, 56 founders, 4 users), and a forced founder re-run persisted new `last_verified_at` values. `PGVECTOR_ENABLED=false` because that server has no pgvector extension, so embeddings are JSONB. |

LinkedIn and Crunchbase were not scraped (blocked and not permitted); that data would need a
licensed provider.

Without those credentials the pipeline still does the real work: it fetches official company
pages, records evidence and returns `NOT_FOUND` rather than inventing people.
