"""The profile interview, without AI (step 4 of docs/plan.md).

1. Profile map: what the engine needs to know (roles wanted, work mode, salary, city; for each experience the
   company, role, period and stories; for each story the context, result, number and technologies; the
   technologies the collected jobs ask for). ``find_gaps`` lists what is missing, in profile order.
2. Question engine: each gap kind has one fixed question in the table interview_questions (wording, priority,
   map label, on/off: data, not code). ``build_questions`` fills the templates and orders them by priority.
3. Answers: ``answer_question`` parses the answer with rules. Story and experience answers and free stories go
   through the organizer; roles, work mode, salary and city are read here. Everything is added, nothing is
   overwritten; the caller keeps the original text in entradas_perfil.

A faithful port of web/lib/interview.ts (docs/plan.md, step 8), checked against it by
tests/fixtures/interview_parity.json. Gaps and questions are JSON objects (dicts) with the site's keys: the
site shows them and posts a question back with its answer."""

from __future__ import annotations

import copy
import json
import math
import re
import unicodedata
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any

from app.modules.rules import TechDictionary

from . import base as profile_base
from .base import Profile, Story
from .organizer import (
    JS_B,
    Question,
    Report,
    add_skills,
    answer_mark,
    experience_name,
    has_number,
    key,
    organize,
    profile_terms,
    summary,
    technologies_in,
)

GAP_KINDS = (
    "roles",
    "work_mode",
    "first_experience",
    "experience_without_stories",
    "story_metric",
    "job_technology",
    "experience_role",
    "experience_period",
    "story_context",
    "story_result",
    "story_technologies",
    "city",
    "salary",
    "accepted_cities",
)

Gap = dict[str, Any]  # kind, key, target, and story / experience / term / jobs when the gap is about one
QuestionRow = Mapping[
    str, Any
]  # one row of interview_questions: gap, priority, label, template, hint, enabled


@dataclass
class ProfileState:
    """What the interview reads and writes: the structured profile plus the search columns of perfis."""

    base: Profile
    roles: str = ""
    work_modes: list[str] = field(default_factory=list)
    minimum_salary: float = 0
    accepted_cities: list[str] = field(default_factory=list)  # perfis.cidades_aceitas


@dataclass
class InterviewReport(Report):
    """The organizer's report plus the question it answered. Stored in entradas_perfil.relatorio."""

    question: str = ""
    key: str = ""
    dismissed: bool = False

    def to_json(self) -> dict[str, Any]:
        return {
            **super().to_json(),
            "preenchidos": self.filled or [],
            "question": self.question,
            "key": self.key,
            "dismissed": self.dismissed,
        }


@dataclass
class Answer:
    state: ProfileState
    report: InterviewReport
    columns: dict[str, Any]  # perfis columns the answer changes besides the structured profile


# ------------------------------------------------------------------ technologies of the base and of the jobs
def canonical(name: str, dictionary: TechDictionary) -> str:
    """The dictionary name of a technology ("Airflow" -> "Apache Airflow"); the name itself when not there."""
    k = key(name)
    return next((t.name for t in dictionary.terms if any(key(f) == k for f in t.forms)), name)


def base_terms(profile: Profile, dictionary: TechDictionary) -> set[str]:
    """Keys of every technology the base shows: skills, story technologies and what the achievements name."""
    terms = profile_terms(profile, dictionary)
    names = [x.strip() for g in profile["skills"] for x in re.split(r"[,;|()]", g["itens"])]
    for e in profile["experiencias"]:
        for c in e["conquistas"]:
            if isinstance(c, dict):
                names += c["tecnologias"]
                text = f"{c['contexto']} {c['acao']} {c['resultado']} {c['metrica']}"
            else:
                text = c
            names += technologies_in(text, terms)
    return {key(canonical(n, dictionary)) for n in names if n}


def _job_text(job: Mapping[str, Any]) -> str:
    return f"{job['titulo']}\n{job['requisitos']}\n{job.get('atividades') or ''}"


def missing_job_terms(job: Mapping[str, Any], profile: Profile, dictionary: TechDictionary) -> list[str]:
    """Dictionary technologies the job names and the base lacks, in the job's wording and order."""
    have = base_terms(profile, dictionary)
    seen: set[str] = set()
    out = []
    for t in technologies_in(_job_text(job), dictionary):
        k = key(canonical(t, dictionary))
        if k in have or k in seen:
            continue
        seen.add(k)
        out.append(t)
    return out


# The order of Unicode's default collation (what the site's localeCompare uses) for ASCII punctuation and
# symbols: they sort before digits, digits before letters.
_ICU_ORDER = "\t\n\r _-,;:!?.'\"()[]{}@*/\\&#%`^+<=>|~$0123456789abcdefghijklmnopqrstuvwxyz"


def _collation(s: str) -> tuple[tuple[int, ...], tuple[str, ...], tuple[bool, ...]]:
    """Sort key close to localeCompare(..., "pt"): letters first by base letter, then accents, then case
    (lowercase first)."""
    decomposed = unicodedata.normalize("NFD", s)
    bases = [c for c in decomposed if not unicodedata.combining(c)]
    primary = tuple(
        _ICU_ORDER.find(c.lower()) if c.lower() in _ICU_ORDER else 1000 + ord(c.lower()) for c in bases
    )
    accents = tuple(c for c in decomposed if unicodedata.combining(c))
    return primary, accents, tuple(c.isupper() for c in bases)


def job_demand(
    jobs: Iterable[Mapping[str, Any]], profile: Profile, dictionary: TechDictionary, limit: int = 10
) -> list[dict[str, Any]]:
    """Missing technologies over the collected jobs, most asked first (ties by name), at most ``limit``."""
    count: dict[str, int] = {}
    for j in jobs:
        for t in missing_job_terms(j, profile, dictionary):
            name = canonical(t, dictionary)
            count[name] = count.get(name, 0) + 1
    ranked = sorted(count.items(), key=lambda x: (-x[1], _collation(x[0])))
    return [{"term": term, "jobs": n} for term, n in ranked[:limit]]


# ------------------------------------------------------------------ 1. the profile map
ON_SITE_MODES = {"Híbrido", "Presencial"}


def _story_gaps(h: Story) -> list[str]:
    """The story gap kinds of one story, in the site's order."""
    missing = (
        ("story_metric", not has_number(h)),
        ("story_context", not h["contexto"].strip()),
        ("story_result", not h["resultado"].strip()),
        ("story_technologies", not h["tecnologias"]),
    )
    return [kind for kind, is_missing in missing if is_missing]


def _gap(kind: str, target: str, extra: Mapping[str, Any] | None = None, id_: str | None = None) -> Gap:
    return {
        "kind": kind,
        "key": f"{kind}:{target if id_ is None else id_}",
        "target": target,
        **(extra or {}),
    }


def _search_gaps(state: ProfileState) -> list[Gap]:
    gaps = []
    if not state.roles.strip():
        gaps.append(_gap("roles", ""))
    if not state.work_modes:
        gaps.append(_gap("work_mode", ""))
    # where on-site or hybrid work is accepted, once the profile accepts it
    if any(m in ON_SITE_MODES for m in state.work_modes) and not state.accepted_cities:
        gaps.append(_gap("accepted_cities", ""))
    return gaps


def _experience_gaps(p: Profile) -> list[Gap]:
    named = [e for e in p["experiencias"] if e["empresa"].strip() or e["cargo"].strip()]
    gaps = [] if named else [_gap("first_experience", "")]
    for i, e in enumerate(p["experiencias"]):
        if not e["empresa"].strip() and not e["cargo"].strip():
            continue
        name = experience_name(e)
        if e["empresa"].strip() and not e["cargo"].strip():
            gaps.append(_gap("experience_role", e["empresa"], {"experience": i}, name))
        if not e["periodo"].strip():
            gaps.append(_gap("experience_period", e["empresa"] or e["cargo"], {"experience": i}, name))
        if not any(isinstance(c, dict) for c in e["conquistas"]):
            gaps.append(_gap("experience_without_stories", name, {"experience": i}, name))
    return gaps


def find_gaps(state: ProfileState, demand: Sequence[Mapping[str, Any]] = ()) -> list[Gap]:
    """Every gap of the profile, in profile order (the questions are ordered later, by the table's
    priority)."""
    p = state.base
    gaps = _search_gaps(state) + _experience_gaps(p)
    for e in p["experiencias"]:
        for h in (c for c in e["conquistas"] if isinstance(c, dict)):
            gaps += [_gap(kind, summary(h), {"story": h["id"]}, h["id"]) for kind in _story_gaps(h)]
    gaps += [_gap("job_technology", d["term"], {"term": d["term"], "jobs": d["jobs"]}) for d in demand]
    if not p["contatos"]["cidade"].strip():
        gaps.append(_gap("city", ""))
    if state.minimum_salary <= 0:
        gaps.append(_gap("salary", ""))
    return gaps


def profile_map(gaps: Sequence[Gap], rows: Sequence[QuestionRow]) -> list[dict[str, Any]]:
    """The map as the screen shows it: each part with how many gaps it still has, in the table's order."""
    return [
        {
            "kind": r["gap"],
            "label": r["label"],
            "missing": sum(1 for g in gaps if g["kind"] == r["gap"]),
            "enabled": r["enabled"],
        }
        for r in sorted(rows, key=lambda r: r["priority"])
    ]


# ------------------------------------------------------------------ 2. the question engine
def build_questions(
    gaps: Sequence[Gap], rows: Sequence[QuestionRow], dismissed: Iterable[str] = ()
) -> list[dict[str, Any]]:
    """The questions for the gaps, highest priority first (ties keep profile order). A gap without an enabled
    row, or whose key was dismissed before ("não tenho"), is not asked."""
    row = {r["gap"]: r for r in rows if r["enabled"]}
    skip = set(dismissed)
    asked = [g for g in gaps if g["kind"] in row and g["key"] not in skip]
    questions = [
        {
            **g,
            "text": row[g["kind"]]["template"].replace("{target}", g["target"]),
            "hint": row[g["kind"]]["hint"],
            "priority": row[g["kind"]]["priority"],
        }
        for g in asked
    ]
    return sorted(questions, key=lambda q: q["priority"])


def job_questions(
    job: Mapping[str, Any],
    state: ProfileState,
    rows: Sequence[QuestionRow],
    dictionary: TechDictionary,
    dismissed: Iterable[str] = (),
) -> list[dict[str, Any]]:
    """Questions for one job's technologies the base lacks: the same gap and answer path as the interview."""
    gaps = [
        {
            "kind": "job_technology",
            "key": f"job_technology:{canonical(t, dictionary)}",
            "target": t,
            "term": t,
        }
        for t in missing_job_terms(job, state.base, dictionary)
    ]
    return build_questions(gaps, rows, dismissed)


# ------------------------------------------------------------------ reading what the site stores
def profile_state(row: Mapping[str, Any]) -> ProfileState:
    """The perfis row as the interview sees it (an old profile with only text is read by from_text)."""
    structured = row.get("perfil_estruturado")
    # JavaScript truthiness, as the site reads it: an empty object is a structured profile
    has_structure = structured not in (None, False, 0, "")
    return ProfileState(
        base=profile_base.normalize(structured)
        if has_structure
        else profile_base.from_text(row.get("perfil") or ""),
        roles=row.get("cargos") or "",
        work_modes=list(row.get("modalidades") or []),
        minimum_salary=row.get("salario_minimo") or 0,
        accepted_cities=list(row.get("cidades_aceitas") or []),
    )


def dismissed_keys(entries: Iterable[Mapping[str, Any]]) -> set[str]:
    """Keys of the gaps answered "não tenho" before (entradas_perfil reports marked dismissed)."""
    reports = (e.get("relatorio") for e in entries)
    return {
        r["key"]
        for r in reports
        if isinstance(r, dict) and r.get("dismissed") and isinstance(r.get("key"), str)
    }


def _is_number(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def parse_question(text: str) -> dict[str, Any] | None:
    """A question as posted by the form (JSON); None when it is not one the engine could have asked."""
    try:
        q = json.loads(text)
    except ValueError:
        return None
    o = q if isinstance(q, dict) else {}
    kind = o.get("kind")
    if kind not in GAP_KINDS or not isinstance(o.get("key"), str) or not isinstance(o.get("text"), str):
        return None
    if kind == "job_technology" and not isinstance(o.get("term"), str):
        return None
    if kind in FIELD and not isinstance(o.get("story"), str) and not _is_number(o.get("experience")):
        return None
    if kind == "experience_without_stories" and not _is_number(o.get("experience")):
        return None
    return o


# ------------------------------------------------------------------ 3. answers
# "não", "não tenho", "nunca usei", "sem mínimo": the person has nothing for this gap; it is not asked again
NEGATIVE = re.compile(rf"^\s*(?:n[ãa]o|nunca|nenhum|nenhuma|nada|sem){JS_B}", re.IGNORECASE)
MAX_NEGATIVE = 60


def is_negative(answer: str) -> bool:
    return bool(NEGATIVE.search(answer)) and len(answer.strip()) <= MAX_NEGATIVE


def _js_round(x: float) -> int:
    """Math.round: halves go up."""
    return math.floor(x + 0.5)


def parse_salary(text: str) -> int | None:
    """ "R$ 8.000", "8 mil", "8,5k", "12000" -> reais per month; None when there is no number."""
    m = re.search(rf"([0-9][0-9.,]*)\s*(mil{JS_B}|k{JS_B})?", text, re.IGNORECASE)
    if not m:
        return None
    digits = re.sub(r"[.,]\Z", "", m.group(1))
    try:
        if re.fullmatch(r"[0-9]{1,3}(?:[.,][0-9]{3})+", digits):
            value = float(re.sub(r"[.,]", "", digits))
        else:
            value = float(digits.replace(",", ".", 1))
    except ValueError:  # "1.2.3": no number (NaN on the site)
        return None
    total = _js_round(value * 1000 if m.group(2) else value)
    return total if total > 0 else None


MODES = (("Remoto", r"remot"), ("Híbrido", r"h[ií]brid"), ("Presencial", r"presencial"))


def parse_work_modes(text: str) -> list[str]:
    """Work modes named in the answer, in the site's order."""
    return [mode for mode, pattern in MODES if re.search(pattern, text, re.IGNORECASE)]


# the organizer's field for each story and experience gap
FIELD = {
    "story_metric": "metrica",
    "story_context": "contexto",
    "story_result": "resultado",
    "story_technologies": "tecnologias",
    "experience_role": "cargo",
    "experience_period": "periodo",
}


def _reais(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def _unique(items: Iterable[str]) -> list[str]:
    return list(dict.fromkeys(items))


def answer_question(
    q: Mapping[str, Any], answer: str, state: ProfileState, dictionary: TechDictionary
) -> Answer:
    """Applies one answer to a copy of the profile. A negative answer changes nothing and marks the gap
    dismissed; an answer the rules do not understand changes nothing and is listed back (the caller keeps the
    text anyway)."""
    text = re.sub(r"[ \t]+", " ", answer.strip())
    report = InterviewReport(filled=[], question=q["text"], key=q["key"])
    if is_negative(text):
        report.dismissed = True
        return Answer(state, report, {})
    read_here = _READ_HERE.get(q["kind"])
    if read_here:
        return read_here(text, state, report)
    return _through_organizer(q, text, state, report, dictionary)


def _roles(text: str, state: ProfileState, report: InterviewReport) -> Answer:
    added = re.sub(r"\n+", ", ", text)
    # added to what is there, never in place of it
    roles = ", ".join(x for x in (state.roles.strip(), added) if x)
    report.filled = [f"Cargos: {added}"]
    return Answer(replace(state, roles=roles), report, {"cargos": roles})


def _work_mode(text: str, state: ProfileState, report: InterviewReport) -> Answer:
    modes = parse_work_modes(text)
    if not modes:
        return _not_understood(state, report, text)
    report.filled = [f"Modalidade: {', '.join(modes)}"]
    return Answer(replace(state, work_modes=modes), report, {"modalidades": modes})


def _salary(text: str, state: ProfileState, report: InterviewReport) -> Answer:
    salary = parse_salary(text)
    if not salary:
        return _not_understood(state, report, text)
    report.filled = [f"Salário mínimo: R$ {_reais(salary)}"]
    return Answer(replace(state, minimum_salary=salary), report, {"salario_minimo": salary})


def _accepted_cities(text: str, state: ProfileState, report: InterviewReport) -> Answer:
    cities = _unique(c for c in (x.strip() for x in re.split(r"[\n,;]|\se\s|\sou\s", text)) if c)
    if not cities:
        return _not_understood(state, report, text)
    accepted = _unique([*state.accepted_cities, *cities])
    report.filled = [f"Cidades para presencial ou híbrido: {', '.join(cities)}"]
    return Answer(replace(state, accepted_cities=accepted), report, {"cidades_aceitas": accepted})


def _city(text: str, state: ProfileState, report: InterviewReport) -> Answer:
    p = copy.deepcopy(state.base)
    city = text.split("\n", 1)[0]
    p["contatos"]["cidade"] = " / ".join(x for x in (p["contatos"]["cidade"].strip(), city) if x)
    report.filled = [f"Cidade: {city}"]
    return Answer(replace(state, base=p), report, {})


# the gaps whose answer is read here; the others go through the organizer
_READ_HERE: dict[str, Callable[[str, ProfileState, InterviewReport], Answer]] = {
    "roles": _roles,
    "work_mode": _work_mode,
    "salary": _salary,
    "accepted_cities": _accepted_cities,
    "city": _city,
}


def _not_understood(state: ProfileState, report: InterviewReport, text: str) -> Answer:
    report.not_understood = [text]
    return Answer(state, report, {})


def _through_organizer(
    q: Mapping[str, Any], text: str, state: ProfileState, report: InterviewReport, dictionary: TechDictionary
) -> Answer:
    """Stories, experiences and story fields: the organizer reads the answer like any raw text."""
    field_ = FIELD.get(q["kind"])
    # the experience by index, as it was when the question was asked; gone since then: read as a story
    index = q.get("experience")
    experiences = state.base["experiencias"]
    asked = experiences[index] if isinstance(index, int) and 0 <= index < len(experiences) else None
    experience = experience_name(asked) if asked else ""
    raw = f"{answer_mark(Question(experience, field_, '', q.get('story')))}{text}" if field_ else text
    chosen = index if q["kind"] == "experience_without_stories" else None
    p, organized = organize(raw, state.base, dictionary, experience=chosen)
    if q["kind"] == "job_technology":
        # the answer is about the asked technology even when it does not name it
        term = q["term"]
        for _, story in organized.stories:
            if all(
                key(canonical(t, dictionary)) != key(canonical(term, dictionary))
                for t in story["tecnologias"]
            ):
                story["tecnologias"].append(term)
        add_skills(p, [term], profile_terms(p, dictionary), organized)
    merged = InterviewReport(
        **{f: getattr(organized, f) for f in Report.__dataclass_fields__},
        question=report.question,
        key=report.key,
        dismissed=report.dismissed,
    )
    merged.filled = organized.filled or []
    return Answer(replace(state, base=p), merged, {})


def summarize(r: InterviewReport) -> str:
    """One line about what an answer added, for the interview's history."""
    if r.dismissed:
        return "Anotado: essa pergunta não volta."

    def plural(n: int, one: str, many: str) -> str:
        return f"{n} {one if n == 1 else many}"

    parts = [
        *(r.filled or []),
        plural(len(r.stories), "história nova", "histórias novas") if r.stories else "",
        plural(len(r.completed), "história completada", "histórias completadas") if r.completed else "",
        f"Experiências novas: {'; '.join(r.new_experiences)}" if r.new_experiences else "",
        f"Skills novas: {', '.join(r.new_skills)}" if r.new_skills else "",
    ]
    said = [x for x in parts if x]
    return " · ".join(said) if said else "Nada novo: a resposta ficou guardada em Textos enviados."
