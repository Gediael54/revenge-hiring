"""Match score (0-100) between a job and a profile, without an LLM. Lenient on purpose: when in doubt, it matches.

score = keyword overlap (up to 60) + title family (up to 40) - 50 when the title is something the person said
they do not want ("Não quero"), which also makes the job not matching, - the related_penalty setting when the job is
only near the wanted tracks ("função próxima"). Eliminatory rules (RULES), applied only when the job itself states
the fact: job closed, must live abroad, work mode outside the accepted ones, salary ceiling below the minimum, a
title or a track the person does not want, a track the person does not look for. There is no city rule: a profile
does not say which cities it accepts for hybrid or on-site work (the profile engine will ask, step 4). The score
itself rules a job out (below the threshold) only for a profile with structured data.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from ..modelos import Vaga
from . import profile as prof
from app.modules.rules import (
    TRACK_OF_AREA,
    Catalog,
    Doc,
    find_terms,
    job_track,
    job_tracks,
    key,
    near,
    normalize_title,
    plain,
    profile_tracks,
    serves,
    title_track,
    TrackRules,
)
from .catalog import default_catalog
from .extractor import NOT_INFORMED, ExtractedJob, extract_fields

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


@dataclass(frozen=True)
class MatchDecision:
    """The engine's verdict on one job for one profile.

    rule: the rule that decided, stored in vagas.match_rule so the site shows it as a chip. For a job that does not
    match it is the first rule the job fails (RULE_LABELS); for a match it is "match", or "related_track" when the
    job is only near the tracks the profile wants ("função próxima")."""

    is_match: bool
    score: int | None       # None when Claude decided (no engine score)
    rule: str
    reason: str


# rule id -> how the site names it ("Descartada por: <label>")
RULE_LABELS = {
    "closed": "vaga encerrada",
    "abroad": "exige morar fora",
    "work_mode": "modalidade",
    "salary": "salário",
    "unwanted_title": "título que você não quer",
    "unwanted_track": "frente que você não quer",
    "track": "frente",
    "score": "nota baixa",
    "match": "aderente",
    "related_track": "função próxima",
}


@dataclass(frozen=True)
class _Job:
    """What the rules look at, computed once per job and profile."""

    job: Vaga
    fields: ExtractedJob
    pref: dict
    perfil: object
    structured: dict | None
    catalog: Catalog
    tracks: TrackRules | None
    unwanted: str = ""      # the piece of "Não quero" the title matches
    score: int = 0
    detail: str = ""        # "2 de 5 termos da vaga no perfil (Python, SQL)"


def _closed(j: _Job) -> str:
    return "" if j.fields.is_open else "A vaga está encerrada."


def _abroad(j: _Job) -> str:
    return "A vaga exige morar ou ter autorização de trabalho fora do Brasil." if j.fields.abroad_only else ""


def _work_mode(j: _Job) -> str:
    accepted = list(j.pref.get("modalidades") or [])
    if _is_rejected_work_mode(j.fields, accepted):
        return f"Modalidade {j.fields.work_mode} fora das aceitas ({', '.join(accepted)})."
    return ""


def _salary(j: _Job) -> str:
    minimum = float(j.pref.get("salario_minimo") or 0)
    ceiling = j.fields.salary.monthly_brl_high()
    if minimum and ceiling is not None and ceiling < minimum:
        return f"Salário informado ({j.fields.salary.text}) abaixo do mínimo de R$ {minimum:,.0f}.".replace(",", ".")
    return ""


def _unwanted_title(j: _Job) -> str:
    if not j.unwanted:
        return ""
    return f"Nota {j.score}/100: o título bate com o que o perfil não quer ({j.unwanted}); {j.detail}."


def _unwanted_track(j: _Job) -> str:
    """"O que não quero" names tracks too ("front-end, mobile"). The job's main track counts, and so does a note
    in parentheses or brackets, which names the specialty ("Software Engineer (Mobile)", "Analytics Engineer
    (Power BI & SAP)"). Other words of the title do not: "Analytics Engineer" alone is not blocked for analytics."""
    if j.tracks is None:
        return ""
    unwanted = profile_tracks(str(j.pref.get("nao_quero", "")), None, j.tracks) - {j.tracks.fallback}
    main = job_track(j.job.titulo, j.job.descricao or "", j.catalog, j.tracks)
    notes = [a or b for a, b in re.findall(r"\(([^)]*)\)|\[([^\]]*)\]", j.job.titulo)]
    note_tracks = sorted({t for n in notes if (t := title_track(n, j.tracks))})
    hit = next((t for t in [main, *note_tracks] if t in unwanted), "")
    return f"Frente {hit}, que o perfil não quer." if hit else ""


def _wanted(pref: dict, perfil, tracks: TrackRules | None) -> set[str]:
    terms = list(getattr(perfil, "termos_busca", None) or [])
    return profile_tracks(str(pref.get("cargos", "")), terms, tracks) if tracks else set()


def _track(j: _Job) -> str:
    """One of the job's tracks must be wanted, neighbor a wanted one, or be near one (then the job passes with
    fewer points, see decide)."""
    wanted = _wanted(j.pref, j.perfil, j.tracks)
    if not wanted:
        return ""
    found = job_tracks(j.job.titulo, j.job.descricao or "", j.catalog, j.tracks)
    if serves(found, wanted, j.tracks) or near(found, wanted, j.tracks):
        return ""
    return f"Frente {', '.join(sorted(found))}, fora das que o perfil procura ({', '.join(sorted(wanted))})."


# eliminatory rules, in the order they are checked; they only use facts the job itself states
RULES = (
    ("closed", _closed),
    ("abroad", _abroad),
    ("work_mode", _work_mode),
    ("salary", _salary),
    ("unwanted_title", _unwanted_title),
    ("unwanted_track", _unwanted_track),
    ("track", _track),
)


def decide(
    job: Vaga,
    perfil,
    fields: ExtractedJob | None = None,
    threshold: int = DEFAULT_THRESHOLD,
    catalog: Catalog | None = None,
    tracks: TrackRules | None = None,
) -> MatchDecision:
    """The match decision, with the rule that made it. Without track rules the track checks are skipped (the
    score and the other rules still apply)."""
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
    near_tracks: set[str] = set()
    if tracks is not None:
        found = job_tracks(job.titulo, job.descricao or "", catalog, tracks)
        near_tracks = near(found, _wanted(pref, perfil, tracks), tracks)
    if near_tracks and FAMILY_POINTS[family] < FAMILY_POINTS["same_track"]:
        # a related track is a neighboring area by definition, whatever the catalog says about the title
        family, family_reason = "same_track", "título em área próxima à do perfil"
    score = overlap + FAMILY_POINTS[family]

    unwanted = unwanted_hit(job.titulo, str(pref.get("nao_quero", "")), catalog)
    if unwanted:
        score -= UNWANTED_PENALTY
    # the threshold looks at the score before the related penalty: the penalty only puts the job lower in the list
    passes = score >= threshold

    if near_tracks:
        score -= tracks.related_penalty
    score = max(0, min(100, score))

    names = [jt.display[k] for k in jt.matched[:5]]
    detail = f"{len(jt.matched)} de {len(jt.required)} termos da vaga no perfil"
    if names:
        detail += f" ({', '.join(names)})"

    j = _Job(job, fields, pref, perfil, structured, catalog, tracks, unwanted, score, detail)
    for rule, check in RULES:
        reason = check(j)
        if reason:
            return MatchDecision(False, score, rule, reason)
    # the score rules a job out only with a structured profile: from free text the skill overlap is too thin
    if structured is not None and not passes:
        return MatchDecision(False, score, "score", f"Nota {score}/100 (mínimo {threshold}): {family_reason}; {detail}.")
    if near_tracks:
        return MatchDecision(True, score, "related_track",
                             f"Nota {score}/100: função próxima de {', '.join(sorted(near_tracks))}; {detail}.")
    return MatchDecision(True, score, "match", f"Nota {score}/100: {family_reason}; {detail}.")


def score_job(
    job: Vaga,
    perfil,
    fields: ExtractedJob | None = None,
    threshold: int = DEFAULT_THRESHOLD,
    catalog: Catalog | None = None,
    tracks: TrackRules | None = None,
) -> tuple[bool, int, str]:
    """(is_match, score 0-100, reason in Portuguese for the screen); see decide."""
    d = decide(job, perfil, fields, threshold, catalog, tracks)
    return d.is_match, d.score, d.reason
