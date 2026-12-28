"""Text helpers shared by the engines: accent-free normalization, term matching with synonyms, sentences.

The technology vocabulary (synonyms, implied skills, case-sensitive terms) is data: the tables
technology_synonyms, technology_implications and technology_case_sensitive, loaded with the catalog
(Catalog.from_rows) and installed once per process with ``install``. ``key``, ``forms`` and ``Doc`` read the
installed vocabulary and fail loudly when there is none, so a term is never matched without its synonyms.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

_BEFORE = r"(?<![a-z0-9])"
_AFTER = r"(?![a-z0-9])"


def strip_accents(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text or "") if not unicodedata.combining(c))


def plain(text: str) -> str:
    """Lowercase, accent-free, single spaces."""
    return re.sub(r"\s+", " ", strip_accents(text).lower()).strip()


class VocabularyNotInstalledError(RuntimeError):
    """A term lookup ran before the vocabulary was loaded (rules.install)."""


@dataclass(frozen=True)
class Vocabulary:
    """synonyms: groups of surface forms that mean the same skill, the canonical key first; implies: knowing
    the key implies knowing each listed skill (never used to rename); case_sensitive: terms that only count
    written with the same capitalization ("Go", not "go")."""

    synonyms: tuple[tuple[str, ...], ...] = ()
    implies: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    case_sensitive: frozenset[str] = frozenset()
    group_of: Mapping[str, tuple[str, ...]] = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "group_of", {form: group for group in self.synonyms for form in group})

    @classmethod
    def from_rows(
        cls,
        synonyms: Sequence[Mapping[str, Any]],
        implications: Sequence[Mapping[str, Any]],
        case_sensitive: Sequence[Mapping[str, Any]],
    ) -> Vocabulary:
        """From the rows of technology_synonyms, technology_implications and technology_case_sensitive."""
        groups: dict[str, list[str]] = {}
        for r in sorted(synonyms, key=lambda r: (str(r["canonical"]), int(r["position"]))):
            groups.setdefault(str(r["canonical"]), []).append(str(r["form"]))
        implies: dict[str, list[str]] = {}
        for r in implications:
            implies.setdefault(str(r["skill"]), []).append(str(r["implied"]))
        return cls(
            synonyms=tuple(tuple(forms) for forms in groups.values()),
            implies={k: tuple(v) for k, v in implies.items()},
            case_sensitive=frozenset(str(r["term"]) for r in case_sensitive),
        )

    def key(self, term: str) -> str:
        """Canonical key of a term: 'Apache Airflow' and 'airflow' share the key 'airflow'."""
        p = plain(term)
        return self.group_of[p][0] if p in self.group_of else p

    def forms(self, term_key: str) -> tuple[str, ...]:
        return self.group_of.get(term_key, (term_key,))


_installed: list[Vocabulary] = []  # at most one: the vocabulary of the installed catalog


def install_vocabulary(vocabulary: Vocabulary) -> None:
    _installed[:] = [vocabulary]


_trial: ContextVar[Vocabulary | None] = ContextVar("trial_vocabulary", default=None)


@contextmanager
def trying(vocabulary: Vocabulary) -> Iterator[None]:
    """The lookups made inside use this vocabulary, for this request only: a draft being checked never reaches
    the others running in the same process."""
    token = _trial.set(vocabulary)
    try:
        yield
    finally:
        _trial.reset(token)


def vocabulary() -> Vocabulary:
    trial = _trial.get()
    if trial is not None:
        return trial
    if not _installed:
        raise VocabularyNotInstalledError("load the catalog (Catalog.from_rows) and install it first")
    return _installed[0]


def key(term: str) -> str:
    """Canonical key of a term in the installed vocabulary."""
    return vocabulary().key(term)


def forms(term_key: str) -> tuple[str, ...]:
    return vocabulary().forms(term_key)


@lru_cache(maxsize=4096)
def _pattern(form: str, case_sensitive: bool) -> re.Pattern[str]:
    body = re.escape(form).replace(r"\ ", r"[\s\-]+")
    if case_sensitive:
        return re.compile(r"(?<![A-Za-z0-9])" + body + r"(?![A-Za-z0-9])")
    return re.compile(_BEFORE + body + _AFTER)


def _base(text: str) -> str:
    """One accent-free character per original character, so positions map back to the original text."""
    return "".join(unicodedata.normalize("NFKD", c)[0] for c in text)


def _variants(form: str, display: str) -> set[str]:
    """Exact spellings accepted for a case-sensitive form: all caps, "Go", or the display form as written."""
    variants = {form.upper(), "Go"} if form == "go" else {form.upper()}
    if display and plain(display) == form:
        variants.add(_base(display).strip())
    return variants


class Doc:
    """A piece of text prepared for repeated term lookups."""

    def __init__(self, text: str) -> None:
        self.text = text or ""
        self.raw = _base(self.text)
        self.low = "".join(c.lower()[0] for c in self.raw)

    def spans(self, term_key: str, display: str = "") -> list[tuple[int, int]]:
        """(start, end) of every occurrence of any form of the term, sorted; positions are in self.text."""
        out: list[tuple[int, int]] = []
        words = vocabulary()
        for form in words.forms(term_key):
            if form in words.case_sensitive:
                out += [
                    m.span() for v in _variants(form, display) for m in _pattern(v, True).finditer(self.raw)
                ]
            else:
                out += [m.span() for m in _pattern(form, False).finditer(self.low)]
        # "Apache Airflow" also contains "Airflow": keep only the longest of overlapping matches
        kept: list[tuple[int, int]] = []
        for start, end in sorted(set(out), key=lambda sp: (sp[0], -sp[1])):
            if kept and start < kept[-1][1]:
                continue
            kept.append((start, end))
        return kept

    def find(self, term_key: str, display: str = "") -> int:
        """Position of the first occurrence of any form of the term, or -1."""
        found = self.spans(term_key, display)
        return found[0][0] if found else -1

    def count(self, term_key: str, display: str = "") -> int:
        return len(self.spans(term_key, display))

    def has(self, term_key: str, display: str = "") -> bool:
        return bool(self.spans(term_key, display))


_VERSION = re.compile(r"\s+\d+(?:\.\d+)*(?:\.x)?$")


def strip_version(term: str) -> str:
    """'Java 17' -> 'Java'; 'Python 3.11' -> 'Python'."""
    return _VERSION.sub("", term.strip())


def skill_key(term: str) -> str:
    """Key used to compare skills: synonyms collapse and a trailing version is ignored."""
    return key(strip_version(term))


def find_terms(doc: Doc, candidates: dict[str, str]) -> list[str]:
    """Keys of the candidate terms ({key: display}) present in the doc, in order of first appearance."""
    found = [(pos, k) for k, display in candidates.items() if (pos := doc.find(k, display)) >= 0]
    return [k for _, k in sorted(found)]


_BULLET = re.compile(r"^\s*(?:[-•*·–—▪●◦]|\d{1,2}[.)])\s*")  # noqa: RUF001 (the en dash is a bullet)


def clean_item(line: str) -> str:
    return _BULLET.sub("", line).strip().strip(";").strip()


def sentences(text: str) -> list[str]:
    """Lines and sentences of a text, without bullets and empty pieces."""
    out: list[str] = []
    for raw in (text or "").splitlines():
        line = clean_item(raw)
        if not line:
            continue
        # the line is already stripped and the separator takes the whole run of spaces: no piece is empty
        out.extend(re.split(r"(?<=[.!?;])\s+(?=[A-ZÀ-Ý0-9])", line))
    return out


def join_list(items: list[str], language: str = "pt") -> str:
    """['a', 'b', 'c'] -> 'a, b e c' (or 'a, b and c')."""
    items = [i for i in items if i]
    if len(items) <= 1:
        return "".join(items)
    last = " and " if language == "en" else " e "
    return ", ".join(items[:-1]) + last + items[-1]


def cut(text: str, limit: int, ellipsis: str = "…") -> str:
    """Cut at a word boundary so the result has at most `limit` characters."""
    text = text.strip()
    if len(text) <= limit:
        return text
    head = text[: limit - len(ellipsis)].rsplit(" ", 1)[0].rstrip(" ,;:.")
    return head + ellipsis
