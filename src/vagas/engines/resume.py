"""The robot's side of the resume: build_resume hands the job to the backend's one engine (app.modules.resumes).

What stays here until "Sobre Mim" moves to the backend (docs/plan.md, step 10): the job's skills the profile has
(skill_match), and the story sentence and ranking that text uses (compose_achievement, relevance).
Nothing is invented and nothing is translated: for English jobs only the generated wording is in English.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from ..modelos import Vaga
from app.modules import profiles as prof
from app.modules.jobs import NOT_INFORMED
from app.modules.jobs import language as text_language
from app.modules.matching import JobTerms
from app.modules.resumes import build_resume_from_stories
from app.modules.rules import (
    active_catalog,
    Catalog,
    Doc,
    join_list,
    key,
    plain,
    skill_key,
)
from .adapters import job_skills as extract_job_skills

MAX_TAGS = 3

# how tags join the action: (default connector, "using", list "and", words that already introduce tools)
_TAG_JOINER = {"pt": ("com", "usando", "e", ("usando", "com")), "en": ("with", "using", "and", ("using", "with"))}


@dataclass
class SkillMatch:
    """What the job asks (job wording, importance order) and which of it the profile has."""

    asked: list[str]
    have: list[str]
    missing: list[str]

    def as_list(self) -> list[dict]:
        """The 'competencias_vaga' value: [{"nome": job wording, "tem": bool}] in the job's order."""
        return [{"nome": s, "tem": s in self.have} for s in self.asked]


def skill_match(profile, job: Vaga, catalog: Catalog | None = None) -> SkillMatch:
    """`profile`: structured dict, or the free text of a text-only profile."""
    asked = extract_job_skills(job, catalog)
    have, missing = prof.match_skills(asked, profile)
    return SkillMatch(asked, have, missing)


# ------------------------------------------------------------------ achievements
def _same_skill(a: str, b: str) -> bool:
    return skill_key(a) == skill_key(b)


def job_wording(text: str, skills: list[str]) -> str:
    """Swap a profile term for the job's name of the same skill ('Postgres' -> 'PostgreSQL') where the exact
    term appears. Never adds words: versions and implied skills are not swapped."""
    doc = Doc(text)
    swaps: list[tuple[int, int, str]] = []
    for s in skills:
        for start, end in doc.spans(key(s), s):
            if plain(text[start:end]) != plain(s) and all(end <= a or start >= b for a, b, _ in swaps):
                swaps.append((start, end, s))
    for start, end, s in sorted(swaps, reverse=True):
        text = text[:start] + s + text[end:]
    return text


def _chosen_tags(tags: list[str], skills: list[str]) -> list[str]:
    """Up to MAX_TAGS tags that match the job (job wording, job order); else the first one or two tags."""
    chosen = []
    for s in skills:
        if any(_same_skill(t, s) for t in tags) and s not in chosen:
            chosen.append(s)
        if len(chosen) == MAX_TAGS:
            break
    return chosen or tags[:2]


def _lower_first(text: str) -> str:
    """Lowercase the first letter unless the first word is an acronym ('SQL', 'AWS')."""
    first = text.split(" ", 1)[0]
    return text if len(first) > 1 and first.isupper() else text[:1].lower() + text[1:]


def _with_tags(action: str, tags: list[str], lang: str) -> str:
    """'reescrevendo a carga' + tags -> 'reescrevendo a carga com Python e Airflow'; 'usando FastAPI' + tags ->
    'usando FastAPI e PostgreSQL'; an action that already has 'com' gets ', usando …'; no action -> 'usando …'."""
    default, using, and_, tool_words = _TAG_JOINER[lang]
    listed = join_list(tags, lang)
    if not action:
        return f"{using} {listed}"
    first = plain(action).split(" ", 1)[0]
    if first in tool_words:  # the action already lists tools: continue the list
        return f"{action} {and_} {tags[0]}" if len(tags) == 1 else f"{action}, {', '.join(tags[:-1])} {and_} {tags[-1]}"
    if f" {tool_words[1]} " in f" {plain(action)} ":
        return f"{action}, {using} {listed}"
    return f"{action} {default} {listed}"


def compose_achievement(achievement, skills: list[str], language: str = "pt") -> str:
    """One bullet. A story becomes 'resultado metrica, acao em <tags>' (Google XYZ: result, measure, how), with
    the job-relevant tags written in the job's wording; the context stays out. A plain string keeps its text."""
    if isinstance(achievement, str):
        return job_wording(achievement, skills)
    a = achievement
    result, measure = a["resultado"].rstrip(". "), a["metrica"].rstrip(". ")
    action = job_wording(a["acao"].rstrip(". "), skills)
    result = job_wording(result, skills)
    tags = [t for t in _chosen_tags(a["tecnologias"], skills) if not Doc(f"{result} {action}").has(skill_key(t), t)]
    lang = text_language(f"{result} {action}") if (result or action) else language
    if tags:
        action = _with_tags(action, tags, lang)
    if result:
        head = " ".join(x for x in (result, measure) if x)
        return ", ".join(x for x in (head, action) if x) + "."
    # no result: the action leads (it starts with the verb) and the measure goes in parentheses
    return f"{action} ({measure})." if measure else f"{action}."


# ------------------------------------------------------------------ ranking
def relevance(text: str, jt: JobTerms, skills: list[str] = ()) -> float:
    """Job skills and required terms count 2, other job terms 1; a number (a measured result) breaks ties."""
    doc = Doc(text)
    strong = {skill_key(s): s for s in skills}
    for k in jt.required:
        strong.setdefault(k, jt.display[k])
    score = sum(2 for k, d in strong.items() if doc.has(k, d))
    score += sum(1 for k in jt.other if k not in strong and doc.has(k, jt.display[k]))
    return score + (0.1 if re.search(r"\d", text) else 0)


def build_resume(structured: dict, job: Vaga, fields: dict, catalog: Catalog | None = None) -> dict:
    """Resume dict for curriculo_pdf.gerar, by the backend's engine (app.modules.resumes): the same the site
    builds. `fields` uses the enriquecer.SCHEMA keys (from the extractor or from Claude), of which titulo,
    requisitos, atividades, frente and idioma are read."""
    catalog = catalog or active_catalog()
    asked = {k: "" if fields.get(k) == NOT_INFORMED else fields.get(k) or "" for k in ("requisitos", "atividades")}
    if not any(asked.values()):
        asked["requisitos"] = job.descricao or ""  # no sections found: the whole description counts
    wanted = {"titulo": fields.get("titulo") or job.titulo, "frente": fields.get("frente", ""),
              "idioma": fields.get("idioma"), **asked}
    return build_resume_from_stories(prof.normalize(structured), wanted, catalog.dictionary, catalog)
