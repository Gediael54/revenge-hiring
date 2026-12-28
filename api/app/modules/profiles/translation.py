"""The profile in another language, line by line. The translations are data (table ``profile_translations``):
the robot asks for the missing ones once per line, not once per job, and everything here is rules.

- ``source_lines``: what has to be translated. Names, companies, institutions, contacts, technologies and a
  story's context (it never goes into a text) stay as they are.
- ``translate``: the whole profile in the other language, or None while any line has no translation: a resume
  is never half in each language.
- ``faithful``: a translation is only kept when it has the same numbers and the same technology names."""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping

from app.modules.rules import TechDictionary

from .interview import canonical
from .organizer import key, technologies_in
from .structured import ProfileData, clean, normalize

LANGUAGES = ("pt", "en")
STORY_FIELDS = ("resultado", "metrica", "acao")

_LETTER = re.compile(r"[^\W\d_]")
_NUMBER = re.compile(r"[0-9]+(?:[.,][0-9]+)*")


def other_language(language: str) -> str:
    return "pt" if language == "en" else "en"


def _map_lines(p: ProfileData, change: Callable[[str, str], str]) -> ProfileData:
    """The profile with ``change(field, line)`` in the place of every line that can be translated."""

    def fields(item: Mapping[str, str], names: tuple[str, ...]) -> dict[str, str]:
        return {**item, **{k: change(k, item[k]) for k in names}}

    return {
        **p,
        "resumo": change("resumo", p["resumo"]),
        "skills": [fields(s, ("categoria", "itens")) for s in p["skills"]],
        "experiencias": [
            {
                **fields(e, ("cargo", "periodo", "local")),
                "conquistas": [
                    fields(c, STORY_FIELDS) if isinstance(c, Mapping) else change("conquista", c)
                    for c in e["conquistas"]
                ],
            }
            for e in p["experiencias"]
        ],
        "formacao": [fields(f, ("curso", "periodo", "status")) for f in p["formacao"]],
        "certificacoes": [change("certificacao", c) for c in p["certificacoes"]],
        "idiomas": [fields(i, ("idioma", "nivel")) for i in p["idiomas"]],
        "projetos": [fields(x, ("nome", "descricao")) for x in p["projetos"]],
    }


def source_lines(profile: ProfileData) -> dict[str, str]:
    """{line: the field it is in}, without repeats; a line without letters ("2020 - 2024") needs nothing."""
    found: dict[str, str] = {}

    def collect(field: str, line: str) -> str:
        if _LETTER.search(line):
            found.setdefault(clean(line), field)
        return line

    _map_lines(normalize(profile), collect)
    return found


def translate(profile: ProfileData, known: Mapping[str, str]) -> ProfileData | None:
    """``known``: {line: its translation}."""
    p = normalize(profile)
    if any(line not in known for line in source_lines(p)):
        return None
    return _map_lines(p, lambda _field, line: known.get(clean(line), line))


def _numbers(text: str) -> list[str]:
    """Digits only: "1.735" and "1,735" are the same number written in two languages."""
    return sorted(re.sub(r"[.,]", "", n) for n in _NUMBER.findall(text))


_SAME_WORD = {"ia": "ai", "dados": "data"}
COGNATE_LETTERS = 4  # "Modelagem" and "Modeling", "Agentes" and "Agentic"


def _words(text: str) -> set[str]:
    """Without the plural: "KPIs" and "KPI" are one word."""
    return {_SAME_WORD.get(w, w).removesuffix("s") for w in re.findall(r"[a-z0-9+#]+", key(text))}


def _is_name(word: str) -> bool:
    """A capital and no accent: "Kafka", "MCP"; not "dashboards" or "Orquestração", which translate."""
    return word != word.lower() and word.isascii()


def _same_technologies(line: str, other: str, dictionary: TechDictionary) -> bool:
    """Every technology ``line`` names is in ``other`` too: the dictionary knows both names ("Agentes de IA",
    "AI Agents"), or each of its names is there, the same or as a cognate ("Modelagem de Dados", "Data
    Modeling")."""
    there = {canonical(t, dictionary) for t in technologies_in(other, dictionary)}
    named = [t for t in technologies_in(line, dictionary) if canonical(t, dictionary) not in there]
    words = _words(other)
    starts = {w[:COGNATE_LETTERS] for w in words if len(w) >= COGNATE_LETTERS}
    wanted = _words(" ".join(w for t in named for w in t.split() if _is_name(w)))
    return all(w in words or w[:COGNATE_LETTERS] in starts for w in wanted)


def faithful(source: str, text: str, dictionary: TechDictionary) -> bool:
    """The translation says something, with the numbers and the technologies of the line, no more, no less."""
    return (
        bool(text.strip())
        and _numbers(source) == _numbers(text)
        and _same_technologies(source, text, dictionary)
        and _same_technologies(text, source, dictionary)
    )
