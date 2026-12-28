"""The profile's lines in the other language (table profile_translations). Claude translates each line once,
when it is new or changed; from then on the engines write the jobs in that language, without a call per job.

A translation that changes a number or a technology is refused (profiles.faithful) and asked for again, once
in the same run and then in the next one; while one line is missing, the jobs in that language go to Claude
(engines.needs_claude)."""

from __future__ import annotations

import json
import logging
from collections.abc import Iterable, Mapping
from typing import Any, Protocol

from app.modules.profiles import faithful, other_language, source_lines
from app.modules.resumes import base_language
from app.modules.rules import Catalog
from app.shared.claude import claude_json

from .search_profile import SearchProfile

log = logging.getLogger(__name__)

ATTEMPTS = 2

NAMES = {"pt": "Brazilian Portuguese", "en": "English"}
SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "lines": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"n": {"type": "integer"}, "text": {"type": "string"}},
                "required": ["n", "text"],
            },
        }
    },
    "required": ["lines"],
}
SYSTEM = (
    "You translate the lines of a person's resume. Answer only in the JSON asked for. Translate what is "
    "written: never add, drop or improve a fact."
)
RULES = """\
Translate each line below to {language}, as a native professional of the area would write it in a resume.

- Answer one item per line, with the same "n".
- Keep every number, in digits, in the format of the target language ("1.735" in Portuguese is "1,735" in English;
  "03/2021" stays "03/2021"). Never write a digit as a word, or a word as a digit: "mai/2026" is "May 2026", not
  "05/2026".
- Keep the names of technologies, products and companies exactly as they are. A line that needs no translation is
  repeated as it is.
- A result or an achievement starts with a verb in the past, without the pronoun ("Reduzi o custo" -> "Reduced the
  cost"; to Portuguese, in the first person: "Reduced the cost" -> "Reduzi o custo").
- "acao" is how it was done and follows a comma: a gerund, in lowercase ("reescrevendo a carga" -> "rewriting the load").
- "metrica" follows the result in the same sentence ("de 12 h para 11 min" -> "from 12 h to 11 min").

Lines:
{lines}
"""  # noqa: E501 - the prompt's own lines


class TranslationStore(Protocol):
    def save_profile_translations(self, rows: list[dict[str, str]]) -> None: ...


def _ask(lines: Mapping[str, str], language: str) -> dict[str, str]:
    """{line: what Claude answered for it}; a line without an answer is left out."""
    sources = list(lines)
    listed = "\n".join(
        json.dumps({"n": i, "field": lines[s], "text": s}, ensure_ascii=False) for i, s in enumerate(sources)
    )
    answer = claude_json(RULES.format(language=NAMES[language], lines=listed), SCHEMA, system=SYSTEM)
    return {sources[x["n"]]: x["text"].strip() for x in answer["lines"] if 0 <= x["n"] < len(sources)}


def _translate(lines: Mapping[str, str], language: str, catalog: Catalog) -> dict[str, str]:
    """{line: its translation}, only the ones that say the same as the line."""
    done: dict[str, str] = {}
    for _ in range(ATTEMPTS):
        left = {s: field for s, field in lines.items() if s not in done}
        if left:
            done.update({s: t for s, t in _ask(left, language).items() if faithful(s, t, catalog.dictionary)})
    return done


def refresh(store: TranslationStore, profiles: Iterable[SearchProfile], catalog: Catalog) -> None:
    """Stores the missing translations of each profile and hands them to it. A failure only means that the
    jobs in the other language go to Claude."""
    for p in profiles:
        if p.base is None:
            continue
        language = other_language(base_language(p.base))
        known = p.translations.setdefault(language, {})
        missing = {line: field for line, field in source_lines(p.base).items() if line not in known}
        if not missing:
            continue
        try:
            new = _translate(missing, language, catalog)
            store.save_profile_translations(
                [{"perfil_id": p.id, "language": language, "source": s, "text": t} for s, t in new.items()]
            )
        except Exception as error:
            # the kind of error only: its text could carry the person's lines, and run logs are public
            log.warning("[%s] could not translate the profile: %s", p.label, type(error).__name__)
            continue
        known.update(new)
        log.info(
            "[%s] %d lines translated to %s, %d refused or not answered",
            p.label,
            len(new),
            language,
            len(missing) - len(new),
        )
