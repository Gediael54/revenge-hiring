"""ASGI entrypoint. Vercel detects ``app/main.py`` and serves the ``app`` object as one Python function."""

from fastapi import FastAPI

from app import system
from app.modules import collection, content, jobs, profiles, resumes, rules


def create_app() -> FastAPI:
    """Builds the API with every router mounted."""
    api = FastAPI(title="Revenge Hiring API", version="0.1.0")
    api.include_router(system.router)
    api.include_router(collection.router)
    api.include_router(content.router)
    api.include_router(jobs.router)
    api.include_router(jobs.requests_router)
    api.include_router(profiles.router)
    api.include_router(resumes.router)
    api.include_router(rules.router)
    api.include_router(rules.catalog_router)
    return api


app = create_app()
