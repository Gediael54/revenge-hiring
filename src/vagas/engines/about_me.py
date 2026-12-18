"""'Sobre Mim' text from templates: 3 or 4 first-person sentences in the job's language, at most MAX_CHARS.

1. current role (and company), plus years of experience when the periods allow computing them;
2. up to three job skills the profile has, in the job's wording (or the profile's first skills when none match);
3. the achievement that best matches the job: a story becomes "Num cenário em que <contexto>, <its bullet composed
   for this job>"; a plain string is quoted as is (achievement content stays in the profile's language);
4. the job title and company.
"""
from __future__ import annotations

from datetime import date

from ..modelos import Vaga
from app.modules import profiles as prof
from app.modules.matching import job_terms as _job_terms
from app.modules.rules import Catalog, cut, join_list
from .catalog import default_catalog
from .resume import SkillMatch, _lower_first, compose_achievement, job_wording, relevance, skill_match
from .adapters import posting

MAX_CHARS = 900

_T = {
    "pt": {
        "role_years": "Atuo como {cargo}{onde} e somo {anos} anos de experiência em tecnologia.",
        "role": "Atuo como {cargo}{onde}.",
        "area": "Tenho experiência em {area}.",
        "where": " na empresa {empresa}",
        "stack_match": "No dia a dia trabalho com {lista}, pontos centrais desta vaga.",
        "stack": "Minha base técnica inclui {lista}.",
        "story": "Num cenário em que {contexto}, {feito}.",
        "result": "Um resultado que resume meu trabalho: {conquista}",
        "closing": "Quero levar essa experiência para a vaga de {titulo} na empresa {empresa}.",
        "closing_no_company": "Quero levar essa experiência para a vaga de {titulo}.",
    },
    "en": {
        "role_years": "I work as {cargo}{onde} and have {anos} years of experience in technology.",
        "role": "I work as {cargo}{onde}.",
        "area": "I have experience in {area}.",
        "where": " at {empresa}",
        "stack_match": "My day-to-day work involves {lista}, which are central to this role.",
        "stack": "My technical background includes {lista}.",
        "story": "In a situation where {contexto}: {feito}.",
        "result": "A result that sums up my work: {conquista}",
        "closing": "I would like to bring this experience to the {titulo} role at {empresa}.",
        "closing_no_company": "I would like to bring this experience to the {titulo} role.",
    },
}


def _sentence(text: str) -> str:
    text = text.strip()
    return text if text.endswith((".", "!", "?", "…")) else f"{text}."


def _story_sentence(story: dict, skills: list[str], lang: str, limit: int) -> str:
    """'Num cenário em que <contexto>, <bullet composed for this job>' (without context: the bullet alone)."""
    t = _T[lang]
    bullet = compose_achievement(story, skills, lang)
    context = story["contexto"].rstrip(". ")
    if not context:
        return t["result"].format(conquista=bullet)
    sentence = t["story"].format(contexto=_lower_first(context), feito=_lower_first(bullet).rstrip("."))
    return sentence if len(sentence) <= limit else cut(sentence, limit)


def write_about_me(
    structured: dict, job: Vaga, fields: dict, today: date | None = None, catalog: Catalog | None = None,
    match: SkillMatch | None = None,
) -> str:
    catalog = catalog or default_catalog()
    p = prof.normalize(structured)
    lang = "en" if fields.get("idioma") == "en" else "pt"
    t = _T[lang]
    match = match or skill_match(structured, job, catalog)
    terms = prof.terms(p, catalog)
    jt = _job_terms(posting(job), fields, terms, catalog)

    parts = []
    recent = prof.most_recent(p["experiencias"], today)
    years = prof.years_of_experience(p["experiencias"], today)
    if recent and recent["cargo"]:
        where = t["where"].format(empresa=recent["empresa"]) if recent["empresa"] else ""
        parts.append(t["role_years" if years else "role"].format(cargo=recent["cargo"], onde=where, anos=years))
    else:
        area = catalog.label(fields.get("titulo") or job.titulo, fields.get("frente", ""), lang)
        parts.append(t["area"].format(area=area))

    if match.have:
        parts.append(t["stack_match"].format(lista=join_list(match.have[:3], lang)))
    else:
        own = [terms[k] for k in list(terms)[:3]]
        if own:
            parts.append(t["stack"].format(lista=join_list(own, lang)))

    achievements = [a for e in p["experiencias"] for a in e["conquistas"]]
    # max keeps the first on ties
    best = max(achievements, key=lambda a: relevance(prof.achievement_text(a), jt, match.asked), default=None)

    title = fields.get("titulo") or job.titulo
    company = fields.get("empresa") or job.empresa
    closing = t["closing"].format(titulo=title, empresa=company) if company else t["closing_no_company"].format(titulo=title)

    if best is not None:
        room = max(80, MAX_CHARS - len(" ".join(parts)) - len(closing) - 2)
        if isinstance(best, dict):
            parts.append(_story_sentence(best, match.asked, lang, room))
        else:
            prefix = t["result"].format(conquista="")
            parts.append(prefix + _sentence(cut(job_wording(best, match.asked), max(40, room - len(prefix)))))
    parts.append(closing)
    return cut(" ".join(parts), MAX_CHARS)
