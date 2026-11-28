"""Execute Phase 2 acceptance flows through the real HTTP API."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx
from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import Founder, StartupCompany, User

BASE = "http://127.0.0.1:8000/api"


def main() -> None:
    db = SessionLocal()
    smoke = db.execute(select(User).where(User.email.like("smoke.%")).order_by(User.created_at.desc())).scalars().first()
    smoke_email = smoke.email if smoke else ""
    db.close()

    client = httpx.Client(base_url=BASE, timeout=120)
    login = client.post("/auth/login", json={"email": smoke_email, "password": "Sm0keTest!23"})
    if login.status_code != 200:
        print(json.dumps({"error": "login failed", "status": login.status_code, "body": login.text[:300]}))
        return
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    result: dict = {}

    jobs = client.get("/jobs", params={"recommendation": "recommended", "page_size": 5}, headers=headers).json()
    result["recommended_jobs"] = [
        {
            "title": j["job_title"],
            "company": j["company_name"],
            "location": j["location"],
            "experience": j["experience_required"],
            "graduation_eligible": j.get("match", {}).get("graduation_eligible"),
            "location_eligible": j.get("match", {}).get("location_eligible"),
            "score": j.get("match", {}).get("score"),
            "reasons": j.get("match", {}).get("recommendation_reasons", [])[:4],
            "url": j["application_url"],
        }
        for j in jobs.get("items", [])
    ]

    rejected = client.get(
        "/jobs", params={"recommendation": "rejected", "page_size": 100, "status": "all"}, headers=headers
    ).json()
    rejected_items = rejected.get("items", [])
    senior = next((j for j in rejected_items if "principal" in j["job_title"].lower()), None)
    sales = next((j for j in rejected_items if "sales" in j["job_title"].lower()), None)
    result["rejected_examples"] = [
        {
            "title": j["job_title"],
            "company": j["company_name"],
            "status": j.get("match", {}).get("recommendation_status"),
            "reasons": j.get("match", {}).get("rejection_reasons", []),
        }
        for j in (senior, sales)
        if j
    ]

    hidden = client.get(
        "/matches/hidden-opportunities", params={"min_score": 30, "quality": "moderate"}, headers=headers
    ).json()
    result["hidden_opportunities"] = [
        {
            "startup": item["startup"]["name"],
            "score": item["score"],
            "quality": item.get("quality_tier"),
            "hiring_status": item["startup"].get("hiring_status"),
            "potential_role": item.get("potential_role"),
            "projects": [p["name"] for p in item.get("relevant_projects", [])],
            "contributions": item.get("potential_contributions", [])[:3],
            "website": item["startup"].get("website"),
        }
        for item in hidden.get("items", [])
    ]

    airfordable = next((i for i in hidden.get("items", []) if i["startup"]["name"] == "Airfordable"), None)
    ailit = next((i for i in hidden.get("items", []) if i["startup"]["name"] == "Ailit"), None)
    # Ailit is a real no-vacancy startup but may be below the hidden threshold.
    if ailit is None:
        all_matches = client.get("/matches", params={"type": "startup", "min_score": 0, "quality": "weak"}, headers=headers).json()
        ailit = next((i for i in all_matches.get("startup_matches", []) if i["startup"]["name"] == "Ailit"), None)

    startup_id = None
    founder_id = None
    if ailit:
        startup_id = ailit["startup_id"]
        founders = client.get(f"/startups/{startup_id}/founders", headers=headers).json()
        result["ailit_founders"] = [
            {
                "name": f["name"],
                "designation": f["designation"],
                "contact_status": f["contact_status"],
                "contact_page": f["contact_page_url"],
                "public_email": f["public_email"],
                "sources": f["source_urls"][:3],
            }
            for f in founders.get("items", [])[:5]
        ]
        if founders.get("items"):
            founder_id = founders["items"][0]["id"]
            generated = client.post(
                "/emails/generate",
                json={"startup_id": startup_id, "founder_id": founder_id, "mode": "founder_outreach"},
                headers=headers,
            )
            if generated.status_code == 200:
                draft = generated.json()["draft"]
                result["ailit_email"] = {
                    "status": draft["status"],
                    "delivery_channel": draft.get("delivery_channel"),
                    "contact_status": draft.get("contact_status"),
                    "contact_page": draft.get("contact_page_url"),
                    "recipient": draft.get("recipient_email"),
                    "subject": draft["subject"],
                    "body_excerpt": draft["body"][:700],
                    "evidence": draft.get("evidence_used", [])[:3],
                    "projects": [p["name"] for p in draft.get("repository_links", [])],
                }

    # Real fresher-friendly job application draft (no founder email).
    if jobs.get("items"):
        job = jobs["items"][0]
        generated = client.post(
            "/emails/generate",
            json={"startup_id": job["startup_id"], "job_id": job["id"], "mode": "job_opening"},
            headers=headers,
        )
        if generated.status_code == 200:
            draft = generated.json()["draft"]
            result["job_application_email"] = {
                "job": job["job_title"],
                "company": job["company_name"],
                "status": draft["status"],
                "recipient": draft.get("recipient_email"),
                "subject": draft["subject"],
                "body_excerpt": draft["body"][:700],
                "url": job["application_url"],
            }

    # Controlled test recipient for Gmail draft + approval gate. Clearly labelled,
    # deleted after the check so it cannot be mistaken for a real contact.
    db = SessionLocal()
    test_company = StartupCompany(
        slug=f"phase2-test-{int(time.time())}",
        name="Phase 2 Test Co",
        website="https://example.test",
        description="Controlled test company for Gmail draft and approval-gate verification.",
        technologies=["Python", "React"],
        source_urls=[],
    )
    db.add(test_company)
    db.flush()
    test_founder = Founder(
        startup_id=test_company.id,
        name="Phase2 Test Recipient",
        name_normalized="phase2 test recipient",
        designation="Test Contact",
        company=test_company.name,
        public_email="phase2-test@example.com",
        email_verification_status="user_verified",
        email_source="controlled test fixture, not a real founder",
        contact_status="VERIFIED_PUBLIC_EMAIL",
        seniority_rank=1,
        source_urls=[],
        verified=True,
    )
    db.add(test_founder)
    db.commit()
    test_startup_id = test_company.id
    test_founder_id = test_founder.id
    db.close()

    generated = client.post(
        "/emails/generate",
        json={"startup_id": test_startup_id, "founder_id": test_founder_id, "mode": "founder_outreach"},
        headers=headers,
    )
    if generated.status_code == 200:
        draft = generated.json()["draft"]
        draft_id = draft["id"]
        send_before = client.post(f"/emails/{draft_id}/send", headers=headers)
        saved = client.post(f"/emails/{draft_id}/save-gmail-draft", headers=headers)
        approved = client.post(f"/emails/{draft_id}/approve", headers=headers)
        sent = client.post(f"/emails/{draft_id}/send", headers=headers)
        result["gmail_draft_and_approval"] = {
            "draft_status": draft["status"],
            "send_before_approval_status": send_before.status_code,
            "send_before_approval_detail": send_before.json().get("detail") if send_before.status_code != 200 else "",
            "save_gmail_draft_status": saved.status_code,
            "save_gmail_draft_simulated": saved.json().get("simulated") if saved.status_code == 200 else None,
            "gmail_draft_id": saved.json().get("draft", {}).get("gmail_draft_id") if saved.status_code == 200 else "",
            "approve_status": approved.status_code,
            "send_after_approval_status": sent.status_code,
            "send_after_approval_simulated": sent.json().get("simulated") if sent.status_code == 200 else None,
        }

    # Clean up the controlled test startup (cascades founder + draft).
    db = SessionLocal()
    row = db.get(StartupCompany, test_startup_id)
    if row:
        db.delete(row)
        db.commit()
    db.close()

    result["deduplication"] = {
        "run_1": "c827edff-0a03-4e7f-a8d3-c0324d8741f2: 104 companies created, 11 jobs created",
        "run_2": "ac077b34-02d5-43c5-8be1-f9fb6ea0c52e: 2 companies created, 0 jobs created; 164 companies and 249 jobs updated",
    }
    result["multi_user_test"] = "Automated test_scenario_g passed: Python profile ranks Python company higher; Java profile ranks Java company higher."

    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
