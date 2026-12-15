"""Match score (0-100) between a job and a profile, without an LLM. Lenient on purpose: when in doubt, it matches.

score = keyword overlap (up to 60) + title family (up to 40) - 50 when the title is something the person said
they do not want ("Não quero"), which also makes the job not matching. Eliminatory rules, applied only when the job itself states the fact: work mode outside the
accepted ones, salary ceiling below the minimum, candidates must live outside Brazil, job closed.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from ..modelos import Vaga
from . import profile as prof
from .tracks import TrackRules, job_track, job_tracks, profile_tracks, serves
from .catalog import TRACK_OF_AREA, Catalog, default_catalog, normalize_title
from .extractor import NOT_INFORMED, ExtractedJob, extract_fields
from .text import Doc, find_terms, key

DEFAULT_THRESHOLD = 25


@dataclass(frozen=True)
class MatchSettings:
    """What a run decides matches with: the score cutoff and the track rules (loaded from the database)."""

    threshold: int = DEFAULT_THRESHOLD
    tracks: "TrackRules | None" = None
OVERLAP_POINTS = 60
FAMILY_POINTS = {"same_area": 40, "same_track": 30, "unknown": 20, "other": 0}
UNWANTED_PENALTY = 50


@dataclass
class JobTerms:
    """Skill terms of a job split by where they appear, and which of them the profile has."""

    required: list[str]       # keys in title + requirements + activities
    other: list[str]          # keys only elsewhere in the description
    matched: list[str]        # required keys that the profile has, in job order
    display: dict[str, str]   # key -> how to write it (profile spelling first)


def job_terms(job: Vaga, fields: dict, profile_terms: dict[str, str], catalog: Catalog) -> JobTerms:
    candidates = {**catalog.vocabulary, **profile_terms}
    req_text = "\n".join(
        x for x in (job.titulo, fields.get("requisitos", ""), fields.get("atividades", "")) if x and x != NOT_INFORMED
    )
    if req_text.strip() == job.titulo.strip():
        req_text = f"{job.titulo}\n{job.descricao}"  # no sections found: the whole description counts
    whole = Doc(f"{job.titulo}\n{job.descricao}")
    # the terms the job repeats the most come first; ties keep the order of appearance
    found = find_terms(Doc(req_text), candidates)
    required = sorted(found, key=lambda k: -whole.count(k, candidates[k]))
    other = [k for k in find_terms(Doc(job.descricao or ""), candidates) if k not in required]
    matched = [k for k in required if k in profile_terms]
    return JobTerms(required, other, matched, candidates)


def profile_areas(perfil, structured: dict | None, terms: dict[str, str], catalog: Catalog) -> set[str]:
    """Areas the person works in or wants: catalog titles in the wanted roles and past job titles, plus the
    areas whose specific keywords the profile mentions the most."""
    texts = [str((perfil.preferencias or {}).get("cargos", ""))]
    if structured:
        texts += [e["cargo"] for e in structured["experiencias"]]
    areas = {a for t in texts for a in catalog.title_areas(t)}
    counts = {
        area: sum(1 for kw in data.get("palavras_chave") or [] if key(str(kw)) in terms)
        for area, data in catalog.areas.items()
    }
    best = max(counts.values(), default=0)
    if best >= 3:
        areas |= {a for a, n in counts.items() if n >= max(3, 0.6 * best)}
    return areas


def unwanted_hit(title: str, nao_quero: str, catalog: Catalog) -> str:
    """The piece of "Não quero" the job title matches: short pieces ('front-end', 'QA') by words, long ones
    through the catalog titles they mention ('Analista de Dados/BI focado em dashboards')."""
    norm_title = f" {normalize_title(title)} "
    for piece in re.split(r"[,;\n]|\s+e\s+(?=[a-z])", nao_quero or "", flags=re.I):
        piece = piece.strip(" .")
        if not piece:
            continue
        words = normalize_title(piece)
        if words and len(words.split()) <= 3 and f" {words} " in norm_title:
            return piece
        job_areas = set(catalog.title_areas(title))
        if job_areas and job_areas & set(catalog.title_areas(piece)):
            return piece
    return ""


def _is_rejected_work_mode(fields: ExtractedJob, accepted: list[str]) -> bool:
    return bool(accepted) and fields.work_mode_stated and fields.work_mode not in accepted


def score_job(
    job: Vaga,
    perfil,
    fields: ExtractedJob | None = None,
    threshold: int = DEFAULT_THRESHOLD,
    catalog: Catalog | None = None,
    tracks: TrackRules | None = None,
) -> tuple[bool, int, str]:
    """(is_match, score 0-100, reason in Portuguese for the screen). Without track rules the track checks are
    skipped (the score and the other rules still apply)."""
    catalog = catalog or default_catalog()
    fields = fields or extract_fields(job, catalog)
    pref = perfil.preferencias or {}
    structured = prof.normalize(perfil.structured) if prof.is_usable(getattr(perfil, "structured", None)) else None
    terms = prof.terms(structured, catalog, fallback_text=perfil.texto)

    jt = job_terms(job, fields.as_contract(), terms, catalog)
    overlap = round(OVERLAP_POINTS * (len(jt.matched) + 1) / (len(jt.required) + 2))

    job_area = catalog.title_area(job.titulo)
    areas = profile_areas(perfil, structured, terms, catalog)
    if job_area is None:
        family, family_reason = "unknown", "título fora do catálogo"
    elif job_area in areas:
        family, family_reason = "same_area", "título na área do perfil"
    elif TRACK_OF_AREA.get(job_area) in {TRACK_OF_AREA.get(a) for a in areas}:
        family, family_reason = "same_track", "título em área vizinha à do perfil"
    else:
        family, family_reason = "other", "título fora das áreas do perfil"
    score = overlap + FAMILY_POINTS[family]

    unwanted = unwanted_hit(job.titulo, str(pref.get("nao_quero", "")), catalog)
    if unwanted:
        score -= UNWANTED_PENALTY
    score = max(0, min(100, score))

    names = [jt.display[k] for k in jt.matched[:5]]
    detail = f"{len(jt.matched)} de {len(jt.required)} termos da vaga no perfil"
    if names:
        detail += f" ({', '.join(names)})"

    # eliminatory rules: only facts the job itself states
    accepted = list(pref.get("modalidades") or [])
    if _is_rejected_work_mode(fields, accepted):
        return False, score, f"Modalidade {fields.work_mode} fora das aceitas ({', '.join(accepted)})."
    minimum = float(pref.get("salario_minimo") or 0)
    ceiling = fields.salary.monthly_brl_high()
    if minimum and ceiling is not None and ceiling < minimum:
        return False, score, f"Salário informado ({fields.salary.text}) abaixo do mínimo de R$ {minimum:,.0f}.".replace(",", ".")
    if fields.abroad_only:
        return False, score, "A vaga exige morar ou ter autorização de trabalho fora do Brasil."
    if not fields.is_open:
        return False, score, "A vaga está encerrada."
    if unwanted:
        return False, score, f"Nota {score}/100: o título bate com o que o perfil não quer ({unwanted}); {detail}."
    if tracks is not None:
        reason = _track_rule(job, pref, perfil, catalog, tracks)
        if reason:
            return False, score, reason
    if score < threshold:
        return False, score, f"Nota {score}/100 (mínimo {threshold}): {family_reason}; {detail}."
    return True, score, f"Nota {score}/100: {family_reason}; {detail}."


def _track_rule(job: Vaga, pref: dict, perfil, catalog: Catalog, rules: TrackRules) -> str:
    """Why the job's track rules it out for this profile, or "" when it passes.

    The main track must not be one the profile does not want ("o que não quero" names tracks too: "front-end,
    mobile"); only the main one counts, so "Analytics Engineer" is not blocked for mentioning analytics. Then one
    of the job's tracks must be among, or neighbor, the tracks of the roles the profile wants."""
    unwanted = profile_tracks(str(pref.get("nao_quero", "")), None, rules) - {rules.fallback}
    main = job_track(job.titulo, job.descricao or "", catalog, rules)
    if main in unwanted:
        return f"Frente {main}, que o perfil não quer."
    wanted = profile_tracks(str(pref.get("cargos", "")), list(getattr(perfil, "termos_busca", None) or []), rules)
    found = job_tracks(job.titulo, job.descricao or "", catalog, rules)
    if wanted and not serves(found, wanted, rules):
        return f"Frente {', '.join(sorted(found))}, fora das que o perfil procura ({', '.join(sorted(wanted))})."
    return ""
