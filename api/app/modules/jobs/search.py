"""The jobs search box, for the database's full-text search (Postgres websearch syntax: "phrase", OR, -word),
without accents. Field filters ("empresa:itaú") are left to the list on the page."""

from __future__ import annotations

import re
import unicodedata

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
