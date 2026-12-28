"""The deterministic engines on a collected job: the same result as the reading by Claude (reading.SCHEMA),
with no LLM. See docs/engines.md.

    enrich_without_ai(job, profile) -> EnrichedJob   # fields, match score, resume and "about me"

They write from SearchProfile.base; without it, MissingBase is raised so the caller can fall back to Claude.
The catalog is the installed one when none is given (use_catalog, once per run)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from typing import Any, Protocol

from app.modules import jobs, matching, profiles, resumes
from app.modules.collection import JobAd
from app.modules.jobs import NOT_INFORMED, ExtractedJob, JobPosting
from app.modules.matching import MatchDecision, MatchSettings
from app.modules.rules import Catalog, active_catalog, install

from .reading import EnrichedJob, short_description
from .search_profile import SearchProfile


class CatalogReader(Protocol):
    def catalog(self) -> Catalog: ...


class MissingBase(ValueError):  # noqa: N818 - a state of the profile the caller handles, not a failure
    """The profile has nothing the engines can write from (SearchProfile.base): Claude reads it instead."""


@dataclass
class SkillMatch:
    """What the job asks (in its wording, by importance) and which of it the profile has."""

    asked: list[str]
    have: list[str]
    missing: list[str]

    def as_list(self) -> list[dict[str, Any]]:
        """As "competencias_vaga" stores it: [{"nome": the job's wording, "tem": bool}]."""
        return [{"nome": s, "tem": s in self.have} for s in self.asked]


def use_catalog(db: CatalogReader) -> Catalog:
    """Reads the catalog from the database and makes it the engines' catalog for this process. Every entry
    point that runs the engines calls it once, before anything else: no catalog, no term is matched."""
    catalog = db.catalog()
    install(catalog)
    return catalog


def posting(job: JobAd) -> JobPosting:
    return JobPosting(
        title=job.title,
        company=job.company,
        description=job.description,
        location=job.location,
        work_mode=job.work_mode,
        extra=dict(job.extra),
    )


def extract_fields(job: JobAd, catalog: Catalog | None = None) -> ExtractedJob:
    return jobs.extract_fields(posting(job), catalog or active_catalog())


def job_skills(job: JobAd, catalog: Catalog | None = None) -> list[str]:
    return jobs.job_skills(posting(job), catalog or active_catalog())


def decide(
    job: JobAd,
    profile: SearchProfile,
    fields: ExtractedJob | None = None,
    match: MatchSettings | None = None,
    catalog: Catalog | None = None,
) -> MatchDecision:
    """`match`: the threshold and the rules of the database (tracks, eligibility); the defaults without it."""
    return matching.decide(
        posting(job), profile.view, catalog or active_catalog(), match or MatchSettings(), fields
    )


def skill_match(profile: str | Mapping[str, Any], job: JobAd, catalog: Catalog | None = None) -> SkillMatch:
    """`profile`: the structured one, or the free text of a text-only profile."""
    asked = job_skills(job, catalog)
    have, missing = profiles.match_skills(asked, profile)
    return SkillMatch(asked, have, missing)


def job_skills_for(
    job: JobAd, profile: SearchProfile, catalog: Catalog | None = None
) -> list[dict[str, Any]]:
    """ "competencias_vaga": the job's skills and whether the profile has each."""
    structured = profile.structured
    source = structured if structured and profiles.is_usable(structured) else profile.text
    return skill_match(source, job, catalog).as_list()


def _wanted(job: JobAd, fields: Mapping[str, Any]) -> dict[str, Any]:
    """The job as the resume's engine reads it. `fields` has the keys of reading.SCHEMA."""
    asked = {
        k: "" if fields.get(k) == NOT_INFORMED else fields.get(k) or "" for k in ("requisitos", "atividades")
    }
    if not any(asked.values()):
        asked["requisitos"] = job.description  # no sections found: the whole description counts
    return {
        "titulo": fields.get("titulo") or job.title,
        "empresa": fields.get("empresa") or job.company,
        "frente": fields.get("frente", ""),
        "idioma": fields.get("idioma"),
        **asked,
    }


def build_resume(
    base: Mapping[str, Any],
    job: JobAd,
    fields: Mapping[str, Any],
    catalog: Catalog | None = None,
    written: str | None = None,
) -> dict[str, Any]:
    """The resume for the job, the same the site builds. `written`: the language of a translated profile."""
    catalog = catalog or active_catalog()
    return resumes.build_resume_from_stories(
        profiles.normalize(base), _wanted(job, fields), catalog.dictionary, catalog, written
    )


def write_about_me(  # noqa: PLR0913, PLR0917 - the engine's inputs
    base: Mapping[str, Any],
    job: JobAd,
    fields: Mapping[str, Any],
    today: date | None = None,
    catalog: Catalog | None = None,
    written: str | None = None,
) -> str:
    catalog = catalog or active_catalog()
    return resumes.write_about_me(
        profiles.normalize(base), _wanted(job, fields), catalog.dictionary, catalog, today, written=written
    )


def needs_claude(job: JobAd, profile: SearchProfile, fields: Mapping[str, Any]) -> bool:
    """What the engines cannot write well: a job in a language the profile is not written in nor translated to
    (translations.refresh), or one whose source sent too little text (Claude opens the page)."""
    return profile.base_in(fields.get("idioma") or "") is None or short_description(job)


def write(
    job: JobAd,
    profile: SearchProfile,
    fields: Mapping[str, Any],
    today: date | None = None,
    catalog: Catalog | None = None,
) -> dict[str, Any]:
    """{"curriculo", "sobre_mim"}: in the job's language when the profile is in it, by itself or translated;
    else as the person wrote it."""
    if profile.base is None:
        raise MissingBase(f"profile {profile.label} has nothing to write from")
    language = fields.get("idioma") or ""
    base = profile.base_in(language)
    written = language if base is not None and base is not profile.base else None
    base = base or profile.base
    return {
        "curriculo": build_resume(base, job, fields, catalog, written),
        "sobre_mim": write_about_me(base, job, fields, today, catalog, written),
    }


def enrich_without_ai(
    job: JobAd,
    profile: SearchProfile,
    *,
    match: MatchSettings | None = None,
    catalog: Catalog | None = None,
    today: date | None = None,
) -> EnrichedJob:
    catalog = catalog or active_catalog()
    fields = extract_fields(job, catalog)
    decision = decide(job, profile, fields, match, catalog)
    data: dict[str, Any] = dict(fields.as_contract())
    data.update(write(job, profile, data, today, catalog))
    data.update(
        aderente=decision.is_match,
        motivo=decision.reason,
        match_rule=decision.rule,
        match_score=decision.score,
        competencias_vaga=job_skills_for(job, profile, catalog),
    )
    return EnrichedJob(job, data)
