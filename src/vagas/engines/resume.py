"""The robot's side of the writing: build_resume and write_about_me hand the job to the backend's engines
(app.modules.resumes); skill_match says which of the job's skills the profile has. Nothing is invented. `written`: the
language of a translated profile (Perfil.base_in)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from app.modules.collection.sources.job_ad import JobAd
from app.modules import profiles as prof
from app.modules import resumes
from app.modules.jobs import NOT_INFORMED
from app.modules.rules import Catalog, active_catalog
from .adapters import job_skills as extract_job_skills


@dataclass
class SkillMatch:
    """What the job asks (job wording, importance order) and which of it the profile has."""

    asked: list[str]
    have: list[str]
    missing: list[str]

    def as_list(self) -> list[dict]:
        """The 'competencias_vaga' value: [{"nome": job wording, "tem": bool}] in the job's order."""
        return [{"nome": s, "tem": s in self.have} for s in self.asked]


def skill_match(profile, job: JobAd, catalog: Catalog | None = None) -> SkillMatch:
    """`profile`: structured dict, or the free text of a text-only profile."""
    asked = extract_job_skills(job, catalog)
    have, missing = prof.match_skills(asked, profile)
    return SkillMatch(asked, have, missing)


def _wanted(job: JobAd, fields: dict) -> dict:
    """The job as the backend's engines read it. `fields` uses the enriquecer.SCHEMA keys (from the extractor or from
    Claude)."""
    asked = {k: "" if fields.get(k) == NOT_INFORMED else fields.get(k) or "" for k in ("requisitos", "atividades")}
    if not any(asked.values()):
        asked["requisitos"] = job.description or ""  # no sections found: the whole description counts
    return {"titulo": fields.get("titulo") or job.title, "empresa": fields.get("empresa") or job.company,
            "frente": fields.get("frente", ""), "idioma": fields.get("idioma"), **asked}


def build_resume(structured: dict, job: JobAd, fields: dict, catalog: Catalog | None = None,
                 written: str | None = None) -> dict:
    """Resume dict for curriculo_pdf.gerar: the same the site builds."""
    catalog = catalog or active_catalog()
    return resumes.build_resume_from_stories(prof.normalize(structured), _wanted(job, fields), catalog.dictionary, catalog,
                                             written)


def write_about_me(structured: dict, job: JobAd, fields: dict, today: date | None = None,
                   catalog: Catalog | None = None, written: str | None = None) -> str:
    catalog = catalog or active_catalog()
    return resumes.write_about_me(prof.normalize(structured), _wanted(job, fields), catalog.dictionary, catalog, today,
                                  written=written)
