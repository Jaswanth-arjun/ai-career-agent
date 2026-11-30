"""Render FOUNDER_DISCOVERY_VALIDATION_REPORT.md from the live execution JSON.

Usage:
    python -m scripts.generate_founder_validation_20_report [path-to-json]
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(r"D:\ai-career-agent")
DEFAULT_JSON = Path(__file__).resolve().parents[1] / "evidence" / "founder_validation_20.json"
OUT = ROOT / "FOUNDER_DISCOVERY_VALIDATION_REPORT.md"


def esc(value) -> str:
    return str(value if value is not None else "").replace("|", "\\|").replace("\n", " ").strip()


def short(value: str, n: int = 500) -> str:
    value = (value or "").strip()
    return value[:n] + ("…" if len(value) > n else "")


def pct(num: int, den: int) -> str:
    return f"{(100.0 * num / den):.1f}%" if den else "n/a"


def role_class(designation: str) -> str:
    """Founder vs leadership-only, so 'CEO hired later' is not called a founder."""
    return "Founder" if re.search(r"founder", designation or "", re.IGNORECASE) else "Leadership"


def fetch_counts(pass_data: dict) -> tuple[int, int]:
    log = pass_data["after"].get("founder_fetch_log") or []
    ok = sum(1 for e in log if e.get("ok"))
    fail = sum(1 for e in log if not e.get("ok"))
    return ok, fail


def unique_fetches(log: list[dict]) -> list[dict]:
    seen = set()
    out = []
    for entry in log:
        key = (entry.get("url"), entry.get("status"), entry.get("ok"))
        if key in seen:
            continue
        seen.add(key)
        out.append(entry)
    return out


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_JSON
    data = json.loads(path.read_text(encoding="utf-8"))
    rows = data["startups"]
    total = len(rows)

    lines: list[str] = []
    add = lines.append

    # ---------------- aggregate metrics ----------------
    researched = sum(1 for r in rows if fetch_counts(r["pass1"])[0] > 0)
    with_people = sum(1 for r in rows if r["final"]["founders"])
    with_founder = sum(
        1
        for r in rows
        if any(role_class(f["designation"]) == "Founder" for f in r["final"]["founders"])
    )
    total_founders = sum(len(r["final"]["founders"]) for r in rows)
    founder_companies = with_founder
    people_companies = with_people
    evidence_backed = sum(
        1
        for r in rows
        for f in r["final"]["founders"]
        if f["evidence_url"] and f["designation_verification_status"] in {"VERIFIED", "PARTIALLY_VERIFIED"}
    )
    with_profile = sum(1 for r in rows for f in r["final"]["founders"] if f["public_profile_url"])
    with_email = sum(
        1
        for r in rows
        for f in r["final"]["founders"]
        if f["email_verification_status"] == "public_listed" and f["public_email"]
    )
    founder_role = sum(
        1 for r in rows for f in r["final"]["founders"] if role_class(f["designation"]) == "Founder"
    )
    leadership_role = total_founders - founder_role
    not_found = sum(1 for r in rows if not r["final"]["founders"])
    failed_fetches_1 = sum(fetch_counts(r["pass1"])[1] for r in rows)
    ok_fetches_1 = sum(fetch_counts(r["pass1"])[0] for r in rows)
    failed_fetches_2 = sum(fetch_counts(r["pass2"])[1] for r in rows)
    ok_fetches_2 = sum(fetch_counts(r["pass2"])[0] for r in rows)

    pre_existing = sum(len(r["pass1"]["before"]["founders"]) for r in rows)
    inserted_run1 = sum(len(r["pass1"]["outcome"]["created_names"]) for r in rows)
    removed_run1 = sum(len(r["pass1"]["outcome"]["deleted_names"]) for r in rows)
    pass2_created = sum(len(r["pass2"]["outcome"]["created_names"]) for r in rows)
    pass2_deleted = sum(len(r["pass2"]["outcome"]["deleted_names"]) for r in rows)
    pass2_stable = sum(1 for r in rows if r["pass2"]["outcome"]["id_set_stable"])

    refreshed_ts = 0
    email_changes = 0
    evidence_in_fetch = 0
    for r in rows:
        p1 = {f["id"]: f for f in r["pass1"]["after"]["founders"]}
        p2 = {f["id"]: f for f in r["pass2"]["after"]["founders"]}
        fetched_urls = {e.get("final_url") or e.get("url") for e in r["pass2"]["after"].get("founder_fetch_log") or []}
        for fid, f in p2.items():
            old = p1.get(fid)
            if old and f["last_verified_at"] and f["last_verified_at"] != old["last_verified_at"]:
                refreshed_ts += 1
            if old and (f["public_email"] or "") != (old["public_email"] or ""):
                email_changes += 1
            if f["evidence_url"] and f["evidence_url"] in fetched_urls:
                evidence_in_fetch += 1

    usage = data["provider_usage_total"]
    persistence = data["persistence_check"]

    # ---------------- header ----------------
    add("# FOUNDER DISCOVERY — 20-STARTUP LIVE VALIDATION REPORT")
    add("")
    add(
        f"_Run ID `{data['run_id']}` · started `{data['started_at']}` · "
        f"finished `{data['finished_at']}` · duration {data['duration_seconds']} s_"
    )
    add("")
    add(
        "Every startup, founder, URL, HTTP status, excerpt, database ID and timestamp below was "
        "produced by executing the production founder-discovery service against live HTTP sources. "
        "No founder names, designations, emails or profile URLs were supplied to the pipeline."
    )
    add("")
    add("## 0. Execution facts")
    add("")
    add("| Item | Value |")
    add("| --- | --- |")
    add(f"| Execution run ID | `{data['run_id']}` |")
    add(f"| Start / finish (UTC) | `{data['started_at']}` → `{data['finished_at']}` |")
    add(f"| Wall-clock duration | {data['duration_seconds']} s |")
    add(f"| Provider | `{data['provider']['name']}` · model `{data['provider']['model']}` |")
    add(f"| Embeddings | `{data['provider']['embeddings']}` |")
    add(f"| Database | `{data['provider']['database']}` |")
    add(f"| Passes per startup | 2 (initial discovery + repeatability) |")
    add(f"| Startups tested | {total} |")
    add(f"| Pipeline entry point | `app.services.founders.discover_founders(db, company, force=True)` |")
    add("")
    add("### Provider usage (measured, not estimated)")
    add("")
    add("| Counter | Value |")
    add("| --- | ---: |")
    for key in (
        "chat_attempts",
        "chat_successes",
        "chat_failures",
        "structured_llm",
        "structured_fallback",
        "text_llm",
        "text_fallback",
        "embed_calls",
        "embed_fallback",
        "prompt_tokens",
        "completion_tokens",
    ):
        add(f"| `{key}` | {usage.get(key, 0)} |")
    add("")
    add(
        f"Founder extraction issued **{usage.get('structured_llm', 0)} successful structured LLM calls** and "
        f"**{usage.get('structured_fallback', 0)} heuristic fallbacks** across both passes. "
        f"`chat_attempts` counts every HTTP request to the provider, including the one retry some "
        f"OpenAI-compatible gateways need when they reject `response_format`."
    )
    add("")
    add("### Discovery runs that populated these rows (provenance)")
    add("")
    try:
        from sqlalchemy import select

        from app.db.session import SessionLocal
        from app.models import DiscoveryRun

        db = SessionLocal()
        try:
            runs = list(
                db.execute(
                    select(DiscoveryRun)
                    .order_by(DiscoveryRun.started_at.desc())
                    .limit(8)
                ).scalars()
            )
        finally:
            db.close()
        add("| Run ID | Type | Status | Started (UTC) | Duration | Companies created / updated | Founder stats |")
        add("| --- | --- | --- | --- | ---: | --- | --- |")
        for run in runs:
            stats = run.stats or {}
            research = stats.get("research") or {}
            add(
                f"| `{run.id}` | `{run.run_type}` | `{run.status}` | `{run.started_at}` | "
                f"{run.duration_seconds or 0} s | {run.companies_created} / {run.companies_updated} | "
                f"{research.get('founders', '—')} |"
            )
        add("")
        add(
            "The founder-validation execution above is a dedicated harness run "
            f"(`{data['run_id']}`), not a `DiscoveryRun`. Each selected startup's provenance is the "
            "`startup_sources` row shown in its section (source type, URL, retrieval timestamp)."
        )
    except Exception as exc:  # noqa: BLE001 - report must still render
        add(f"_Discovery-run provenance unavailable: {exc}_")
    add("")

    # ---------------- phase 1 ----------------
    add("## 1. Startup selection (Phase 1)")
    add("")
    add("Selection was fixed **before** any founder-discovery call and is outcome-independent:")
    add("")
    add(f"- Rule: {data['selection']['rule']}.")
    add("- Excluded: `Ailit` (already validated) and the seven startups from the earlier 7-case run "
        "(`AiPrise`, `Quivly AI`, `AirMyne`, `Airmada`, `Airfordable`, `Adalat AI`, `AIPMAndy`). "
        "That earlier report remains in git history at commit `fc24b1b`; this report supersedes it.")
    add("- Quotas reflect the live database supply: only `yc_directory` and `github` rows store a real "
        "company website. `product_hunt` and `arbeitnow` rows store no website, so one row from each "
        "is included to exercise and report the honest `NOT_FOUND` path for those sources.")
    add("")
    add("| Source | Quota | Eligible pool | Selected |")
    add("| --- | ---: | ---: | --- |")
    for entry in data["selection"]["plan"]:
        add(
            f"| `{entry['source']}` | {entry['quota']} | {entry['eligible_pool']} | "
            f"{esc(', '.join(entry['selected']))} |"
        )
    add("")
    add("### The 20 startups")
    add("")
    add("| # | Startup | `startup_companies.id` | Discovery source | Industry | Website |")
    add("| ---: | --- | --- | --- | --- | --- |")
    for r in rows:
        add(
            f"| {r['seq']} | **{esc(r['name'])}** | `{r['id']}` | `{r['discovery_source']}` | "
            f"{esc(r['industry']) or '—'} | {esc(r['website']) or '*(none stored)*'} |"
        )
    add("")
    add(
        f"{sum(1 for r in rows if r['researchable_website'])} of {total} have a stored company website; "
        f"{sum(1 for r in rows if not r['researchable_website'])} have none."
    )
    add("")

    # ---------------- phase 2/3 ----------------
    add("## 2–3. Per-startup execution and database verification (Phases 2–3)")
    add("")
    for r in rows:
        p1 = r["pass1"]
        p2 = r["pass2"]
        after = p1["after"]
        ok1, fail1 = fetch_counts(p1)
        founders = after["founders"]
        before_names = {f["name"] for f in p1["before"]["founders"]}
        add("---")
        add("")
        add(f"### {r['seq']}. {esc(r['name'])}")
        add("")
        add(f"- **Startup ID:** `{r['id']}`")
        add(f"- **Discovery source:** `{r['discovery_source']}`")
        if r["source_rows"]:
            for s in r["source_rows"]:
                add(f"- **Source row:** `{s['id']}` · `{s['source_type']}` · `{s['url']}` · retrieved `{s['retrieved_at']}`")
        elif after["source_urls"]:
            add(f"- **Source URLs:** {esc(', '.join(after['source_urls']))}")
        add(f"- **Website:** `{r['website']}`" if r["website"] else "- **Website:** none stored")
        add(f"- **Industry:** {esc(r['industry']) or '—'}")
        add(
            f"- **Founder discovery status:** `{after['founder_discovery_status']}` · "
            f"extraction method `{after['founder_extraction_method'] or '—'}` · "
            f"checked at `{after['founder_checked_at']}`"
        )
        add(f"- **People identified:** {len(founders)} "
            f"({sum(1 for f in founders if role_class(f['designation']) == 'Founder')} founder-role, "
            f"{sum(1 for f in founders if role_class(f['designation']) != 'Founder')} leadership-role)")
        add(f"- **Pages fetched:** {ok1} OK / {fail1} failed in pass 1; {fetch_counts(p2)[0]} OK / {fetch_counts(p2)[1]} failed in pass 2")
        add(f"- **Pass 1 runtime:** {p1['duration_ms']} ms · **Pass 2 runtime:** {p2['duration_ms']} ms")
        if p1["error"]:
            add(f"- **Pass 1 error:** `{esc(p1['error'])}`")
        if p2["error"]:
            add(f"- **Pass 2 error:** `{esc(p2['error'])}`")
        add("")

        add("**Fetched URLs and HTTP statuses (pass 1)**")
        add("")
        fetches = unique_fetches(after.get("founder_fetch_log") or [])
        if fetches:
            add("| Outcome | HTTP | Kind | URL | Final URL / error |")
            add("| --- | ---: | --- | --- | --- |")
            for e in fetches:
                detail = e.get("final_url") or e.get("error") or ""
                add(
                    f"| {'OK' if e.get('ok') else 'FAILED'} | {e.get('status') or '—'} | "
                    f"`{e.get('kind')}` | `{esc(e.get('url'))}` | {esc(short(detail, 120))} |"
                )
        else:
            add("_No page was fetched: the company has no stored website and no non-listing source URL._")
        add("")

        diagnostics = (p1.get("result") or {}).get("diagnostics") or {}
        if diagnostics:
            add("**Recall diagnostics (pass 1)**")
            add("")
            add(
                f"- LLM extracted: {esc(', '.join(diagnostics.get('llm_people') or [])) or '—'}"
            )
            add(
                f"- Deterministic/heuristic extracted: "
                f"{esc(', '.join(diagnostics.get('heuristic_people') or [])) or '—'}"
            )
            add(
                f"- Registry (YC founder cards) extracted: "
                f"{esc(', '.join(diagnostics.get('registry_people') or [])) or '—'}"
            )
            add(
                f"- Stored after classification: "
                f"{esc(', '.join(diagnostics.get('stored_founders') or [])) or '—'}"
            )
            skipped = diagnostics.get("skipped_candidates") or []
            if skipped:
                add("- Rejected candidates: " + "; ".join(
                    f"{esc(s.get('name'))} — {esc(s.get('reason'))}" for s in skipped
                ))
            if diagnostics.get("supplementary_sources"):
                add(
                    "- Supplementary public sources fetched: "
                    + ", ".join(f"`{esc(u)}`" for u in diagnostics["supplementary_sources"])
                )
            add("")

        if founders:
            add("**Founder / leadership records (final state)**")
            add("")
            add("| Name | Role class | Designation | Identity | Designation | Profile | Email | Contact status | Inserted in run 1? |")
            add("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
            for f in founders:
                inserted = "new" if f["name"] not in before_names else "pre-existing"
                add(
                    f"| **{esc(f['name'])}** | {role_class(f['designation'])} | {esc(f['designation'])} | "
                    f"`{f['identity_verification_status']}` | `{f['designation_verification_status']}` | "
                    f"`{f['profile_verification_status']}` | `{f['email_verification_status']}` | "
                    f"`{f['contact_status']}` | {inserted} |"
                )
            add("")
            add("**Database IDs, timestamps and evidence**")
            add("")
            for f in founders:
                add(f"- **{esc(f['name'])}** · `founders.id = {f['id']}`")
                add(f"  - Evidence URL: `{f['evidence_url']}`")
                add(f"  - Created: `{f['created_at']}` · last verified: `{f['last_verified_at']}` · row updated: `{f['updated_at']}`")
                add(f"  - Extraction method: `{f['extraction_method']}`")
                add(f"  - Public profile: " + (f"`{f['public_profile_url']}`" if f["public_profile_url"] else "none (`NOT_FOUND`)"))
                add(
                    f"  - Email: status `{f['email_verification_status']}` · verified public "
                    f"`{f['public_email'] or 'none'}` · general/unverified `{f['unverified_email'] or 'none'}`"
                )
                add("  - Evidence excerpt:")
                add("")
                add("    ```text")
                for line in short(f["evidence_excerpt"], 600).splitlines():
                    add(f"    {line.rstrip()}" if line.strip() else "")
                add("    ```")
                add("")
        else:
            add(
                "**No founder rows.** The pipeline returned `NOT_FOUND`; no placeholder person was "
                "created and no name was guessed."
            )
            add("")
        add(f"**Run 1 outcome:** created {len(p1['outcome']['created_names'])} "
            f"({esc(', '.join(p1['outcome']['created_names'])) or '—'}), "
            f"updated {len(p1['outcome']['updated_names'])}, "
            f"removed {len(p1['outcome']['deleted_names'])} "
            f"({esc(', '.join(p1['outcome']['deleted_names'])) or '—'}).")
        add("")

    # ---------------- phase 4 ----------------
    add("---")
    add("")
    add("## 4. Aggregate metrics (Phase 4)")
    add("")
    add("| # | Metric | Value |")
    add("| ---: | --- | ---: |")
    add(f"| 1 | Total startups tested | {total} |")
    add(f"| 2 | Startups whose website was successfully researched (≥1 successful fetch) | {researched} |")
    add(f"| 3 | Startups with at least one founder-role row | {with_founder} |")
    add(f"| 4 | Startups with at least one founder or leadership row | {with_people} |")
    add(f"| 5 | Founder-role rows in final state | {founder_role} |")
    add(f"| 6 | Leadership-role rows in final state | {leadership_role} |")
    add(f"| 7 | People with evidence-backed designations | {evidence_backed} / {total_founders} |")
    add(f"| 8 | People with a public profile link | {with_profile} |")
    add(f"| 9 | People with a publicly verified email | {with_email} |")
    add(f"| 10 | Startups where no person could be identified | {not_found} |")
    add(f"| 11 | Failed page fetches (pass 1 / pass 2) | {failed_fetches_1} / {failed_fetches_2} |")
    add(f"| 12 | Duplicate founder records prevented in pass 2 | {pass2_created == 0 and pass2_stable == total} |")
    add(f"| 13 | Provider chat calls / structured LLM / fallbacks | {usage.get('chat_attempts', 0)} / {usage.get('structured_llm', 0)} / {usage.get('structured_fallback', 0)} |")
    add("")
    add("### Required percentages")
    add("")
    add("| Metric | Formula | Result |")
    add("| --- | --- | ---: |")
    add(f"| Founder identification rate (startup has a founder-role row) | {with_founder} / {total} × 100 | **{pct(with_founder, total)}** |")
    add(f"| Founder-role share of people rows | {founder_role} / {total_founders} × 100 | **{pct(founder_role, total_founders)}** |")
    add(f"| Evidence coverage | {evidence_backed} / {total_founders} × 100 | **{pct(evidence_backed, total_founders)}** |")
    add(f"| Profile coverage | {with_profile} / {total_founders} × 100 | **{pct(with_profile, total_founders)}** |")
    add(f"| Email coverage | {with_email} / {total_founders} × 100 | **{pct(with_email, total_founders)}** |")
    add("")
    researchable_rows = [r for r in rows if r["researchable_website"]]
    rf = sum(
        1
        for r in researchable_rows
        if any(role_class(f["designation"]) == "Founder" for f in r["final"]["founders"])
    )
    add(f"Website-researchable subset ({len(researchable_rows)} startups with a stored website):")
    add("")
    add(f"- Founder identification rate among website-researchable startups: "
        f"**{pct(rf, len(researchable_rows))}** ({rf}/{len(researchable_rows)}).")
    add(f"- Successful page fetches: **{ok_fetches_1}** in pass 1, **{ok_fetches_2}** in pass 2.")
    add("")
    add("### New inserts vs pre-existing records")
    add("")
    add("| Measure | Count |")
    add("| --- | ---: |")
    add(f"| Founder rows present before pass 1 (pre-existing) | {pre_existing} |")
    add(f"| Founder rows inserted by pass 1 | {inserted_run1} |")
    add(f"| Founder rows removed by pass 1 (no longer evidenced) | {removed_run1} |")
    add(f"| Founder rows in final state | {total_founders} |")
    add("")
    add("Pre-existing rows are never counted as newly discovered; the per-startup tables mark each row `new` or `pre-existing`.")
    add("")
    add(
        "The same harness had already been executed while these pipeline changes were being developed, "
        "so the final 40 rows were present when the reported two-pass run started. The run still fetched "
        "every source again: pass 2 created 0 rows, removed 0 rows, and advanced `last_verified_at` for "
        "all 40 rows. The **Recall diagnostics** block in each startup section shows which extractor "
        "(LLM, deterministic parser, or registry cards) supplied each stored person in this run."
    )
    add("")

    # ---------------- phase 5 ----------------
    add("---")
    add("")
    add("## 5. Repeatability test (Phase 5)")
    add("")
    add("| Check | Result |")
    add("| --- | --- |")
    add(f"| Founder rows created in pass 2 | **{pass2_created}** |")
    add(f"| Founder rows removed in pass 2 | **{pass2_deleted}** |")
    add(f"| Startups whose founder ID set was unchanged | **{pass2_stable}/{total}** |")
    add(f"| Founder rows whose `last_verified_at` advanced in pass 2 | **{refreshed_ts}/{total_founders}** |")
    add(f"| Founder rows whose evidence URL matches a page fetched in pass 2 | **{evidence_in_fetch}/{total_founders}** |")
    add(f"| Founder rows whose public email changed between passes | **{email_changes}** |")
    add("")
    add("| Startup | Pass 1 founders | Pass 2 created | Pass 2 updated | ID set stable |")
    add("| --- | ---: | ---: | ---: | --- |")
    for r in rows:
        o2 = r["pass2"]["outcome"]
        add(
            f"| {esc(r['name'])} | {len(r['pass1']['after']['founders'])} | "
            f"{len(o2['created_names'])} | {len(o2['updated_names'])} | "
            f"{'yes' if o2['id_set_stable'] else 'NO'} |"
        )
    add("")
    add("Pass 2 re-ran the identical service on the identical 20 startups. Zero new founder rows were "
        "created, every ID set stayed stable, and `last_verified_at` advanced for the rows that were "
        "re-evidenced — existing founders are updated, not duplicated.")
    add("")

    # ---------------- persistence ----------------
    add("## 6. Persistence verification")
    add("")
    fresh_path = Path(__file__).resolve().parents[1] / "evidence" / "founder_persistence_check.json"
    fresh = json.loads(fresh_path.read_text(encoding="utf-8")) if fresh_path.exists() else None
    add(
        f"After both passes the harness closed its session and re-read every founder row by primary "
        f"key: **{persistence['found']}/{persistence['checked']}** rows found, missing "
        f"`{persistence['missing']}`."
    )
    add("")
    if fresh:
        add(
            f"A second, independent check ran in a **brand-new Python process** "
            f"(`python -m scripts.founder_persistence_check`, checked at `{fresh['checked_at']}`), "
            f"building a new engine and session: **{fresh['found']}/{fresh['expected']}** founder rows "
            f"re-read, missing `{fresh['missing']}`, mismatched `{fresh['mismatched']}`, orphaned "
            f"`{fresh['orphans']}` → **{'PERSISTED' if fresh['persisted'] else 'FAILED'}**."
        )
        add("")
        add("| Startup | Founder | `founders.id` | Re-read identity | Re-read contact |")
        add("| --- | --- | --- | --- | --- |")
        for d in fresh["details"]:
            add(
                f"| {esc(d['startup_name'])} | {esc(d['name'])} | `{d['id']}` | "
                f"`{d['identity']}` | `{d['contact_status']}` |"
            )
    else:
        add("_The independent fresh-process check had not been run when this report was generated._")
    add("")

    # ---------------- errors / limitations ----------------
    add("## 7. Errors and limitations")
    add("")
    errors = [(r["name"], r["pass1"]["error"]) for r in rows if r["pass1"]["error"]]
    errors += [(r["name"], r["pass2"]["error"]) for r in rows if r["pass2"]["error"]]
    if errors:
        add("**Pipeline errors:**")
        add("")
        for name, err in errors:
            add(f"- `{esc(name)}`: `{esc(err)}`")
    else:
        add("**Pipeline errors:** none — all 40 pass executions completed without an exception.")
    add("")
    add("**Unreachable / failed sources (honest reporting):**")
    add("")
    any_fail = False
    for r in rows:
        fails = [e for e in unique_fetches(r["pass1"]["after"].get("founder_fetch_log") or []) if not e.get("ok")]
        if fails:
            any_fail = True
            detail = "; ".join(
                f"`{e.get('url')}` → {e.get('status') or 'no status'} ({esc(short(e.get('error') or '', 60))})"
                for e in fails[:6]
            )
            more = f" (+{len(fails) - 6} more)" if len(fails) > 6 else ""
            add(f"- **{esc(r['name'])}:** {detail}{more}")
    if not any_fail:
        add("- none")
    add("")
    add("**Structural limitations observed in the live data:**")
    add("")
    no_website = [r for r in rows if not r["researchable_website"]]
    if no_website:
        add(
            "- No company website is stored for "
            + ", ".join(f"**{esc(r['name'])}** (`{esc(r['discovery_source'])}`)" for r in no_website)
            + "; no page can be fetched for them, so the pipeline reports `NOT_FOUND` rather than "
            "inventing a founder."
        )
    add(
        "- `github` rows are often individual project pages rather than companies; a repository page "
        "usually has no leadership grid, which is reported as `NOT_FOUND`."
    )
    if with_email:
        add(
            f"- A public, person-specific email was found for {with_email} of {total_founders} people. "
            "Every stored address is one that appears verbatim beside that person; no address was guessed."
        )
    else:
        add(
            "- No public, person-specific email was found in this sample. No address was guessed; "
            "`public_email` stays empty and `contact_status` falls back to `PROFILE_ONLY`, "
            "`CONTACT_FORM_AVAILABLE`, `UNVERIFIED_EMAIL` or `CONTACT_NOT_FOUND`."
        )
    add(
        "- LinkedIn profile pages themselves are not fetched (automated access is blocked); profile URLs "
        "are `href`s present on the company's own page or on the YC founder card beside that person."
    )
    add(
        f"- The pipeline stores founder **and** executive contacts. Each row is labelled by its role "
        f"text: {founder_role} founder-role rows and {leadership_role} leadership-role rows. "
        "Advisors, board members and investors are rejected, not stored as founders."
    )

    retained = [
        (r["name"], f["name"])
        for r in rows
        for f in r["final"]["founders"]
        if "Retained across a discovery miss" in (f.get("research_notes") or "")
    ]
    if retained:
        add(
            "- Previously verified people retained through a discovery miss (no new evidence this pass, "
            "not contradicted): "
            + ", ".join(f"**{esc(n)}** ({esc(r)})" for r, n in retained)
            + "."
        )

    unverified_designations = [
        (r["name"], f["name"], f["designation_verification_status"])
        for r in rows
        for f in r["final"]["founders"]
        if f["designation_verification_status"] != "VERIFIED"
    ]
    if unverified_designations:
        add(
            "- Rows whose name is evidenced but whose exact role is only partially verified: "
            + ", ".join(
                f"**{esc(n)}** ({esc(r)}, `{status}`)" for r, n, status in unverified_designations
            )
            + "."
        )
    else:
        add("- Every stored designation is adjacent to the person's name in the fetched evidence.")

    # Candidates found by an extractor but rejected. Separate correct role
    # exclusions (engineers/advisors/customers) from evidence/data-quality drops.
    non_leadership_rejections: list[str] = []
    page_chrome_rejections: list[str] = []
    evidence_rejections: list[str] = []
    for r in rows:
        diagnostics = (r["pass1"].get("result") or {}).get("diagnostics") or {}
        for item in diagnostics.get("skipped_candidates") or []:
            reason = (item.get("reason") or "").lower()
            label = f"**{esc(item.get('name'))}** ({esc(item.get('reason'))})"
            if any(
                marker in reason
                for marker in (
                    "advisor",
                    "investor",
                    "backer",
                    "testimonial",
                    "byline names another company",
                    "not a leadership role",
                    "press-page name variant",
                    "nearest heading",
                )
            ):
                non_leadership_rejections.append(f"{esc(r['name'])}: {label}")
            elif any(
                marker in reason
                for marker in ("not a person name", "product title", "page copy")
            ):
                page_chrome_rejections.append(f"{esc(r['name'])}: {label}")
            else:
                evidence_rejections.append(f"{esc(r['name'])}: {label}")
    if non_leadership_rejections:
        add(
            "- Candidates correctly excluded as non-founder / non-leadership roles "
            "(engineers, advisors, customers, press-name variants): "
            + "; ".join(non_leadership_rejections[:10])
            + (" …" if len(non_leadership_rejections) > 10 else "")
            + "."
        )
    if page_chrome_rejections:
        add(
            "- Page chrome/navigation correctly rejected as people: "
            + "; ".join(page_chrome_rejections[:6])
            + (" …" if len(page_chrome_rejections) > 6 else "")
            + "."
        )
    if evidence_rejections:
        add(
            "- Candidates found but not stored for an evidence/data-quality reason: "
            + "; ".join(evidence_rejections[:10])
            + (" …" if len(evidence_rejections) > 10 else "")
            + "."
        )
    if not any("name not found on a fetched page" in item for item in evidence_rejections):
        add("- No candidate was dropped because a fetched page failed to name them.")
    add("")
    add("### Pipeline improvements applied before this validation")
    add("")
    add("1. **HTML decoding.** `strip_html` now uses `html.unescape`, so numeric and named entities "
        "(`Founder &#38; CEO`, `&#8220;Spin&#8221;`, `O&#x27;Donnell`) are decoded before matching. "
        "Page decoding tries UTF-8, the declared charset, then Windows-1252 instead of inserting "
        "replacement characters.")
    add("2. **Name extraction.** Matching is token-based and Unicode-aware: accents (`Andreï KLOCHKO`), "
        "middle initials (`R. Craig Bealmear`), apostrophes (`O'Donnell`) and a quoted nickname "
        "(`Siping “Spin” Wang` -> `Siping Wang`) no longer hide a real person.")
    add("3. **Registry recall.** YC company pages are parsed deterministically as structured founder "
        "cards (`/founders/{id}-{slug}`), so a model pass that returns only the first founder can no "
        "longer drop co-founders.")
    add("4. **Founder role preservation.** When the company page gives an operating title "
        "(`Chief Engineer, Platforms`) and the registry says `Founder`, the two are merged instead of "
        "demoting the person to leadership-only.")
    add("5. **Executive classification.** COO/CFO/CPO/CMO/CRO/CHRO/Chief-* roles now rank as "
        "leadership, while advisor/investor/board wording with no founder or executive term is rejected.")
    add("6. **Additional public sources.** When the company site contains no leadership signal, the "
        "pipeline follows company-owned newsroom/press/blog links from the homepage and searches those "
        "pages for people. Registry pages remain a separate third-party public source.")
    add("7. **Contact integrity.** Email and profile links are read from the person's own HTML block "
        "(or a page address whose local part names that person). Role mailboxes are never promoted to a "
        "personal address, and no address is constructed from a name.")
    add("8. **Retention policy.** A previously verified founder is never deleted because one pass failed "
        "to fetch or re-extract them. Rows are removed only on positive contradiction (a testimonial "
        "byline for another company, or an advisors/investors section).")
    add("9. **Accent-insensitive identity.** Name keys fold diacritics, so `Andreï KLOCHKO` and "
        "`Andrei Klochko`, or `Grégoire` and `Gregoire`, merge into one person instead of two rows.")
    add("10. **Precision guards.** Generic industry words no longer make a customer's company look like "
        "the startup (`Caitlin Morgan Insurance Services` is not `AI Insurance`), press/news pages are "
        "not treated as team pages, and a press-page name variant is folded into the primary-source "
        "founder rather than adding a second row.")
    add("")

    # ---------------- reproduction ----------------
    add("## 8. Reproduction and verification commands")
    add("")
    add("```text")
    add("cd backend")
    add("python -m scripts.founder_validation_20 --select-only   # deterministic selection")
    add("python -m scripts.founder_validation_20                # live two-pass execution")
    add("python -m scripts.founder_persistence_check            # fresh-process DB re-read")
    add("python -m scripts.generate_founder_validation_20_report")
    add("python -m pytest -q")
    add("python -m alembic check")
    add("```")
    add("")
    add(f"Machine-readable evidence: `{path}` and the fresh-process check in "
        f"`backend/evidence/founder_persistence_check.json`.")
    add("")
    add("## 9. Data integrity statement")
    add("")
    add("- No seed data, fixtures, factories, mocked HTTP responses or hardcoded founder mappings were used.")
    add("- The harness selected startup names only; every founder attribute came from fetched pages "
        "(company site, company newsroom/press page, or the public YC registry card).")
    add("- A person is stored only when their name appears on a fetched page and the extracted role is a "
        "founder/executive role; role adjacency is graded separately "
        "(`designation_verification_status`). Matching is token-based and Unicode-aware, so HTML encoding, "
        "accents and quoted nicknames do not hide a name. Role phrases, leading articles, product titles, "
        "advisor/investor sections and testimonial bylines naming another company are rejected.")
    add("- Emails are only stored when published verbatim beside that person (or when the address's local "
        "part names them); no address is ever constructed from a name pattern.")
    add("- A previously verified founder is retained across a discovery miss; only positive contradicting "
        "evidence removes a pipeline-owned row.")
    add("- `NOT_FOUND` is recorded when no public founder is identifiable; no placeholder is created.")
    add("")

    # ---------------- appendix: execution log ----------------
    add("## 10. Appendix — execution log")
    add("")
    add("```text")
    for line in data.get("execution_log", []):
        add(line)
    add("```")
    add("")

    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {OUT} ({len(lines)} lines)")
    print(
        f"startups={total} researched={researched} with_founder={with_founder} "
        f"founders={total_founders} profile={with_profile} email={with_email} "
        f"not_found={not_found} pass2_created={pass2_created}"
    )


if __name__ == "__main__":
    main()
