"""Deterministic engines: the same job enrichment as the Claude path (enriquecer.SCHEMA), without an LLM.

    enrich_without_ai(job, perfil) -> VagaEnriquecida   # fields, match score, resume and "Sobre Mim"

Requires the profile's structured data (perfis.perfil_estruturado); without it, MissingStructuredProfile is
raised so the caller can fall back to Claude. See docs/engines.md.
"""
from __future__ import annotations

from datetime import date

from ..enriquecer import VagaEnriquecida
from ..modelos import Vaga
from app.modules import profiles as prof
from app.modules.matching import DEFAULT_THRESHOLD, RULE_LABELS, MatchDecision, MatchSettings
from app.modules.profiles import match_skills
from .about_me import write_about_me
from app.modules.rules import Catalog, active_catalog, install
from .adapters import ExtractedJob, decide, extract_fields, job_skills, posting, profile_view
from .resume import SkillMatch, build_resume, compose_achievement, skill_match

__all__ = [
    "DEFAULT_THRESHOLD", "MissingStructuredProfile", "SkillMatch", "build_resume", "compose_achievement",
    "enrich_without_ai", "extract_fields", "has_structured_profile", "job_skills", "job_skills_for", "match_skills",
    "posting", "profile_view", "skill_match", "write_about_me", "MatchSettings", "MatchDecision", "RULE_LABELS", "decide",
    "use_catalog",
]


def use_catalog(db) -> Catalog:
    """Read the catalog from the database (Banco.catalog) and make it the engines' catalog for this process. Every
    entry point that runs the engines calls it once, before anything else: no catalog, no term is matched."""
    catalog = db.catalog()
    install(catalog)
    return catalog


class MissingStructuredProfile(ValueError):
    """The profile has no usable perfil_estruturado: use the Claude path instead."""


def has_structured_profile(perfil) -> bool:
    return prof.is_usable(getattr(perfil, "structured", None))


def job_skills_for(job: Vaga, perfil, catalog: Catalog | None = None) -> list[dict]:
    """'competencias_vaga': [{"nome": skill in the job's wording, "tem": bool}], in the job's order. Uses the
    structured profile when there is one, else the profile's free text. No LLM involved."""
    source = perfil.structured if has_structured_profile(perfil) else (perfil.texto or "")
    return skill_match(source, job, catalog).as_list()


def enrich_without_ai(
    job: Vaga,
    perfil,
    *,
    match: MatchSettings | None = None,
    catalog: Catalog | None = None,
    today: date | None = None,
) -> VagaEnriquecida:
    if not has_structured_profile(perfil):
        raise MissingStructuredProfile(f"perfil {getattr(perfil, 'nome', '?')} sem perfil_estruturado utilizável")
    catalog = catalog or active_catalog()
    fields: ExtractedJob = extract_fields(job, catalog)
    match = match or MatchSettings()
    decision = decide(job, perfil, fields, match.threshold, catalog, match.tracks)
    data = fields.as_contract()
    data.update(aderente=decision.is_match, motivo=decision.reason, match_rule=decision.rule,
                match_score=decision.score)
    match = skill_match(perfil.structured, job, catalog)
    data["curriculo"] = build_resume(perfil.structured, job, data, catalog, match)
    data["sobre_mim"] = write_about_me(perfil.structured, job, data, today, catalog, match)
    data["competencias_vaga"] = match.as_list()
    return VagaEnriquecida(job, data)
