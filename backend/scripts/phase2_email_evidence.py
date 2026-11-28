"""Generate real outreach drafts for Ailit/Airfordable and a fresher job opening."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx
from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import Founder, StartupCompany, User


def main() -> None:
    db = SessionLocal()
    user = db.execute(select(User).where(User.email.like("smoke.%")).order_by(User.created_at.desc())).scalars().first()
    email = user.email if user else ""
    ailit = db.execute(select(StartupCompany).where(StartupCompany.name == "Ailit")).scalars().first()
    ailit_founder = db.execute(select(Founder).where(Founder.startup_id == ailit.id).order_by(Founder.seniority_rank)).scalars().first() if ailit else None
    airfordable = db.execute(select(StartupCompany).where(StartupCompany.name == "Airfordable")).scalars().first()
    airfordable_founder = db.execute(select(Founder).where(Founder.startup_id == airfordable.id).order_by(Founder.seniority_rank)).scalars().first() if airfordable else None
    db.close()

    client = httpx.Client(base_url="http://127.0.0.1:8000/api", timeout=120)
    login = client.post("/auth/login", json={"email": email, "password": "Sm0keTest!23"})
    if login.status_code != 200:
        print(json.dumps({"error": "login failed", "status": login.status_code}))
        return
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    out: dict = {}

    for label, company, founder in (("ailit", ailit, ailit_founder), ("airfordable", airfordable, airfordable_founder)):
        if not company:
            continue
        response = client.post(
            "/emails/generate",
            json={"startup_id": company.id, "founder_id": founder.id if founder else None, "mode": "founder_outreach", "regenerate": True},
            headers=headers,
        )
        if response.status_code == 200:
            draft = response.json()["draft"]
            out[label] = {
                "company": company.name,
                "founder": founder.name if founder else None,
                "contact_status": draft.get("contact_status"),
                "delivery_channel": draft.get("delivery_channel"),
                "contact_page": draft.get("contact_page_url"),
                "contact_form": draft.get("contact_form_url"),
                "recipient": draft.get("recipient_email"),
                "status": draft["status"],
                "subject": draft["subject"],
                "body": draft["body"],
                "evidence": draft.get("evidence_used", []),
                "projects": [p["name"] for p in draft.get("repository_links", [])],
                "rationale": draft.get("personalization_rationale"),
            }
        else:
            out[label] = {"error": response.status_code, "body": response.text[:300]}

    jobs = client.get("/jobs", params={"recommendation": "recommended", "page_size": 1}, headers=headers).json()
    if jobs.get("items"):
        job = jobs["items"][0]
        response = client.post(
            "/emails/generate",
            json={"startup_id": job["startup_id"], "job_id": job["id"], "mode": "job_opening"},
            headers=headers,
        )
        if response.status_code == 200:
            draft = response.json()["draft"]
            out["job_application"] = {
                "job": job["job_title"],
                "company": job["company_name"],
                "location": job["location"],
                "experience": job["experience_required"],
                "url": job["application_url"],
                "status": draft["status"],
                "recipient": draft.get("recipient_email"),
                "subject": draft["subject"],
                "body": draft["body"],
                "evidence": draft.get("evidence_used", []),
                "projects": [p["name"] for p in draft.get("repository_links", [])],
            }
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
