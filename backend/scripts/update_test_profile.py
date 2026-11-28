"""Update the live test candidate with the real test-profile internships/education."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx
from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import User


def main() -> None:
    db = SessionLocal()
    user = db.execute(select(User).where(User.email.like("smoke.%")).order_by(User.created_at.desc())).scalars().first()
    email = user.email if user else ""
    db.close()

    client = httpx.Client(base_url="http://127.0.0.1:8000/api", timeout=120)
    login = client.post("/auth/login", json={"email": email, "password": "Sm0keTest!23"})
    print("login", login.status_code)
    if login.status_code != 200:
        return
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    payload = {
        "full_name": "Nelluru Jaswanth",
        "headline": "Full stack developer — Java, Spring Boot, React",
        "email": email,
        "location": "Hyderabad, India",
        "summary": (
            "Computer Science student at NBKR Institute of Science and Technology, graduating 2027. "
            "Built REST APIs with Spring Boot and React dashboards. Looking for a 3-month internship "
            "with PPO in Bangalore, Hyderabad or remote."
        ),
        "graduation_year": 2027,
        "years_experience": 0.6,
        "skills": ["Java", "Python", "JavaScript", "React", "Spring Boot", "REST API", "SQL", "Docker", "AWS"],
        "preferred_roles": [
            "Software Developer Intern",
            "Java Developer Intern",
            "Python Developer Intern",
            "Backend Developer Intern",
            "Full Stack Developer Intern",
            "AI/ML Intern",
        ],
        "preferred_locations": ["Bangalore", "Bengaluru", "Hyderabad", "Remote"],
        "employment_types": ["Internship", "Remote"],
        "education": [
            {
                "institution": "NBKR Institute of Science and Technology",
                "degree": "B.Tech",
                "field_of_study": "Computer Science and Engineering",
                "start_year": 2023,
                "end_year": 2027,
            }
        ],
        "experiences": [
            {
                "company": "TechNova Solutions",
                "title": "Java Full Stack Developer Intern",
                "employment_type": "Internship",
                "location": "Hyderabad",
                "start_date": "2025-06-01",
                "end_date": "2025-08-31",
                "description": "Built REST APIs with Spring Boot and Hibernate for an internal inventory module; implemented React dashboards consuming the APIs.",
                "highlights": ["Built REST APIs with Spring Boot and Hibernate", "Implemented React dashboards"],
                "technologies": ["Java", "Spring Boot", "Hibernate", "React", "REST API"],
            },
            {
                "company": "WebWorks",
                "title": "Full Stack Web Development Intern",
                "employment_type": "Internship",
                "location": "Remote",
                "start_date": "2025-01-01",
                "end_date": "2025-03-31",
                "description": "Developed responsive interfaces with React, HTML and CSS.",
                "highlights": ["Developed responsive interfaces with React, HTML and CSS"],
                "technologies": ["React", "HTML", "CSS", "JavaScript"],
            },
        ],
    }
    response = client.post("/profile/manual", json=payload, headers=headers)
    print("profile", response.status_code, response.json().get("message"))
    profile = response.json().get("profile", {})
    print(
        json.dumps(
            {
                "experiences": len(profile.get("experiences", [])),
                "education": len(profile.get("education", [])),
                "skills": len(profile.get("skills", [])),
                "completeness": profile.get("profile_completeness"),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
