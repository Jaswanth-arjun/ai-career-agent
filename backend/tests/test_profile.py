from __future__ import annotations

import io

SAMPLE_RESUME = """Nelluru Jaswanth
Hyderabad, India | jaswanth@example.com | +91 98765 43210
https://github.com/Jaswanth-arjun | https://www.linkedin.com/in/nelluru-jaswanth-a611ba2b3

SUMMARY
Computer Science student who builds full stack applications with Java, Spring Boot, React and Python.
Interested in AI-based development and REST API design.

EDUCATION
NBKR Institute of Science and Technology
B.Tech in Computer Science and Engineering
2023 - 2027

EXPERIENCE
Java Full Stack Developer Intern at TechNova Solutions
Jun 2025 - Aug 2025
- Built REST APIs with Spring Boot and Hibernate for an internal inventory module.
- Implemented React dashboards consuming the APIs.

Full Stack Web Development Intern at WebWorks
Jan 2025 - Mar 2025
- Developed responsive interfaces with React, HTML and CSS.

PROJECTS
RecoverIQ Pro
Recovery tracking dashboard built with React, Node.js and PostgreSQL.
https://github.com/Jaswanth-arjun/recoveriq-pro

Hostel Management System
Java and Spring Boot application for hostel allocation with MySQL.

Telegram Study Materials Bot
Python bot using the Telegram API to serve engineering study material.

SKILLS
Java, Python, Spring Boot, React, JavaScript, SQL, REST API, AWS, Docker

CERTIFICATIONS
AWS Cloud Practitioner Essentials

ACHIEVEMENTS
Won first place in a college hackathon
"""


def test_heuristic_resume_parsing_extracts_core_fields():
    from app.services.resume_parser import heuristic_parse

    data = heuristic_parse(SAMPLE_RESUME)
    assert data["full_name"] == "Nelluru Jaswanth"
    assert data["email"] == "jaswanth@example.com"
    assert data["graduation_year"] == 2027
    skills = {s["name"] for s in data["skills"]}
    assert {"Java", "Python", "Spring Boot", "React"} <= skills
    assert any("NBKR" in (e["institution"] or "") for e in data["education"])
    assert len(data["experiences"]) >= 1
    assert any("RecoverIQ" in (p["name"] or "") for p in data["projects"])
    assert data["years_experience"] >= 0


def test_section_splitting_recognises_headings():
    from app.services.resume_parser import split_sections

    sections = split_sections(SAMPLE_RESUME)
    assert "RecoverIQ" in sections.get("projects", "")
    assert "NBKR" in sections.get("education", "")
    assert "Spring Boot" in sections.get("skills", "")


def test_docx_extraction_and_parse():
    import docx

    from app.services.resume_parser import extract_text, parse_resume_text

    document = docx.Document()
    for line in SAMPLE_RESUME.split("\n"):
        document.add_paragraph(line)
    buf = io.BytesIO()
    document.save(buf)

    text = extract_text("resume.docx", buf.getvalue())
    assert "Nelluru Jaswanth" in text

    data, mode, model = parse_resume_text(text)
    assert data["full_name"] == "Nelluru Jaswanth"
    assert mode in {"heuristic", "llm"}


def test_manual_profile_flow(client, auth):
    payload = {
        "full_name": "Nelluru Jaswanth",
        "headline": "Full stack developer",
        "email": "jaswanth@example.com",
        "location": "Hyderabad, India",
        "summary": "CS student building REST APIs and React apps.",
        "graduation_year": 2027,
        "skills": ["Java", "Python", "Spring Boot", "React", "SQL"],
        "preferred_roles": ["Full Stack Developer"],
        "preferred_locations": ["Bangalore", "Remote"],
        "employment_types": ["Internship"],
    }
    resp = client.post("/api/profile/manual", json=payload, headers=auth)
    assert resp.status_code == 200, resp.text
    profile = resp.json()["profile"]
    assert profile["full_name"] == "Nelluru Jaswanth"
    assert len(profile["skills"]) >= 5
    assert profile["graduation_year"] == 2027
    assert profile["profile_completeness"] > 30

    got = client.get("/api/profile", headers=auth)
    assert got.status_code == 200
    assert got.json()["profile"]["headline"] == "Full stack developer"


def test_resume_upload_endpoint(client, auth):
    import docx

    document = docx.Document()
    for line in SAMPLE_RESUME.split("\n"):
        document.add_paragraph(line)
    buf = io.BytesIO()
    document.save(buf)
    buf.seek(0)

    resp = client.post(
        "/api/profile/resume",
        headers=auth,
        files={"file": ("resume.docx", buf.read(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["profile"]["full_name"] == "Nelluru Jaswanth"
    assert body["characters_extracted"] > 100
    assert body["ai_mode"] in {"heuristic", "llm"}
    assert body["profile"]["has_resume"] is True


def test_resume_upload_rejects_bad_type(client, auth):
    resp = client.post(
        "/api/profile/resume",
        headers=auth,
        files={"file": ("malware.exe", b"MZ" + b"\x00" * 500, "application/octet-stream")},
    )
    assert resp.status_code == 400


def test_linkedin_url_validation(client, auth):
    bad = client.post("/api/profile/linkedin", json={"linkedin_url": "https://example.com/not-linkedin"}, headers=auth)
    assert bad.status_code == 400

    good = client.post(
        "/api/profile/linkedin",
        json={"linkedin_url": "linkedin.com/in/nelluru-jaswanth-a611ba2b3"},
        headers=auth,
    )
    assert good.status_code == 200, good.text
    body = good.json()
    assert body["linkedin_url"].startswith("https://www.linkedin.com/in/")
    assert body["requires_document"] is True
    assert body["message"]


def test_skills_replace_and_preferences(client, auth):
    client.post(
        "/api/profile/manual",
        json={"full_name": "Skill Tester", "skills": ["Java"]},
        headers=auth,
    )
    resp = client.put(
        "/api/profile/skills",
        json={"skills": [{"name": "Python"}, {"name": "FastAPI"}, {"name": "python"}]},
        headers=auth,
    )
    assert resp.status_code == 200, resp.text
    names = {s["name"] for s in resp.json()["profile"]["skills"]}
    assert names == {"Python", "FastAPI"}

    prefs = client.post(
        "/api/profile/preferences",
        json={
            "preferred_roles": ["Backend Developer"],
            "preferred_locations": ["Remote"],
            "employment_types": ["Internship"],
            "min_match_score": 45,
        },
        headers=auth,
    )
    assert prefs.status_code == 200
    assert prefs.json()["settings"]["min_match_score"] == 45
    assert prefs.json()["profile"]["preferred_roles"] == ["Backend Developer"]


def test_linkedin_export_parsing_marks_source():
    from app.services.linkedin import parse_linkedin_pdf

    data, mode, model = parse_linkedin_pdf("linkedin-export.txt", SAMPLE_RESUME.encode("utf-8"))
    assert data["full_name"] == "Nelluru Jaswanth"
    assert data["source"] == "linkedin_pdf"
    assert mode in {"heuristic", "llm"}
    assert {s["name"] for s in data["skills"]} >= {"Java", "Python", "React"}


def _linkedin_export_zip() -> bytes:
    import zipfile

    files = {
        "Profile.csv": (
            "First Name,Last Name,Headline,Summary,Geo Location,Websites\n"
            'Jaswanth,Nelluru,"Java Full Stack Developer","Builds REST APIs with Java, Spring Boot and React.",'
            '"Hyderabad, Telangana, India","https://github.com/Jaswanth-arjun\nhttps://jaswanth.dev"\n'
        ),
        "Positions.csv": (
            "Company Name,Title,Description,Location,Started On,Finished On\n"
            'TechNova Solutions,Java Full Stack Developer Intern,"Built REST APIs with Spring Boot and Hibernate.\n'
            'Implemented React dashboards.",Hyderabad,Jun 2025,Aug 2025\n'
            "Acme Corp,Software Engineer,Maintained Python services.,Remote,Jan 2024,\n"
        ),
        "Education.csv": (
            "School Name,Degree Name,Field Of Study,Start Date,End Date,Grade,Activities\n"
            "NBKR Institute of Science and Technology,B.Tech,Computer Science and Engineering,2023,2027,,Coding club\n"
        ),
        "Skills.csv": "Name\nJava\nSpring Boot\nReact\nPython\n",
        "Certifications.csv": "Name,Authority,Started On,Url\nAWS Cloud Practitioner Essentials,Amazon,Jan 2025,https://example.com/cert\n",
        "Languages.csv": "Name,Proficiency\nTelugu,Native or bilingual proficiency\nEnglish,Professional working proficiency\n",
        "Honors.csv": "Title,Issuer,Issue Date\nHackathon Winner,College,Mar 2025\n",
        "Email Addresses.csv": "Email Address,Confirmed,Primary,Updated On\njaswanth@example.com,Yes,Yes,2025-01-01\n",
        "PhoneNumbers.csv": "Number,Type,Primary\n+91 98765 43210,Mobile,Yes\n",
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, content in files.items():
            zf.writestr(name, content)
    return buf.getvalue()


def test_linkedin_export_zip_parsing_extracts_full_profile():
    from app.services.linkedin import parse_linkedin_export

    data, mode, model = parse_linkedin_export("linkedin-export.zip", _linkedin_export_zip())
    assert data["full_name"] == "Jaswanth Nelluru"
    assert data["headline"] == "Java Full Stack Developer"
    assert data["location"].startswith("Hyderabad")
    assert data["email"] == "jaswanth@example.com"
    assert data["phone"] == "+91 98765 43210"
    assert data["graduation_year"] == 2027
    assert data["years_experience"] > 0
    assert data["source"] == "linkedin_export"
    assert mode == "heuristic"
    assert {s["name"] for s in data["skills"]} >= {"Java", "Spring Boot", "React", "Python"}
    assert any(e["company"] == "TechNova Solutions" for e in data["experiences"])
    assert any(e["is_current"] for e in data["experiences"])
    assert data["education"][0]["institution"].startswith("NBKR")
    assert data["certifications"][0]["issuer"] == "Amazon"
    assert any("Telugu" in lang for lang in data["languages"])
    assert any("Hackathon" in award for award in data["achievements"])


def test_linkedin_export_endpoint_applies_profile(client, auth):
    resp = client.post(
        "/api/profile/linkedin/export",
        headers=auth,
        data={"linkedin_url": "linkedin.com/in/nelluru-jaswanth-a611ba2b3"},
        files={"file": ("linkedin-export.zip", _linkedin_export_zip(), "application/zip")},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["counts"]["experiences"] == 2
    assert body["counts"]["skills"] >= 4
    profile = body["profile"]
    assert profile["full_name"] == "Jaswanth Nelluru"
    assert profile["graduation_year"] == 2027
    assert profile["linkedin_source"] == "data_export"
    assert profile["linkedin_url"].startswith("https://www.linkedin.com/in/")
    assert "linkedin_export" in profile["data_sources"]
    assert any(e["company"] == "TechNova Solutions" for e in profile["experiences"])


def test_linkedin_export_rejects_non_zip(client, auth):
    resp = client.post(
        "/api/profile/linkedin/export",
        headers=auth,
        files={"file": ("profile.csv", b"First Name,Last Name\nA,B\n", "text/csv")},
    )
    assert resp.status_code == 400


def _fake_fetch(result: dict):
    def _fetch(url: str, session_cookie: str = "") -> dict:
        _fetch.calls.append((url, session_cookie))  # type: ignore[attr-defined]
        return dict(result, final_url=url, used_session=bool(session_cookie))

    _fetch.calls = []  # type: ignore[attr-defined]
    return _fetch


def test_session_cookie_normalisation():
    from app.services.linkedin import normalize_session_cookie

    assert normalize_session_cookie("li_at=AQED123; JSESSIONID=abc") == "AQED123"
    assert normalize_session_cookie("AQED123") == "AQED123"
    assert normalize_session_cookie("li_at: AQED123") == "AQED123"
    assert normalize_session_cookie("bcookie=123; lang=v=2") == ""
    assert normalize_session_cookie(None) == ""


def test_linkedin_scan_stores_profile_from_url(client, auth, monkeypatch):
    from app.api.routes import profile as profile_routes

    fetch = _fake_fetch({"ok": True, "status_code": 200, "reason": "ok", "text": SAMPLE_RESUME})
    monkeypatch.setattr(profile_routes, "fetch_profile_text", fetch)

    resp = client.post(
        "/api/profile/linkedin/scan",
        headers=auth,
        json={
            "linkedin_url": "linkedin.com/in/nelluru-jaswanth-a611ba2b3",
            "session_cookie": "li_at=AQEDfake-session-cookie; JSESSIONID=xyz",
        },
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["counts"]["skills"] >= 4
    assert body["counts"]["experiences"] >= 1
    assert body["characters_extracted"] > 100

    profile = body["profile"]
    assert profile["linkedin_source"] == "profile_scan"
    assert profile["linkedin_session_connected"] is True
    assert profile["linkedin_scan_ok"] is True
    assert profile["linkedin_last_scan_at"]
    assert "linkedin_scan" in profile["data_sources"]
    assert any(e["company"] == "TechNova Solutions" for e in profile["experiences"])
    assert {s["name"] for s in profile["skills"]} >= {"Java", "React"}

    # Only li_at is kept and passed to LinkedIn on the next scan.
    assert fetch.calls[0][1] == "AQEDfake-session-cookie"
    again = client.post("/api/profile/linkedin/scan", headers=auth, json={})
    assert again.status_code == 200, again.text
    assert fetch.calls[-1][1] == "AQEDfake-session-cookie"

    # The cookie is never echoed back to the browser.
    assert "AQEDfake-session-cookie" not in client.get("/api/profile", headers=auth).text


def test_linkedin_scan_reports_missing_session(client, auth, monkeypatch):
    from app.api.routes import profile as profile_routes

    fetch = _fake_fetch(
        {
            "ok": False,
            "status_code": 999,
            "reason": "LinkedIn requires a signed-in session for this profile.",
            "text": "",
            "requires_session": True,
        }
    )
    monkeypatch.setattr(profile_routes, "fetch_profile_text", fetch)

    resp = client.post(
        "/api/profile/linkedin/scan",
        headers=auth,
        json={"linkedin_url": "linkedin.com/in/someone"},
    )
    assert resp.status_code == 409, resp.text
    detail = resp.json()["detail"]
    assert detail["requires_session"] is True
    assert "session" in detail["message"].lower()
    assert detail["status_code"] == 999

    bad = client.post("/api/profile/linkedin/scan", headers=auth, json={"linkedin_url": "https://example.com/x"})
    assert bad.status_code == 400


def test_forget_linkedin_session(client, auth, monkeypatch):
    from app.api.routes import profile as profile_routes

    fetch = _fake_fetch({"ok": True, "status_code": 200, "reason": "ok", "text": SAMPLE_RESUME})
    monkeypatch.setattr(profile_routes, "fetch_profile_text", fetch)

    client.post(
        "/api/profile/linkedin/scan",
        headers=auth,
        json={"linkedin_url": "linkedin.com/in/whoever", "session_cookie": "AQEDsecretvalue"},
    )
    assert client.get("/api/profile", headers=auth).json()["profile"]["linkedin_session_connected"] is True

    removed = client.delete("/api/profile/linkedin/session", headers=auth)
    assert removed.status_code == 200, removed.text
    assert removed.json()["linkedin_session_connected"] is False
    assert client.get("/api/profile", headers=auth).json()["profile"]["linkedin_session_connected"] is False


def test_linkedin_text_endpoint_parses_pasted_profile(client, auth):
    resp = client.post(
        "/api/profile/linkedin/text",
        headers=auth,
        json={
            "text": SAMPLE_RESUME,
            "linkedin_url": "https://www.linkedin.com/in/nelluru-jaswanth-a611ba2b3",
        },
    )
    assert resp.status_code == 200, resp.text
    profile = resp.json()["profile"]
    assert profile["full_name"] == "Nelluru Jaswanth"
    assert profile["linkedin_source"] == "pasted_text"
    assert "linkedin_text" in profile["data_sources"]
    assert len(profile["skills"]) >= 4


def test_linkedin_text_endpoint_rejects_thin_text(client, auth):
    resp = client.post("/api/profile/linkedin/text", headers=auth, json={"text": "too short"})
    assert resp.status_code == 422


def test_profile_analysis_endpoint(client, auth):
    client.post("/api/profile/manual", json={"full_name": "Analysis Tester", "skills": ["React", "Python"]}, headers=auth)
    resp = client.get("/api/profile/analysis", headers=auth)
    assert resp.status_code == 200
    analysis = resp.json()["analysis"]
    assert "suggested_roles" in analysis
    assert analysis["skills_count"] >= 2
