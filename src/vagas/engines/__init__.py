"""Deterministic engines: the same job enrichment as the Claude path (enriquecer.SCHEMA), without an LLM.

    enrich_without_ai(job, perfil) -> VagaEnriquecida   # fields, match score, resume and "Sobre Mim"

Writes from Perfil.base (the structured profile, or the profile's text read by rules); without it, MissingBase is
raised so the caller can fall back to Claude. See docs/engines.md.
"""
from __future__ import annotations

from datetime import date

from ..enriquecer import VagaEnriquecida, short_description
from app.modules.collection.sources.job_ad import JobAd
from app.modules import profiles as prof
from app.modules.matching import DEFAULT_THRESHOLD, RULE_LABELS, MatchDecision, MatchSettings
from app.modules.profiles import match_skills
from app.modules.rules import Catalog, active_catalog, install
from .adapters import ExtractedJob, decide, extract_fields, job_skills, posting, profile_view
from .resume import SkillMatch, build_resume, skill_match, write_about_me

__all__ = [
    "DEFAULT_THRESHOLD", "MissingBase", "SkillMatch", "build_resume",
    "enrich_without_ai", "extract_fields", "has_structured_profile", "job_skills", "job_skills_for", "match_skills",
    "posting", "profile_view", "skill_match", "write_about_me", "MatchSettings", "MatchDecision", "RULE_LABELS", "decide",
    "use_catalog", "needs_claude", "write",
]


def use_catalog(db) -> Catalog:
    """Read the catalog from the database (Banco.catalog) and make it the engines' catalog for this process. Every
    entry point that runs the engines calls it once, before anything else: no catalog, no term is matched."""
    catalog = db.catalog()
    install(catalog)
    return catalog


class MissingBase(ValueError):
    """The profile has nothing the engines can write from (Perfil.base): use the Claude path instead."""


def needs_claude(job: JobAd, perfil, fields: dict) -> bool:
    """What the engines cannot write well: a job in a language the profile is not written in nor translated to
    (translations.refresh), or one whose source sent too little text (Claude opens the page)."""
    return perfil.base_in(fields.get("idioma")) is None or short_description(job)


def write(job: JobAd, perfil, fields: dict, today: date | None = None, catalog: Catalog | None = None) -> dict:
    """{"curriculo", "sobre_mim"} by the engines: in the job's language when the profile is in it, by itself or
    translated; else as the person wrote it."""
    language = fields.get("idioma")
    base = perfil.base_in(language)
    written = language if base is not None and base is not perfil.base else None
    base = base or perfil.base
    return {"curriculo": build_resume(base, job, fields, catalog, written),
            "sobre_mim": write_about_me(base, job, fields, today, catalog, written)}


def has_structured_profile(perfil) -> bool:
    return prof.is_usable(getattr(perfil, "structured", None))


def job_skills_for(job: JobAd, perfil, catalog: Catalog | None = None) -> list[dict]:
    """'competencias_vaga': [{"nome": skill in the job's wording, "tem": bool}], in the job's order. Uses the
    structured profile when there is one, else the profile's free text. No LLM involved."""
    source = perfil.structured if has_structured_profile(perfil) else (perfil.texto or "")
    return skill_match(source, job, catalog).as_list()


def enrich_without_ai(
    job: JobAd,
    perfil,
    *,
    match: MatchSettings | None = None,
    catalog: Catalog | None = None,
    today: date | None = None,
) -> VagaEnriquecida:
    if perfil.base is None:
        raise MissingBase(f"profile {perfil.label} has nothing to write from")
    catalog = catalog or active_catalog()
    fields: ExtractedJob = extract_fields(job, catalog)
    match = match or MatchSettings()
    decision = decide(job, perfil, fields, match, catalog)
    data = fields.as_contract()
    data.update(aderente=decision.is_match, motivo=decision.reason, match_rule=decision.rule,
                match_score=decision.score)
    data.update(write(job, perfil, data, today, catalog))
    data["competencias_vaga"] = job_skills_for(job, perfil, catalog)
    return VagaEnriquecida(job, data)
