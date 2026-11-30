"""End-to-end HTTP smoke test against a running backend.

What it proves
--------------
The backend is *running* and the main user journeys answer with the expected
status codes and payload shapes:

* health and auth (register, login, /me, logout);
* profile read, manual save, analysis and onboarding completion (the flow in
  the onboarding screenshot);
* dashboard, startups, jobs, matches, founders, emails, settings,
  notifications;
* authorization boundaries (no token -> 401, non-admin -> 403, unknown id -> 404);
* the mandatory email approval gate (an unapproved draft cannot be sent).

It creates one throwaway account and one throwaway draft, then deletes the
draft. It never sends email, never calls a live discovery run and never writes
to another user's data.

Usage
-----
    # backend must be running, e.g. uvicorn app.main:app --port 8000
    python -m scripts.smoke_test
    python -m scripts.smoke_test --base http://127.0.0.1:8000/api

Exit code 0 means every check passed; 1 means at least one failed.
"""
from __future__ import annotations

import argparse
import sys
import uuid

import httpx

PASS = "PASS"
FAIL = "FAIL"
results: list[tuple[str, str, str]] = []


def check(name: str, condition: bool, detail: str = "") -> None:
    results.append((PASS if condition else FAIL, name, detail))
    mark = "ok  " if condition else "FAIL"
    print(f"[{mark}] {name}" + (f" — {detail}" if detail and not condition else ""))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8000/api")
    args = parser.parse_args()
    base = args.base.rstrip("/")

    with httpx.Client(timeout=600) as c:
        health = c.get(f"{base}/health")
        check("health endpoint", health.status_code == 200, health.text[:200])
        if health.status_code != 200:
            return 1
        check(
            "database reachable",
            health.json().get("database") == "ok",
            str(health.json()),
        )

        email = f"smoke.e2e.{uuid.uuid4().hex[:10]}@example.com"
        password = "Passw0rd123"
        reg = c.post(
            f"{base}/auth/register",
            json={"email": email, "password": password, "full_name": "Smoke Tester"},
        )
        check("register", reg.status_code == 201, reg.text[:300])
        if reg.status_code != 201:
            return 1
        token = reg.json()["access_token"]
        h = {"Authorization": f"Bearer {token}"}

        me = c.get(f"{base}/auth/me", headers=h)
        check("/auth/me", me.status_code == 200 and me.json().get("user", me.json()).get("email") == email, me.text[:200])

        # A separate client: `c` now holds the register cookie, and cookie auth
        # is a supported login path, so reusing it would not test "anonymous".
        with httpx.Client(timeout=60) as anon:
            no_token = anon.get(f"{base}/profile")
        check("profile requires auth", no_token.status_code == 401, str(no_token.status_code))

        profile = {
            "full_name": "Smoke Tester",
            "headline": "Backend Engineer",
            "email": email,
            "location": "Bengaluru",
            "summary": "Smoke-test profile for an end-to-end check.",
            "graduation_year": 2026,
            "skills": ["Python", "FastAPI", "React", "PostgreSQL", "SQL"],
            "preferred_roles": ["Backend Engineer", "Full Stack Developer"],
            "preferred_locations": ["Bengaluru", "Remote"],
            "employment_types": ["Internship", "Full-time"],
            "linkedin_url": "https://www.linkedin.com/in/smoke-tester/",
            "github_url": "",
        }
        manual = c.post(f"{base}/profile/manual", headers=h, json=profile)
        check("profile manual save", manual.status_code == 200, manual.text[:300])

        prof = c.get(f"{base}/profile", headers=h)
        check("profile read", prof.status_code == 200 and prof.json()["profile"]["full_name"] == "Smoke Tester", prof.text[:200])

        # LinkedIn's link probe is blocked server-side (HTTP 999), so the honest
        # import paths are the official data export ZIP and pasted profile text.
        import io
        import zipfile

        export_buf = io.BytesIO()
        with zipfile.ZipFile(export_buf, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(
                "Profile.csv",
                "First Name,Last Name,Headline,Summary,Geo Location\n"
                "Smoke,Tester,Backend Engineer,Builds APIs with Python.,Bengaluru\n",
            )
            zf.writestr(
                "Positions.csv",
                "Company Name,Title,Description,Location,Started On,Finished On\n"
                "Acme,Backend Intern,Built REST APIs with Python and FastAPI.,Remote,Jan 2025,\n",
            )
            zf.writestr("Education.csv", "School Name,Degree Name,Field Of Study,Start Date,End Date\nTest University,B.Tech,Computer Science,2022,2026\n")
            zf.writestr("Skills.csv", "Name\nPython\nFastAPI\nPostgreSQL\n")
        export = c.post(
            f"{base}/profile/linkedin/export",
            headers=h,
            data={"linkedin_url": "https://www.linkedin.com/in/smoke-tester/"},
            files={"file": ("linkedin-export.zip", export_buf.getvalue(), "application/zip")},
        )
        check(
            "linkedin data export import",
            export.status_code == 200 and export.json().get("counts", {}).get("skills", 0) >= 3,
            export.text[:300],
        )

        pasted = (
            "Smoke Tester\nBackend Engineer\n\nEXPERIENCE\n"
            "Acme - Backend Intern\nBuilt REST APIs with Python and FastAPI.\n\n"
            "SKILLS\nPython, FastAPI, PostgreSQL, React\n\n"
            "EDUCATION\nTest University, B.Tech Computer Science, 2022 - 2026\n"
        )
        text_import = c.post(
            f"{base}/profile/linkedin/text",
            headers=h,
            json={"text": pasted, "linkedin_url": "https://www.linkedin.com/in/smoke-tester/"},
        )
        check("linkedin profile text import", text_import.status_code == 200, text_import.text[:300])

        analysis = c.get(f"{base}/profile/analysis", headers=h)
        check("profile analysis", analysis.status_code == 200, analysis.text[:200])

        onboarding = c.post(f"{base}/profile/onboarding/complete", headers=h, json={})
        check(
            "onboarding complete (screenshot flow)",
            onboarding.status_code == 200 and onboarding.json().get("ok") is True,
            onboarding.text[:300],
        )

        for name, url in [
            ("dashboard overview", f"{base}/dashboard/overview"),
            ("daily opportunities", f"{base}/dashboard/daily-opportunities?limit=5"),
            ("dashboard notifications", f"{base}/dashboard/notifications?limit=5"),
            ("dashboard activity", f"{base}/dashboard/activity?limit=5"),
            ("startups list", f"{base}/startups?page=1&page_size=5"),
            ("jobs list", f"{base}/jobs?page=1&page_size=5"),
            ("matches list", f"{base}/matches?page=1&page_size=5"),
            ("hidden opportunities", f"{base}/matches/hidden-opportunities?page=1&page_size=5"),
            ("founders list", f"{base}/founders?page=1&page_size=5"),
            ("emails list", f"{base}/emails?page=1&page_size=5"),
            ("settings", f"{base}/settings"),
            ("integration status", f"{base}/settings/integrations"),
            ("suppression list", f"{base}/settings/suppression"),
            ("notifications", f"{base}/notifications?limit=5"),
        ]:
            r = c.get(url, headers=h)
            check(name, r.status_code == 200, f"{r.status_code} {r.text[:200]}")

        admin = c.get(f"{base}/admin/stats", headers=h)
        check("non-admin blocked from /admin", admin.status_code in {401, 403}, str(admin.status_code))

        missing = c.get(f"{base}/startups/00000000-0000-0000-0000-000000000000", headers=h)
        check("unknown startup is 404", missing.status_code == 404, str(missing.status_code))

        # Detail pages for a real company/founder/job/match on the instance.
        startups = c.get(f"{base}/startups?page=1&page_size=5", headers=h).json()
        startup_items = startups.get("items") or []
        if startup_items:
            sid = startup_items[0]["id"]
            for name, url in [
                ("startup detail", f"{base}/startups/{sid}"),
                ("startup founders", f"{base}/startups/{sid}/founders"),
                ("startup jobs", f"{base}/startups/{sid}/jobs"),
                ("startup research view", f"{base}/startups/{sid}/research"),
            ]:
                r = c.get(url, headers=h)
                check(name, r.status_code == 200, f"{r.status_code} {r.text[:200]}")

        founders = c.get(f"{base}/founders?page=1&page_size=1", headers=h).json()
        founder_items = founders.get("items") or []
        if founder_items:
            fid = founder_items[0]["id"]
            fsid = (founder_items[0].get("startup") or {}).get("id")
            detail = c.get(f"{base}/founders/{fid}", headers=h)
            check("founder detail", detail.status_code == 200, detail.text[:200])

            if fsid:
                draft = c.post(
                    f"{base}/emails/generate",
                    headers=h,
                    json={
                        "startup_id": fsid,
                        "founder_id": fid,
                        "mode": "founder_outreach",
                    },
                )
                check("email draft generation", draft.status_code == 200, draft.text[:300])
                if draft.status_code == 200:
                    draft_id = draft.json()["draft"]["id"]
                    unapproved = c.post(f"{base}/emails/{draft_id}/send", headers=h)
                    check(
                        "unapproved email cannot be sent",
                        unapproved.status_code == 400,
                        f"{unapproved.status_code} {unapproved.text[:200]}",
                    )
                    deleted = c.delete(f"{base}/emails/{draft_id}", headers=h)
                    check("throwaway draft deleted", deleted.status_code in {200, 204}, str(deleted.status_code))

        jobs = c.get(f"{base}/jobs?page=1&page_size=5&status=all", headers=h).json()
        job_items = jobs.get("items") or []
        if job_items:
            job = c.get(f"{base}/jobs/{job_items[0]['id']}", headers=h)
            check("job detail", job.status_code == 200, job.text[:200])

        matches = c.get(f"{base}/matches?type=all&page=1&page_size=5", headers=h).json()
        match_items = (matches.get("startup_matches") or []) + (matches.get("job_matches") or [])
        if match_items:
            match = c.get(f"{base}/matches/{match_items[0]['id']}", headers=h)
            check("match detail", match.status_code == 200, match.text[:200])

        logout = c.post(f"{base}/auth/logout", headers=h)
        check("logout", logout.status_code == 200, str(logout.status_code))
        after = c.get(f"{base}/profile", headers=h)
        check("token rejected after logout", after.status_code == 401, str(after.status_code))

    failed = [r for r in results if r[0] == FAIL]
    print()
    print(f"{len(results) - len(failed)}/{len(results)} checks passed; {len(failed)} failed")
    if failed:
        for _, name, detail in failed:
            print(f"  - {name}: {detail}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
