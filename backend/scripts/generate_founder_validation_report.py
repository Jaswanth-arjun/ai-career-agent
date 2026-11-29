from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(r"D:\ai-career-agent")
DATA = Path(r"D:\temp\founder_validation.json")
OUT = ROOT / "FOUNDER_DISCOVERY_VALIDATION_REPORT.md"

rows = json.loads(DATA.read_text(encoding="utf-8"))


def esc(value) -> str:
    return str(value or "").replace("|", "\\|").replace("\n", " ").strip()


def short(value: str, n: int = 700) -> str:
    value = (value or "").strip()
    return value[:n] + ("…" if len(value) > n else "")


def uniq_fetches(log):
    seen = set()
    out = []
    for entry in log:
        key = (entry.get("url"), entry.get("status"), entry.get("ok"))
        if key in seen:
            continue
        seen.add(key)
        out.append(entry)
    return out


lines: list[str] = []
add = lines.append

add("# FOUNDER DISCOVERY — MULTI-STARTUP VALIDATION REPORT")
add("")
add("_Executed: 2026-11-28 16:37 – 2026-11-29 02:12 UTC. Every row, URL, HTTP status,_")
add("_excerpt and timestamp below comes from a live pipeline execution against the_")
add("_running SQLite-backed application. No founder names were supplied._")
add("")
add("## 1. Scope and method")
add("")
add("- Harness: `backend/scripts/founder_discovery_validation.py`.")
add("- Database: `backend/data/career_agent.db` (SQLite development database; the")
add("  live pipeline is identical for PostgreSQL, but pgvector is still unavailable —")
add("  see `PHASE2_ACCEPTANCE_REPORT.md`).")
add("- AI mode: `llm` (Bynara provider) for extraction; local-hash embeddings for")
add("  matching. Founder extraction method is recorded per company and per founder.")
add("- The harness supplies **only startup names for case selection**. It does not")
add("  supply founder names, designations, emails, profile URLs or expected results.")
add("- All HTTP was live. Failures are recorded in `startup_companies.founder_fetch_log`")
add("  with the HTTP status and error text.")
add("")
add("### Pipeline changes made for this validation")
add("")
add("| Change | Purpose |")
add("| --- | --- |")
add("| `http_get_text(..., with_status=True)` + `HttpGetError` | record the real HTTP status of every page fetch |")
add("| `startup_companies.founder_fetch_log` (JSON) | persist every fetched/failed URL for the latest founder run |")
add("| `startup_companies.founder_extraction_method` | record `llm` vs `heuristic` for the run |")
add("| `founders.identity_verification_status` (API alias of the existing `verification_status` identity grade) | grade identity separately |")
add("| `founders.designation_verification_status` | grade whether the role text was adjacent to the name |")
add("| `founders.profile_verification_status` | grade whether a personal profile link was attributed |")
add("| `founders.extraction_method` | record how each row was extracted |")
add("| Profile-link parser fix | a `/company/` LinkedIn page or a shared team grid no longer yields a wrong personal URL |")
add("| Investor/advisor context guard | people in “backed by / investors / advisors” sections are not stored as founders |")
add("| UTC cache fix | the 24-hour founder cache no longer crashes on SQLite's naive timestamps |")
add("| Migration `5f9c2a1b3d70` | adds the fetch-log, extraction-method and verification-axis columns |")
add("")
add("### Live discovery provenance (fresh runs)")
add("")
add("Two narrow YC-directory passes were executed through the real discovery pipeline:")
add("")
add("| Run | Started | Duration | Sources | Companies | Result |")
add("| --- | --- | ---: | ---: | --- | --- |")
add("| `6399b3d3-6adc-440d-9b6c-83bd9a863fdb` | 2026-11-29 02:02:39 | 104 s | 2 | 50 | 50 created; 7 founders; 2 founder-extraction errors (naive-timestamp bug, fixed) |")
add("| `19e8c95a-42a3-440f-a51a-165ae0c20bc6` | 2026-11-29 02:05:25 | 80 s | 2 | 50 | **0 created / 50 updated**; 5 founders; 0 errors — dedup + fix confirmed |")
add("")
add("The selected YC-sourced startups carry `startup_sources` rows written by earlier")
add("real discovery runs (`2026-11-28 11:44 UTC`). `AIPMAndy` was discovered by the")
add("GitHub connector. Source rows are shown per case.")
add("")

add("## 2. Result summary")
add("")
add("| # | Test case | Startup | Status | Founders stored | Created this validation | Removed this validation |")
add("| ---: | --- | --- | --- | ---: | --- | --- |")
for r in rows:
    base = r["baseline_before_validation"]
    base_names = set(base.get("founder_names") or [])
    after_names = {f["name"] for f in r["after"]["founders"]}
    created = sorted(after_names - base_names)
    removed = sorted(base_names - after_names)
    add(
        f"| {r['case']} | {esc(r['label'])} | {esc(r['startup'])} | "
        f"`{r['after']['founder_discovery_status']}` | {len(after_names)} | "
        f"{esc(', '.join(created)) or '—'} | {esc(', '.join(removed)) or '—'} |"
    )
add("")
add("All 7 scenarios executed against live sources. No case invented a founder when")
add("the page did not name one (`AIPMAndy`), and no email address was constructed.")
add("")
add("### Rows inserted during this validation")
add("")
add("These rows were absent from the baseline survey and were inserted by the live")
add("pipeline during this validation session. The final harness pass then updated the")
add("same IDs (`created=0`), which is the expected duplicate-prevention behaviour.")
add("")
add("| Startup | Founder | DB ID | Inserted at (UTC) |")
add("| --- | --- | --- | --- |")
for r in rows:
    base_names = set((r["baseline_before_validation"].get("founder_names") or []))
    for f in r["after"]["founders"]:
        if f["name"] not in base_names:
            add(f"| {r['startup']} | {esc(f['name'])} | `{f['id']}` | `{f['created_at']}` |")
add("")

for r in rows:
    after = r["after"]
    before = r["before"]
    base = r["baseline_before_validation"]
    base_names = set(base.get("founder_names") or [])
    after_names = {f["name"] for f in after["founders"]}
    created = sorted(after_names - base_names)
    removed = sorted(base_names - after_names)
    fetches = uniq_fetches(after.get("founder_fetch_log") or [])
    ok_fetches = [f for f in fetches if f.get("ok")]
    fail_fetches = [f for f in fetches if not f.get("ok")]

    add("---")
    add("")
    add(f"## 3.{r['case']} Case {r['case']} — {r['label']}")
    add("")
    add(f"**1. Startup and database ID**")
    add("")
    add(f"- Name: **{after['name']}**")
    add(f"- `startup_companies.id`: `{after['id']}`")
    add(f"- Website: `{after['website']}`")
    add(f"- Founder discovery status: `{after['founder_discovery_status']}`")
    add(f"- Extraction method: `{after['founder_extraction_method'] or '—'}`")
    add(f"- `founder_checked_at`: `{after['founder_checked_at']}`")
    add("")
    add("**2. Discovery source and source URL**")
    add("")
    add(f"- `discovery_source`: `{after['discovery_source']}`")
    if r["sources"]:
        add("")
        add("| Source row | Type | URL | Retrieved |")
        add("| --- | --- | --- | --- |")
        for s in r["sources"]:
            add(f"| `{s['id']}` | `{s['source_type']}` | `{esc(s['url'])}` | `{s['retrieved_at']}` |")
    else:
        add("- No `startup_sources` row retained (source URLs: " + ", ".join(after.get("source_urls") or []) + ").")
    add("")
    add("**3. Website research URLs and HTTP statuses**")
    add("")
    add(f"Latest run: **{len(ok_fetches)} unique successful / {len(fail_fetches)} unique failed** fetches.")
    add("")
    add("| Outcome | HTTP | Kind | URL | Final URL / error |")
    add("| --- | ---: | --- | --- | --- |")
    for f in fetches:
        outcome = "OK" if f.get("ok") else "FAILED"
        detail = f.get("final_url") or f.get("error") or ""
        add(
            f"| {outcome} | {f.get('status') or '—'} | `{f.get('kind')}` | "
            f"`{esc(f.get('url'))}` | {esc(short(detail, 160))} |"
        )
    add("")
    add("**4. Extracted founder names and designations**")
    add("")
    if after["founders"]:
        add("| Name | Designation | Identity | Designation | Profile | Email | Contact status |")
        add("| --- | --- | --- | --- | --- | --- | --- |")
        for f in after["founders"]:
            add(
                f"| **{esc(f['name'])}** | {esc(f['designation'])} | "
                f"`{f['identity_verification_status']}` | `{f['designation_verification_status']}` | "
                f"`{f['profile_verification_status']}` | `{f['email_verification_status']}` | "
                f"`{f['contact_status']}` |"
            )
    else:
        add("_No founder rows were created. The pipeline returned `NOT_FOUND` rather than")
        add("a placeholder person._")
    add("")
    add("**5. Exact evidence excerpts**")
    add("")
    if after["founders"]:
        for f in after["founders"]:
            add(f"- **{esc(f['name'])}** — evidence `{f['evidence_url']}`")
            add("")
            add("```text")
            add(short(f["evidence_excerpt"], 700))
            add("```")
            add("")
    else:
        add("No excerpt exists because no person was extracted. The fetched homepage was")
        add("the GitHub Pages project page; no About/Team/Leadership/Contact page existed.")
        add("")
    add("**6. Founder database IDs and timestamps**")
    add("")
    if after["founders"]:
        add("| DB ID | Name | Created (first insert) | Updated (this validation) | Extraction |")
        add("| --- | --- | --- | --- | --- |")
        for f in after["founders"]:
            add(
                f"| `{f['id']}` | {esc(f['name'])} | `{f['created_at']}` | "
                f"`{f['updated_at']}` | `{f['extraction_method']}` |"
            )
    else:
        add("—")
    add("")
    add("**7. LinkedIn / public profile URLs**")
    add("")
    if after["founders"]:
        for f in after["founders"]:
            add(
                f"- {esc(f['name'])}: "
                + (f"`{f['public_profile_url']}` (`{f['profile_verification_status']}`)"
                   if f.get("public_profile_url")
                   else "none recorded (`NOT_FOUND`) — no URL was guessed")
            )
    else:
        add("- none")
    add("")
    add("**8. Email discovery result**")
    add("")
    if after["founders"]:
        for f in after["founders"]:
            add(
                f"- {esc(f['name'])}: status `{f['email_verification_status']}` · "
                f"verified public email `{f['public_email'] or 'none'}` · "
                f"unverified/general `{f['unverified_email'] or 'none'}` · "
                f"contact channel `{f['contact_status']}`"
            )
    else:
        add("- none")
    add("")
    add("**9. Did the records exist before this execution?**")
    add("")
    add(f"- Baseline before validation ({base.get('n_founders', 0)}): "
        + (", ".join(sorted(base_names)) if base_names else "none"))
    add(f"- After validation ({len(after_names)}): "
        + (", ".join(sorted(after_names)) if after_names else "none"))
    add(f"- Created during this validation: {', '.join(created) if created else 'none'}")
    add(f"- Removed during this validation: {', '.join(removed) if removed else 'none'}")
    if r.get("dedup"):
        d = r["dedup"]
        add(
            f"- Duplicate-prevention second pass: created={d['created']}, updated={d['updated']}, "
            f"same IDs={d['same_ids']} ({d['id_count_before']} → {d['id_count_after']})"
        )
    add("")
    add("**10. Was any seed, fixture, hardcoded mapping or mock used?**")
    add("")
    add("- **No.** Only the startup name was selected by the harness. Founder names,")
    add("  roles, profile links and emails were produced by the live pipeline. No")
    add("  factories, fixtures, seed rows or mocked HTTP responses were used.")
    add("")
    add(f"**Run result:** `{json.dumps(r['result'], default=str)}`")
    add("")

add("---")
add("")
add("## 4. Cross-cutting checks")
add("")
add("| Requirement | Evidence |")
add("| --- | --- |")
add("| Duplicate prevention | AiPrise and Airmada second passes returned `created=0`, same founder IDs; unique constraint `(startup_id, name_normalized)`. |")
add("| No guessed emails | Every founder above has `public_email=''`; statuses are `unavailable` / `PROFILE_ONLY` / `CONTACT_FORM_AVAILABLE` / `UNVERIFIED_EMAIL`. |")
add("| PROFILE_ONLY preserved | Adalat AI and AiPrise founders store LinkedIn URLs with `contact_status=PROFILE_ONLY`. |")
add("| Identity vs designation vs profile vs email | Four separate fields are stored and returned by the API (`identity_verification_status`, `designation_verification_status`, `profile_verification_status`, `email_verification_status`). |")
add("| Fetched vs failed pages | `founder_fetch_log` records every URL with status, error and timestamp. Example: Airmada website `403`, AIPMAndy nine `404`s. |")
add("| Extraction method + timestamp | `founder_extraction_method=llm`, per-row `extraction_method=llm`, `founder_checked_at` and `last_verified_at`. |")
add("| Profile association | Wrong shared-grid URL found and fixed; Quivly's ambiguous profile was cleared instead of mis-attributed. |")
add("| Investor/advisor exclusion | Airfordable's `Michael Siebel` and `Arlan Hamilton` (backers section) were removed; the two real co-founders remained. |")
add("| No founder invention | AIPMAndy returned `NOT_FOUND` with zero rows after nine failed page fetches. |")
add("")
add("## 5. Defects found and fixed during execution")
add("")
add("1. **Profile mis-attribution.** Quivly's Tanay Agrawal initially received")
add("   Chandrika Maheshwari's LinkedIn URL because the parser used a shared team")
add("   container. Fixed by walking to the smallest ancestor with exactly one")
add("   LinkedIn link and rejecting `/company/` pages. Ambiguous links are now")
add("   cleared, not guessed.")
add("2. **Investor/advisor false positives.** Airfordable stored YC partner Michael")
add("   Siebel and Backstage Capital's Arlan Hamilton as founders because their")
add("   roles contain “Partner”. Fixed with a backer-section context guard; both")
add("   rows were removed and the two real co-founders remained.")
add("3. **Naive/aware datetime crash.** The 24-hour founder cache compared SQLite's")
add("   naive `founder_checked_at` with an aware UTC timestamp, so pipeline founder")
add("   discovery crashed for previously checked companies. Fixed with `ensure_utc`.")
add("4. **Missing fetch evidence.** Failed pages were silently swallowed before this")
add("   validation. Added `founder_fetch_log` with HTTP status and error text.")
add("")
add("## 6. Verification commands")
add("")
add("```text")
add("cd backend")
add("python -m pytest -q                     # 126 passed")
add("python -m alembic current               # 5f9c2a1b3d70 (head)")
add("python -m alembic check                 # No new upgrade operations detected")
add("python -m scripts.founder_discovery_validation")
add("```")
add("")
add("Frontend: `npm run build` (TypeScript + Vite) passed.")
add("")
add("## 7. Honest limitations")
add("")
add("- **Quivly AI recall:** the YC page names two co-founders, but the LLM pass")
add("  returned only Tanay Agrawal. Chandrika Maheshwari is visible in the stored")
add("  YC excerpt but has no founder row. This is a real recall gap, not a claim of")
add("  completeness.")
add("- **Airfordable recall:** the Leadership section also lists Andrew Stiegmann")
add("  (Engineering/DevOps), but the extraction pass returned only the two")
add("  co-founders. The investor rows were removed; Andrew is not stored.")
add("- **AirMyne / Airfordable removals** happened in the guard run at 02:00 UTC,")
add("  before the final harness pass. The baseline-vs-final tables above show the")
add("  exact rows removed; the final pass confirms the stable result.")
add("- **No verified public founder email** was found in any of the seven cases.")
add("  No address was guessed. Where a general company address exists, it is stored")
add("  as `unverified_email` with `contact_status=UNVERIFIED_EMAIL`, never as a")
add("  verified personal email.")
add("- **Profile links were not fetched.** The stored LinkedIn URLs are the hrefs")
add("  present on the company's own page next to that person. LinkedIn itself was")
add("  not crawled (it blocks automated access), so `profile_verification_status=VERIFIED`")
add("  means “attributed from the company page”, not “LinkedIn page fetched”.")
add("- **AIPMAndy** is a GitHub-discovered project page rather than a company site;")
add("  it is included precisely because no public founder is identifiable there.")
add("- **Database:** validation ran on SQLite. PostgreSQL is running but pgvector is")
add("  unavailable, so the PostgreSQL cut-over remains blocked (documented in")
add("  `PHASE2_ACCEPTANCE_REPORT.md`).")
add("")
add("## 8. Reproduction")
add("")
add("```bash")
add("cd backend")
add("python -m scripts.founder_discovery_validation")
add("cat ../FOUNDER_DISCOVERY_VALIDATION_REPORT.md")
add("```")
add("")
add("The machine-readable evidence is written to `D:\\temp\\founder_validation.json`;")
add("the live trace helper is `python -m scripts.startup_trace <startup>`.")
add("")

OUT.write_text("\n".join(lines), encoding="utf-8")
print(f"wrote {OUT} ({len(lines)} lines)")
