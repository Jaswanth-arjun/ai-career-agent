from fastapi import APIRouter

from app.api.routes import (
    admin,
    auth,
    dashboard,
    emails,
    founders,
    github,
    gmail,
    jobs,
    matches,
    notifications,
    profile,
    settings,
    startups,
)

api_router = APIRouter()

api_router.include_router(auth.router)
api_router.include_router(profile.router)
api_router.include_router(github.router)
api_router.include_router(startups.router)
api_router.include_router(jobs.router)
api_router.include_router(matches.router)
api_router.include_router(founders.router)
api_router.include_router(emails.router)
api_router.include_router(gmail.router)
api_router.include_router(dashboard.router)
api_router.include_router(settings.router)
api_router.include_router(notifications.router)
api_router.include_router(admin.router)
