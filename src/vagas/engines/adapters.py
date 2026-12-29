"""The robot's side of the backend engines (api/app/modules): its Vaga and Perfil become the modules' JobPosting
and ProfileView, and the catalog defaults to the installed one (rules.install, from the database once per run). The signatures are the ones
the robot already used, so its callers do not change until the robot moves into the backend (docs/plan.md,
step 10)."""
from __future__ import annotations

from app.modules.jobs import ExtractedJob, JobPosting
from app.modules.jobs import extract_fields as _extract_fields
from app.modules.jobs import job_skills as _job_skills
from app.modules.matching import MatchDecision, MatchSettings
from app.modules.matching import decide as _decide
from app.modules.profiles import ProfileView
from app.modules.rules import Catalog, active_catalog

from app.modules.collection.sources.job_ad import JobAd


def posting(job: JobAd) -> JobPosting:
    return JobPosting(title=job.title, company=job.company, description=job.description or "",
                      location=job.location, work_mode=job.work_mode, extra=dict(job.extra))


def profile_view(perfil) -> ProfileView:
    """Any object with the robot's Perfil attributes (preferencias, structured, texto, termos_busca)."""
    return ProfileView(preferences=getattr(perfil, "preferencias", None) or {},
                       structured=getattr(perfil, "structured", None), text=getattr(perfil, "texto", None) or "",
                       search_terms=tuple(getattr(perfil, "termos_busca", None) or ()))


def extract_fields(job: JobAd, catalog: Catalog | None = None) -> ExtractedJob:
    return _extract_fields(posting(job), catalog or active_catalog())


def job_skills(job: JobAd, catalog: Catalog | None = None) -> list[str]:
    return _job_skills(posting(job), catalog or active_catalog())


def decide(job: JobAd, perfil, fields: ExtractedJob | None = None, match: MatchSettings | None = None,
           catalog: Catalog | None = None) -> MatchDecision:
    """`match`: the threshold and the rules read from the database (tracks, eligibility); the defaults without it."""
    return _decide(posting(job), profile_view(perfil), catalog or active_catalog(), match or MatchSettings(), fields)
