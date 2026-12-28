""" "Sobre Mim" for one job, from the person's own words. No AI, first person, at most MAX_CHARS:

1. who the person is: the start of the profile's summary ("Engenheiro de dados, com…" -> "Sou
   engenheiro de dados, com…"); without one, the latest role and the years the periods add up to;
2. the two achievements that together show the most of what the job asks (coverage.py), as things the
   person did: a line written in the third person ("Reduziu…") turns into the first ("reduzi…");
3. what else the job asks and the base has, when the text did not name it yet;
4. the job.

It is written in the language of the lines it gets: the profile's, or the translated profile's
(profiles.translate). Nothing is invented: a technology the base does not have, or an area only the job
names, never appears."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from datetime import date
from typing import Any

from app.modules.profiles import looks_like_role, most_recent, years_of_experience
from app.modules.rules import Catalog, TechDictionary

from .stories import JobWords, bullet, cut, job_words, join_list, picked, story_text, text_lang, words_shown

MAX_CHARS = 900
OPENING_CHARS = 260
MAX_ACHIEVEMENTS = 2
MAX_EXTRA_TERMS = 3

T = {
    "pt": {
        "am": "Sou {x}.",
        "have": "Tenho {x}.",
        "role": "Atuo como {role}{where}.",
        "role_years": "Atuo como {role}{where} e somo {years} anos de experiência em tecnologia.",
        "where": " na empresa {company}",
        "did_at": "Na empresa {company}, {x}.",
        "did": "{X}.",
        "also_did": "Também {x}.",
        "work_at": "Entre as minhas entregas na empresa {company}: {x}.",
        "work": "Entre as minhas entregas: {x}.",
        "also_work": "Outra entrega: {x}.",
        "extra": "Do que a vaga pede, também trabalho com {terms}.",
        "closing": "Quero levar essa experiência para a vaga de {title} na empresa {company}.",
        "closing_no_company": "Quero levar essa experiência para a vaga de {title}.",
    },
    "en": {
        "am": "I am {x}.",
        "have": "I have {x}.",
        "role": "I work as {role}{where}.",
        "role_years": "I work as {role}{where} and have {years} years of experience in technology.",
        "where": " at {company}",
        "did_at": "At {company}, I {x}.",
        "did": "I {x}.",
        "also_did": "I also {x}.",
        "work_at": "Among my work at {company}: {x}.",
        "work": "Among my work: {x}.",
        "also_work": "Another delivery: {x}.",
        "extra": "Of what the job asks, I also work with {terms}.",
        "closing": "I would like to bring this experience to the {title} role at {company}.",
        "closing_no_company": "I would like to bring this experience to the {title} role.",
    },
}

# ------------------------------------------------------------------ first person
_IRREGULAR = {
    "fez": "fiz", "refez": "refiz", "foi": "fui", "teve": "tive", "obteve": "obtive", "manteve": "mantive",
    "pôs": "pus", "propôs": "propus", "trouxe": "trouxe", "deu": "dei", "está": "estou", "é": "sou",
}  # fmt: skip
_NOT_THIRD = {"sou", "vou", "dou", "estou", "eu", "meu", "seu", "teu", "museu", "europeu", "ou"}
_FIRST = re.compile(r"(?:[a-zà-ú]{2,}ei|[a-zà-ú]{3,}[ií]|sou|estou|fui|tive|pus|trouxe|fiz|vi)\Z")
_ENGLISH_PAST = re.compile(r"(?:[a-z]{2,}ed|built|led|wrote|cut|made|ran|took|brought|grew|won|kept|set)\Z")
_ENGLISH = re.compile(r"\b(?:with|and|the|for|of|by|using|engineer|developer|analyst)\b", re.IGNORECASE)
_AFTER_AND = re.compile(r"(?<= e )([A-Za-zÀ-ú]+)")


def _verb(word: str) -> str:
    """A third-person past verb in the first person ("reduziu" -> "reduzi"); any other word as it is."""
    w = word.lower()
    if w in _IRREGULAR:
        return _IRREGULAR[w]
    if w in _NOT_THIRD:
        return word
    for ending, first in (("gou", "guei"), ("cou", "quei"), ("çou", "cei"), ("ou", "ei"), ("uiu", "uí")):
        if w.endswith(ending):
            return w.removesuffix(ending) + first
    return w[:-2] + "i" if w.endswith(("eu", "iu")) else word


def first_person(text: str) -> str:
    """The line with its leading verb, and the ones joined to it by "e", in the first person."""
    first, _, rest = text.partition(" ")
    verb = _verb(first)
    if verb == first:
        return text
    return f"{verb} {_AFTER_AND.sub(lambda m: _verb(m.group()), rest)}".strip()


def _lower_first(text: str) -> str:
    """Lowercase first letter, except in a name with other capitals ("SQL", "GitLab") or a single letter."""
    first = text.split(" ", 1)[0]
    return text if first[1:] != first[1:].lower() else text[:1].lower() + text[1:]


# ------------------------------------------------------------------ sentences
def _clause(text: str, limit: int) -> str:
    """The text up to ``limit``, ended at a comma outside parentheses when there is one."""
    if len(text) <= limit:
        return text
    commas = [m.start() for m in re.finditer(r",\s", text[:limit])]
    whole = [i for i in commas if text.count("(", 0, i) == text.count(")", 0, i)]
    return text[: whole[-1]] if whole else cut(text, limit)


def _opening(base: Mapping[str, Any], lang: str, today: date | None) -> str:
    t = T[lang]
    sentence = re.split(r"(?<=[.!?])\s+(?=[A-ZÀ-Ú])", base["resumo"].strip(), maxsplit=1)[0].rstrip(". ")
    sentence = _clause(sentence, OPENING_CHARS)
    start = " ".join(sentence.split(" ")[:4])
    if re.match(r"(?:sou|atuo|trabalho|tenho|i am|i'm|i work|i have)\b", start, re.IGNORECASE):
        return f"{sentence}."
    if re.match(r"(?:experi[eê]ncia|experience)\b", start, re.IGNORECASE):
        return t["have"].format(x=_lower_first(sentence))
    if looks_like_role(start) or re.match(r"profissional\b", start, re.IGNORECASE):
        x = _lower_first(sentence)
        article = "" if lang == "pt" else "an " if x[:1] in "aeiou" else "a "
        return t["am"].format(x=article + x)
    recent = most_recent(base["experiencias"], today)
    if not recent or not recent["cargo"]:
        return ""
    years = years_of_experience(base["experiencias"], today)
    where = t["where"].format(company=recent["empresa"]) if recent["empresa"] else ""
    return t["role_years" if years else "role"].format(role=recent["cargo"], where=where, years=years)


def _done(line: str, company: str, before: str | None, lang: str) -> str:
    """One achievement as a sentence; ``before``: the company of the sentence right before it."""
    x = re.split(r";\s", line.strip().rstrip(". "), maxsplit=1)[0]  # the first of the facts of a long line
    if lang == "pt":
        x = first_person(x)
        did = _FIRST.match(x.split(" ", 1)[0].lower())
    else:
        did = _ENGLISH_PAST.match(x.split(" ", 1)[0].lower())
    kind = "did" if did else "work"
    if company == before:
        kind = f"also_{kind}"
    elif company:
        kind = f"{kind}_at"
    return T[lang][kind].format(company=company, x=_lower_first(x) if did else x, X=x[:1].upper() + x[1:])


def _achievements(base: Mapping[str, Any], jw: JobWords, lang: str, room: int) -> list[str]:
    every = [
        (e["empresa"].strip(), c) for e in base["experiencias"] for c in e["conquistas"] if bullet(c, jw)
    ]
    chosen = picked([every], lambda x: story_text(x[1]), jw, MAX_ACHIEVEMENTS)[0]
    out: list[str] = []
    before = None
    for company, c in chosen:
        sentence = _done(bullet(c, jw), company, before, lang)
        if len(sentence) + 1 > room:
            if out:
                break
            sentence = cut(sentence, room - 1)
        out.append(sentence)
        room -= len(sentence) + 1
        before = company
    return out


def job_title(title: str) -> str:
    """The job's title without what companies add to it: "Data Engineer (remote) | X" -> "Data Engineer"."""
    short = re.sub(r"\s+\([^)]*\)", "", re.split(r"\s+\|\s+", title.strip(), maxsplit=1)[0]).strip()
    return short or title.strip()


def base_language(base: Mapping[str, Any]) -> str:
    """The language the profile is written in: "en" when more lines read as English than as Portuguese."""
    lines = [base["resumo"], *(story_text(c) for e in base["experiencias"] for c in e["conquistas"])]
    portuguese = [x for x in lines if text_lang(x) == "pt"]
    english = [x for x in lines if x not in portuguese and _ENGLISH.search(x)]
    return "en" if len(english) > len(portuguese) else "pt"


def write_about_me(  # noqa: PLR0913 - the engine's inputs
    base: dict[str, Any],
    job: Mapping[str, Any],
    dictionary: TechDictionary,
    catalog: Catalog,
    today: date | None = None,
    *,
    written: str | None = None,
) -> str:
    """The text for ``job`` ({titulo, empresa?, requisitos, atividades?}) from ``base`` (the structured
    profile). ``written``: the language of a translated base."""
    lang = written or base_language(base)
    t = T[lang]
    jw = job_words(base, job, dictionary, catalog, written)
    company = (job.get("empresa") or "").strip()
    closing = t["closing" if company else "closing_no_company"].format(
        title=cut(job_title(job["titulo"]), 120), company=cut(company, 80)
    )
    parts = [x for x in [_opening(base, lang, today)] if x]
    parts += _achievements(base, jw, lang, MAX_CHARS - len(" ".join([*parts, closing])) - 1)
    named = jw.names(" ".join(parts))
    extra: Sequence[str] = [w for w in words_shown(base, jw) if jw.key_of(w) not in named][:MAX_EXTRA_TERMS]
    if extra:
        sentence = t["extra"].format(terms=join_list(extra, lang))
        if len(" ".join([*parts, sentence, closing])) <= MAX_CHARS:
            parts.append(sentence)
    return " ".join([*parts, closing])
