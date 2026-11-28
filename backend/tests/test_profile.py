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


def test_profile_analysis_endpoint(client, auth):
    client.post("/api/profile/manual", json={"full_name": "Analysis Tester", "skills": ["React", "Python"]}, headers=auth)
    resp = client.get("/api/profile/analysis", headers=auth)
    assert resp.status_code == 200
    analysis = resp.json()["analysis"]
    assert "suggested_roles" in analysis
    assert analysis["skills_count"] >= 2
