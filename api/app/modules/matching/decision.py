"""Match score (0-100) between a job and a profile, without an LLM. Lenient on purpose: when in doubt, it
matches.

score = keyword overlap (up to 60) + title family (up to 40) - 50 when the title is something the person
said they do not want ("Não quero"), which also makes the job not matching, - the related_penalty setting
when the job is only near the wanted tracks ("função próxima"). Eliminatory rules (RULES), applied only when
the job itself states the fact: job closed, must live abroad, work mode outside the accepted ones, salary
ceiling below the minimum, a title or a track the person does not want, a track the person does not look
for, a job reserved for a group the profile did not declare, an on-site or hybrid job outside the cities the
profile accepts (EligibilityRules, data). The score itself rules a job out (below the threshold) only for a
profile with structured data."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from app.modules.jobs import HYBRID, NOT_INFORMED, ONSITE, ExtractedJob, JobPosting, extract_fields
from app.modules.matching.eligibility import EligibilityRules, mentions_city
from app.modules.profiles import ProfileData, ProfileView, is_usable, normalize
from app.modules.profiles import terms as profile_terms_of
from app.modules.rules import (
    Catalog,
    Doc,
    TrackRules,
    find_terms,
    job_track,
    job_tracks,
    key,
    near,
    normalize_title,
    profile_tracks,
    serves,
    title_track,
)

DEFAULT_THRESHOLD = 25


@dataclass(frozen=True)
class MatchSettings:
    """What a run decides matches with: the score cutoff, the track rules and who may apply (both loaded from
    the database; without them their rules are skipped)."""

    threshold: int = DEFAULT_THRESHOLD
    tracks: TrackRules | None = None
    eligibility: EligibilityRules | None = None


OVERLAP_POINTS = 60
FAMILY_POINTS = {"same_area": 40, "same_track": 30, "unknown": 20, "other": 0}
UNWANTED_PENALTY = 50
MIN_AREA_KEYWORDS = 3  # an area counts for the profile from this many of its keywords...
AREA_KEYWORDS_SHARE = 0.6  # ...and this share of the best area's count
SHORT_PIECE_WORDS = 3  # a piece of "Não quero" this short is matched by words in the title
SHOWN_TERMS = 5  # matched terms named in the reason


@dataclass
class JobTerms:
    """Skill terms of a job split by where they appear, and which of them the profile has."""

    required: list[str]  # keys in title + requirements + activities
    other: list[str]  # keys only elsewhere in the description
    matched: list[str]  # required keys that the profile has, in job order
    display: dict[str, str]  # key -> how to write it (profile spelling first)


def job_terms(
    job: JobPosting, fields: Mapping[str, Any], profile_terms: dict[str, str], catalog: Catalog
) -> JobTerms:
    candidates = {**catalog.keywords, **profile_terms}
    req_text = "\n".join(
        x
        for x in (job.title, fields.get("requisitos", ""), fields.get("atividades", ""))
        if x and x != NOT_INFORMED
    )
    if req_text.strip() == job.title.strip():
        req_text = f"{job.title}\n{job.description}"  # no sections found: the whole description counts
    whole = Doc(f"{job.title}\n{job.description}")
    # the terms the job repeats the most come first; ties keep the order of appearance
    found = find_terms(Doc(req_text), candidates)
    required = sorted(found, key=lambda k: -whole.count(k, candidates[k]))
    other = [k for k in find_terms(Doc(job.description or ""), candidates) if k not in required]
    matched = [k for k in required if k in profile_terms]
    return JobTerms(required, other, matched, candidates)


def profile_areas(
    profile: ProfileView, structured: Mapping[str, Any] | None, terms: dict[str, str], catalog: Catalog
) -> set[str]:
    """Areas the person works in or wants: catalog titles in the wanted roles and past job titles, plus the
    areas whose specific keywords the profile mentions the most."""
    texts = [str(profile.preferences.get("cargos", ""))]
    if structured:
        texts += [e["cargo"] for e in structured["experiencias"]]
    areas = {a for t in texts for a in catalog.title_areas(t)}
    counts = {
        area_id: sum(1 for kw in area.keywords if key(kw) in terms) for area_id, area in catalog.areas.items()
    }
    best = max(counts.values(), default=0)
    if best >= MIN_AREA_KEYWORDS:
        areas |= {a for a, n in counts.items() if n >= max(MIN_AREA_KEYWORDS, AREA_KEYWORDS_SHARE * best)}
    return areas


def unwanted_hit(title: str, nao_quero: str, catalog: Catalog) -> str:
    """The piece of "Não quero" the job title matches: short pieces ('front-end', 'QA') by words, long ones
    through the catalog titles they mention ('Analista de Dados/BI focado em dashboards')."""
    norm_title = f" {normalize_title(title)} "
    for raw in re.split(r"[,;\n]|\s+e\s+(?=[a-z])", nao_quero or "", flags=re.I):
        piece = raw.strip(" .")
        if not piece:
            continue
        words = normalize_title(piece)
        if words and len(words.split()) <= SHORT_PIECE_WORDS and f" {words} " in norm_title:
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

    rule: the rule that decided, stored in vagas.match_rule so the site shows it as a chip. For a job that
    does not match it is the first rule the job fails (RULE_LABELS); for a match it is "match", or
    "related_track" when the job is only near the tracks the profile wants ("função próxima")."""

    is_match: bool
    score: int | None  # None when Claude decided (no engine score)
    rule: str
    reason: str


# rule id -> how the site names it ("Descartada por: <label>")
RULE_LABELS = {
    "closed": "vaga encerrada",
    "abroad": "exige morar fora",
    "affirmative": "vaga afirmativa",
    "work_mode": "modalidade",
    "city": "cidade",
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

    job: JobPosting
    fields: ExtractedJob
    pref: Mapping[str, Any]
    profile: ProfileView
    structured: ProfileData | None
    catalog: Catalog
    tracks: TrackRules | None
    eligibility: EligibilityRules | None = None
    unwanted: str = ""  # the piece of "Não quero" the title matches
    score: int = 0
    detail: str = ""  # "2 de 5 termos da vaga no perfil (Python, SQL)"


def _closed(j: _Job) -> str:
    return "" if j.fields.is_open else "A vaga está encerrada."


def _abroad(j: _Job) -> str:
    return "A vaga exige morar ou ter autorização de trabalho fora do Brasil." if j.fields.abroad_only else ""


def _affirmative(j: _Job) -> str:
    """A job reserved for groups the profile did not declare (perfis.grupos_afirmativos)."""
    if j.eligibility is None:
        return ""
    groups = j.eligibility.reserved_for(j.job.title)
    declared = set(j.pref.get("grupos_afirmativos") or [])
    if not groups or any(g.id in declared for g in groups):
        return ""
    return f"Vaga reservada para {' ou '.join(g.label for g in groups)}, grupo que o perfil não declarou."


def _city(j: _Job) -> str:
    """An on-site or hybrid job in a place the job names, none of the profile's accepted cities among it
    (perfis.cidades_aceitas; empty = no rule)."""
    cities = [str(c).strip() for c in (j.pref.get("cidades_aceitas") or []) if str(c).strip()]
    mode = j.fields.work_mode
    if j.eligibility is None or not cities or not j.fields.work_mode_stated or mode not in (HYBRID, ONSITE):
        return ""
    place = j.job.location.strip()
    if not j.eligibility.names_a_place(place) or any(
        mentions_city(f"{j.job.title} {place}", c) for c in cities
    ):
        return ""
    return f"Trabalho {mode.lower()} em {place}, fora das cidades aceitas ({', '.join(cities)})."


def _work_mode(j: _Job) -> str:
    accepted = list(j.pref.get("modalidades") or [])
    if _is_rejected_work_mode(j.fields, accepted):
        return f"Modalidade {j.fields.work_mode} fora das aceitas ({', '.join(accepted)})."
    return ""


def _salary(j: _Job) -> str:
    minimum = float(j.pref.get("salario_minimo") or 0)
    ceiling = j.fields.salary.monthly_brl_high()
    if minimum and ceiling is not None and ceiling < minimum:
        return f"Salário informado ({j.fields.salary.text}) abaixo do mínimo de R$ {minimum:,.0f}.".replace(
            ",", "."
        )
    return ""


def _unwanted_title(j: _Job) -> str:
    if not j.unwanted:
        return ""
    return f"Nota {j.score}/100: o título bate com o que o perfil não quer ({j.unwanted}); {j.detail}."


def _unwanted_track(j: _Job) -> str:
    """ "O que não quero" names tracks too ("front-end, mobile"). The job's main track counts, and so does a
    note in parentheses or brackets, which names the specialty ("Software Engineer (Mobile)", "Analytics
    Engineer (Power BI & SAP)"). Other words of the title do not: "Analytics Engineer" alone is not blocked
    for analytics."""
    if j.tracks is None:
        return ""
    unwanted = profile_tracks(str(j.pref.get("nao_quero", "")), None, j.tracks) - {j.tracks.fallback}
    main = job_track(j.job.title, j.job.description or "", j.catalog, j.tracks)
    notes = [a or b for a, b in re.findall(r"\(([^)]*)\)|\[([^\]]*)\]", j.job.title)]
    note_tracks = sorted({t for n in notes if (t := title_track(n, j.tracks))})
    hit = next((t for t in [main, *note_tracks] if t in unwanted), "")
    return f"Frente {hit}, que o perfil não quer." if hit else ""


def _wanted(pref: Mapping[str, Any], profile: ProfileView, tracks: TrackRules | None) -> set[str]:
    terms = list(profile.search_terms)
    return profile_tracks(str(pref.get("cargos", "")), terms, tracks) if tracks else set()


def _near_main(job: JobPosting, catalog: Catalog, wanted: set[str], tracks: TrackRules) -> set[str]:
    """The wanted tracks the job is only near ("função próxima"). Only the job's main track counts: a track
    the title names on the side ("Backend Sênior | Atendimento IA") does not make a backend job near the data
    tracks through AI. Empty when one of the job's tracks serves the profile."""
    found = job_tracks(job.title, job.description or "", catalog, tracks)
    if serves(found, wanted, tracks):
        return set()
    return near({job_track(job.title, job.description or "", catalog, tracks)}, wanted, tracks)


def _track(j: _Job) -> str:
    """One of the job's tracks must be wanted or neighbor a wanted one, or its main track must be near one
    (then the job passes with fewer points, see decide)."""
    wanted = _wanted(j.pref, j.profile, j.tracks)
    if not wanted or j.tracks is None:
        return ""
    found = job_tracks(j.job.title, j.job.description or "", j.catalog, j.tracks)
    if serves(found, wanted, j.tracks) or _near_main(j.job, j.catalog, wanted, j.tracks):
        return ""
    return f"Frente {', '.join(sorted(found))}, fora das que o perfil procura ({', '.join(sorted(wanted))})."


# eliminatory rules, in the order they are checked; they only use facts the job itself states
RULES = (
    ("closed", _closed),
    ("abroad", _abroad),
    ("affirmative", _affirmative),
    ("work_mode", _work_mode),
    ("city", _city),
    ("salary", _salary),
    ("unwanted_title", _unwanted_title),
    ("unwanted_track", _unwanted_track),
    ("track", _track),
)


def _family(
    catalog: Catalog, job_area: str | None, areas: set[str], near_tracks: set[str]
) -> tuple[str, str]:
    """(family, the reason's words) of the job title against the profile's areas."""
    if job_area is None:
        family, reason = "unknown", "título fora do catálogo"
    elif job_area in areas:
        family, reason = "same_area", "título na área do perfil"
    elif catalog.group_of(job_area) in {catalog.group_of(a) for a in areas}:
        family, reason = "same_track", "título em área vizinha à do perfil"
    else:
        family, reason = "other", "título fora das áreas do perfil"
    if near_tracks and FAMILY_POINTS[family] < FAMILY_POINTS["same_track"]:
        # a related track is a neighboring area by definition, whatever the catalog says about the title
        family, reason = "same_track", "título em área próxima à do perfil"
    return family, reason


def _near(job: JobPosting, profile: ProfileView, catalog: Catalog, tracks: TrackRules | None) -> set[str]:
    """The wanted tracks the job is only near ("função próxima"); empty without track rules."""
    if tracks is None:
        return set()
    return _near_main(job, catalog, _wanted(profile.preferences, profile, tracks), tracks)


def decide(
    job: JobPosting,
    profile: ProfileView,
    catalog: Catalog,
    settings: MatchSettings | None = None,
    fields: ExtractedJob | None = None,
) -> MatchDecision:
    """The match decision, with the rule that made it. Without track rules the track checks are skipped (the
    score and the other rules still apply)."""
    settings = settings or MatchSettings()
    tracks = settings.tracks
    fields = fields or extract_fields(job, catalog)
    pref = profile.preferences
    structured = normalize(profile.structured) if is_usable(profile.structured) else None
    terms = profile_terms_of(structured, catalog, fallback_text=profile.text)

    jt = job_terms(job, fields.as_contract(), terms, catalog)
    overlap = round(OVERLAP_POINTS * (len(jt.matched) + 1) / (len(jt.required) + 2))
    near_tracks = _near(job, profile, catalog, tracks)
    areas = profile_areas(profile, structured, terms, catalog)
    family, family_reason = _family(catalog, catalog.title_area(job.title), areas, near_tracks)
    score = overlap + FAMILY_POINTS[family]

    unwanted = unwanted_hit(job.title, str(pref.get("nao_quero", "")), catalog)
    if unwanted:
        score -= UNWANTED_PENALTY
    # the threshold looks at the score before the related penalty: the penalty only puts the job lower in the
    # list
    passes = score >= settings.threshold

    if near_tracks and tracks is not None:
        score -= tracks.related_penalty
    score = max(0, min(100, score))

    names = [jt.display[k] for k in jt.matched[:SHOWN_TERMS]]
    detail = f"{len(jt.matched)} de {len(jt.required)} termos da vaga no perfil"
    if names:
        detail += f" ({', '.join(names)})"

    j = _Job(
        job, fields, pref, profile, structured, catalog, tracks, settings.eligibility, unwanted, score, detail
    )
    for rule, check in RULES:
        reason = check(j)
        if reason:
            return MatchDecision(False, score, rule, reason)
    # the score rules a job out only with a structured profile: from free text the skill overlap is too thin
    if structured is not None and not passes:
        return MatchDecision(
            False,
            score,
            "score",
            f"Nota {score}/100 (mínimo {settings.threshold}): {family_reason}; {detail}.",
        )
    if near_tracks:
        return MatchDecision(
            True,
            score,
            "related_track",
            f"Nota {score}/100: função próxima de {', '.join(sorted(near_tracks))}; {detail}.",
        )
    return MatchDecision(True, score, "match", f"Nota {score}/100: {family_reason}; {detail}.")
