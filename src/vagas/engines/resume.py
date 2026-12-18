"""Job-tailored resume content (same shape as enriquecer.SCHEMA_CURRICULO), assembled from the profile.

The profile is a database of facts; the resume is a per-job selection of them:
- competencies come from what the job asks (extractor.job_skills) that the profile has, written with the
  job's name for the same skill, then the remaining profile skills of those categories; missing skills never appear;
- achievement stories are composed into XYZ bullets (compose_achievement) with the job's technologies first;
  plain-string achievements keep their text (only exact synonym swaps to the job's wording);
- achievements, skill groups and projects are ranked by the job's keywords.
Nothing is invented and nothing is translated: for English jobs only the generated wording is in English.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from ..modelos import Vaga
from app.modules import profiles as prof
from app.modules.jobs import language as text_language
from app.modules.matching import JobTerms
from app.modules.matching import job_terms as _job_terms
from app.modules.rules import (
    IMPLIES,
    AREA_LABEL,
    TRACK_LABEL,
    Catalog,
    cut,
    Doc,
    join_list,
    key,
    plain,
    skill_key,
    strip_version,
)
from .catalog import default_catalog
from .adapters import job_skills as extract_job_skills
from .adapters import posting

MAX_BULLETS = 5
MAX_SKILL_GROUPS = 4
MAX_SKILLS_PER_GROUP = 8
MAX_PROJECTS = 4
MAX_TAGS = 3
SUMMARY_CHARS = 450
SUBTITLE_TERMS = 3

_SUMMARY_TAIL = {"pt": "Experiência prática com {}.", "en": "Hands-on experience with {}."}
_OTHER_SKILLS = {"pt": "Outras competências", "en": "Other skills"}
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


def _ranked(items: list, text_of, jt: JobTerms, skills: list[str] = ()) -> list:
    """Stable sort by relevance, most relevant first (ties keep the profile's order)."""
    scored = sorted(((-relevance(text_of(x), jt, skills), i, x) for i, x in enumerate(items)), key=lambda t: t[:2])
    return [x for _, _, x in scored]


# ------------------------------------------------------------------ sections
def _url(value: str, kind: str) -> str:
    if kind == "email":
        return f"mailto:{value}"
    if re.match(r"https?://", value, re.I):
        return value
    return f"https://{value.lstrip('/')}"


def _short(url: str) -> str:
    return re.sub(r"^https?://(www\.)?", "", url, flags=re.I).rstrip("/")


def contacts(c: dict) -> list[dict]:
    out = []
    if c["email"]:
        out.append({"texto": c["email"], "url": _url(c["email"], "email")})
    if c["telefone"]:
        out.append({"texto": c["telefone"]})
    if c["cidade"]:
        out.append({"texto": c["cidade"]})
    for k in ("linkedin", "github", "portfolio"):
        if c[k]:
            out.append({"texto": _short(c[k]), "url": _url(c[k], "link")})
    return out


def summary(p: dict, have: list[str], language: str) -> str:
    base = cut(" ".join(p["resumo"].split()), SUMMARY_CHARS)
    tail = _SUMMARY_TAIL[language].format(join_list(have[:5], language)) if have else ""
    return " ".join(x for x in (base, tail) if x)


def _fallback_category(skill: str, catalog: Catalog, language: str) -> str:
    """Category for a skill the profile shows only in achievements: its track when the keyword belongs to one."""
    k = skill_key(skill)
    for track, kws in catalog.track_keywords.items():
        if k in kws:
            pt, en = TRACK_LABEL.get(track, AREA_LABEL["backend"])
            return en if language == "en" else pt
    return _OTHER_SKILLS[language]


def skills(p: dict, match: SkillMatch, jt: JobTerms, catalog: Catalog, language: str) -> list[dict]:
    """Competency lines: the job's skills the profile has (job wording, job order) grouped under the profile's
    categories, then the other skills of those categories, then other relevant categories; max MAX_SKILL_GROUPS."""
    atoms = []  # (category, atom) from the profile's skill lists
    for s in p["skills"]:
        for item in prof.split_items(s["itens"]):
            for atom in prof.atoms(item):
                atoms.append((s["categoria"] or _OTHER_SKILLS[language], atom))

    groups: dict[str, list[str]] = {}
    covered: set[str] = set()
    for skill in match.have:
        k = skill_key(skill)
        implied_by = {p_ for p_, implied in IMPLIES.items() if k in implied}
        category = next((c for c, atom in atoms if skill_key(atom) == k), None)
        # "servidores MCP" holds the job's "MCP": the job's wording replaces the profile item
        holder = next(((c, atom) for c, atom in atoms if Doc(atom).has(k, skill)), None) if category is None else None
        if holder:
            category = holder[0]
            covered.add(skill_key(holder[1]))
        category = category or next((c for c, atom in atoms if skill_key(atom) in implied_by), None)
        category = category or _fallback_category(skill, catalog, language)
        # never claim a version the profile does not state: job "Java 17" + profile "Java" shows "Java"
        same = next((atom for _, atom in atoms if skill_key(atom) == k), None)
        shown = same if same and strip_version(skill) != skill and key(same) != key(skill) else skill
        groups.setdefault(category, []).append(shown)
        covered.add(k)

    # the rest of the profile's skills in those categories, the ones the job mentions first
    rest = [(c, a) for c, a in atoms if skill_key(a) not in covered]
    rest = _ranked(rest, lambda ca: ca[1], jt, match.have)
    for category, atom in rest:
        if category in groups and len(groups[category]) < MAX_SKILLS_PER_GROUP and skill_key(atom) not in covered:
            groups[category].append(atom)
            covered.add(skill_key(atom))
    # room left: other categories whose skills the job mentions
    for category, atom in rest:
        if len(groups) >= MAX_SKILL_GROUPS:
            break
        if category not in groups and relevance(atom, jt, match.have) >= 1:
            groups[category] = [a for c, a in rest if c == category and skill_key(a) not in covered][:MAX_SKILLS_PER_GROUP]
            covered |= {skill_key(a) for a in groups[category]}
    return [{"categoria": c, "itens": ", ".join(items)} for c, items in list(groups.items())[:MAX_SKILL_GROUPS] if items]


def experiences(p: dict, jt: JobTerms, match: SkillMatch, language: str) -> list[dict]:
    out = []
    for e in p["experiencias"]:
        if not (e["cargo"] or e["empresa"]):
            continue
        ranked = _ranked(e["conquistas"], prof.achievement_text, jt, match.asked)[:MAX_BULLETS]
        out.append({
            "cargo": e["cargo"], "empresa": e["empresa"], "periodo": e["periodo"], "local": e["local"],
            "topicos": [compose_achievement(a, match.asked, language) for a in ranked],
        })
    return out


def projects(p: dict, jt: JobTerms, match: SkillMatch) -> list[dict]:
    items = [x for x in p["projetos"] if x["nome"] or x["descricao"]]
    ranked = _ranked(items, lambda x: f"{x['nome']} {x['descricao']}", jt, match.asked)[:MAX_PROJECTS]
    return [
        {"nome": x["nome"] or x["descricao"][:40],
         "descricao": " ".join(y for y in (job_wording(x["descricao"], match.asked), x["link"] and f"({x['link']})") if y)}
        for x in ranked
    ]


def education(p: dict) -> list[dict]:
    out = []
    for f in p["formacao"]:
        if not (f["curso"] or f["instituicao"]):
            continue
        period = " ".join(x for x in (f["periodo"], f["status"] and f"({f['status']})") if x)
        out.append({"curso": f["curso"], "instituicao": f["instituicao"], "periodo": period})
    return out


def languages(p: dict) -> list[str]:
    return [" — ".join(x for x in (i["idioma"], i["nivel"]) if x) for i in p["idiomas"] if i["idioma"] or i["nivel"]]


def build_resume(structured: dict, job: Vaga, fields: dict, catalog: Catalog | None = None,
                 match: SkillMatch | None = None) -> dict:
    """Resume dict for curriculo_pdf.gerar. `fields` uses the enriquecer.SCHEMA keys (from the extractor or from
    Claude), of which titulo, requisitos, atividades, frente and idioma are read."""
    catalog = catalog or default_catalog()
    p = prof.normalize(structured)
    language = "en" if fields.get("idioma") == "en" else "pt"
    match = match or skill_match(structured, job, catalog)
    jt = _job_terms(posting(job), fields, prof.terms(p, catalog), catalog)

    label = catalog.label(fields.get("titulo") or job.titulo, fields.get("frente", ""), language)
    subtitle = " | ".join(x for x in (label, " · ".join(match.have[:SUBTITLE_TERMS])) if x)
    return {
        "nome": p["contatos"]["nome"],
        "subtitulo": subtitle,
        "contatos": contacts(p["contatos"]),
        "resumo": summary(p, match.have, language),
        "competencias": skills(p, match, jt, catalog, language),
        "experiencias": experiences(p, jt, match, language),
        "projetos": projects(p, jt, match),
        "formacao": education(p),
        "certificacoes": list(p["certificacoes"]),
        "idiomas": languages(p),
    }
