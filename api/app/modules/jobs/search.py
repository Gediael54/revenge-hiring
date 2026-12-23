"""The jobs search box. ``search_query`` turns it into the database's full-text search (Postgres websearch
syntax: "phrase", OR, -word), without accents and without the field filters ("empresa:itaú"); ``matcher`` then
applies the whole query, operators and fields included, to each job found:

    python airflow                 both words
    python OR go, python | go      either one
    -estágio, NOT estágio          without the word
    "engenheiro de dados"          the phrase
    (python OR go) AND remoto      parentheses
    empresa:itaú  titulo:sênior    only in that field

Accents and case do not count, each term matches as a piece of the text, and a stray operator or parenthesis
is ignored: a search never fails."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from .listing import plain

MAX_SEARCH_CHARS = 200

_FIELD = re.compile(r'-?[a-zA-ZÀ-ú]+:("[^"]*"|\S+)')
_COMBINING = re.compile("[\u0300-\u036f]")
_SPACES = re.compile(r"\s+")
# "AND", "E", "OU" as whole words (ASCII word boundaries, as in JavaScript)
_CONNECTOR = re.compile(r"(?<![A-Za-z0-9_])(AND|E|OU)(?![A-Za-z0-9_])", re.IGNORECASE)


def search_query(text: str) -> str:
    """The search box text as a websearch query: no field filters, no parentheses, no accents; "ou" is OR and
    "e"/"and" are dropped (websearch joins words with AND already)."""
    bare = _COMBINING.sub(
        "", unicodedata.normalize("NFD", _FIELD.sub(" ", text).replace("(", " ").replace(")", " "))
    )
    words = _CONNECTOR.sub(lambda m: "OR" if m.group(1).lower() == "ou" else "", _SPACES.sub(" ", bare))
    return _SPACES.sub(" ", words).strip()


# field of the search syntax -> the job's columns
SEARCH_FIELDS: Mapping[str, tuple[str, ...]] = {
    "titulo": ("titulo",),
    "empresa": ("empresa",),
    "local": ("localizacao", "tipo"),
    "fonte": ("origem",),
    "requisitos": ("requisitos",),
    "frente": ("frente",),
    "contrato": ("contrato",),
    "salario": ("salario",),
    "senioridade": ("senioridade",),
}
_EVERY_COLUMN = tuple(column for columns in SEARCH_FIELDS.values() for column in columns)

Job = Mapping[str, Any]
Matcher = Callable[[Job], bool]

_TOKEN = re.compile(r'\s*(\(|\)|-?(?:[a-zA-ZÀ-ú]+:)?"[^"]*"|[^\s()]+)')
_FIELD_TERM = re.compile(r"([a-zA-ZÀ-ú]+):(.+)")
_OPERATORS = {
    "or": "or",
    "ou": "or",
    "|": "or",
    "and": "and",
    "e": "and",
    "&": "and",
    "not": "not",
    "nao": "not",
}


@dataclass(frozen=True)
class _Token:
    kind: str  # "(", ")", "or", "and", "not" or "term"
    value: str = ""
    columns: tuple[str, ...] = _EVERY_COLUMN
    negated: bool = False


def _term(raw: str) -> _Token:
    negated = raw.startswith("-") and len(raw) > 1
    raw = raw[1:] if negated else raw
    columns = _EVERY_COLUMN
    found = _FIELD_TERM.fullmatch(raw)
    if found and plain(found.group(1)) in SEARCH_FIELDS:
        columns = SEARCH_FIELDS[plain(found.group(1))]
        raw = found.group(2)
    return _Token("term", plain(raw.removeprefix('"').removesuffix('"')).strip(), columns, negated)


def _tokens(text: str) -> list[_Token]:
    """The query's tokens, without empty terms and without a ")" that closes nothing."""
    tokens: list[_Token] = []
    depth = 0
    for raw in _TOKEN.findall(text):
        if raw == ")" and depth == 0:
            continue
        depth += {"(": 1, ")": -1}.get(raw, 0)
        kind = raw if raw in ("(", ")") else _OPERATORS.get(plain(raw))
        token = _Token(kind) if kind else _term(raw)
        if token.kind != "term" or token.value:
            tokens.append(token)
    return tokens


def _contains(token: _Token) -> Matcher:
    # a separator no search has: a term never matches across two columns
    return lambda job: token.value in plain("\x01".join(str(job.get(c) or "") for c in token.columns))


def _not(m: Matcher) -> Matcher:
    return lambda job: not m(job)


def _join(parts: list[Matcher], how: Callable[[Any], bool]) -> Matcher | None:
    if len(parts) <= 1:
        return parts[0] if parts else None
    return lambda job: how(p(job) for p in parts)


class _Parser:
    def __init__(self, tokens: list[_Token]) -> None:
        self.tokens = tokens
        self.at = 0

    def _next_is(self, *kinds: str) -> bool:
        return self.at < len(self.tokens) and self.tokens[self.at].kind in kinds

    def either(self) -> Matcher | None:
        parts = [self.every()]
        while self._next_is("or"):
            self.at += 1
            parts.append(self.every())
        return _join([p for p in parts if p], any)

    def every(self) -> Matcher | None:
        parts = []
        while self.at < len(self.tokens) and not self._next_is(")", "or"):
            if self._next_is("and"):
                self.at += 1
                continue
            parts.append(self.one())
        return _join([p for p in parts if p], all)

    def one(self) -> Matcher | None:
        token = self.tokens[self.at] if self.at < len(self.tokens) else _Token("and")
        self.at += 1
        if token.kind == "not":
            target = self.one()
            return _not(target) if target else None
        if token.kind == "(":
            inside = self.either()
            self.at += self._next_is(")")
            return inside
        if token.kind == "term":
            return _not(_contains(token)) if token.negated else _contains(token)
        return None  # an operator with no term after it


def matcher(text: str) -> Matcher | None:
    """The query as a test over a job; None when it asks for nothing."""
    return _Parser(_tokens(text)).either()
