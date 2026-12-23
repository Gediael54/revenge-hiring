"""The search box in plain words: "vagas remotas de python sem estágio no itaú" asks for python and itaú, in
remote jobs, without internships. No AI: the table ``search_words`` says what a word means (nothing, "not",
"or", or a label such as the work mode "Remoto"), and any other word is searched for as it is.

A text that already uses the search syntax (OR, -word, "phrase", field:value, parentheses) is left alone."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from .filters import FACETS, Job, values
from .listing import plain
from .search import Matcher, matcher

SEARCH_WORDS = "search_words"

_SYNTAX = re.compile(r'\b(?:OR|AND|NOT)\b|(?:^|\s)-\S|["()|&]|[a-zA-ZÀ-ú]+:\S')
_EDGES = re.compile(r"^[\s,;:!?\u2013\u2014-]+|[\s,;:!?.\u2013\u2014-]+$")


@dataclass(frozen=True)
class Word:
    meaning: str
    label: str | None = None


@dataclass
class Sentence:
    """What a text asks: the search query (search.py) and the labels wanted and not wanted, by facet."""

    query: str
    wanted: dict[str, set[str]] = field(default_factory=dict)
    unwanted: dict[str, set[str]] = field(default_factory=dict)

    def matcher(self) -> Matcher | None:
        """The whole sentence as a test over a labeled job; None when it asks for nothing."""
        text = matcher(self.query)
        if not self.wanted and not self.unwanted:
            return text

        def passes(job: Job) -> bool:
            return (
                (text is None or text(job))
                and all(not labels.isdisjoint(values(job, FACETS[f])) for f, labels in self.wanted.items())
                and all(labels.isdisjoint(values(job, FACETS[f])) for f, labels in self.unwanted.items())
            )

        return passes


def search_words(rows: Sequence[Mapping[str, Any]]) -> dict[str, Word]:
    return {r["word"]: Word(r["meaning"], r.get("label")) for r in rows}


def _split(text: str, words: Mapping[str, Word]) -> list[tuple[str, Word | None]]:
    """The text's words with what the table says of each; two words that are one entry come together."""
    raw = [w for w in (_EDGES.sub("", x) for x in text.split()) if w]
    out: list[tuple[str, Word | None]] = []
    i = 0
    while i < len(raw):
        pair = raw[i : i + 2]
        taken = pair if plain(" ".join(pair)) in words else raw[i : i + 1]
        word = " ".join(taken)
        out.append((word, words.get(plain(word))))
        i += len(taken)
    return out


def read_sentence(text: str, words: Mapping[str, Word]) -> Sentence:
    if _SYNTAX.search(text):
        return Sentence(text)
    out = Sentence("")
    groups: list[list[str]] = []  # every group is asked for; the words of one group are alternatives
    without: list[str] = []
    negated = False  # the next thing is to be left out
    either = False  # "ou" came right before
    last = ""  # what the thing before was: "word", "label" or "without"
    for word, known in _split(text, words):
        meaning = known.meaning if known else "word"
        if meaning == "filler":
            continue
        if meaning == "or":
            either = True
            continue
        if meaning == "not":
            negated = True
            continue
        negated = negated or (either and last == "without")  # "sem estágio ou trainee"
        if known and known.label:
            side = out.unwanted if negated else out.wanted
            side.setdefault(meaning, set()).add(known.label)
        elif negated:
            without.append(f"-{word}")
        elif either and last == "word":
            groups[-1].append(word)
        else:
            groups.append([word])
        last = "without" if negated else "label" if known else "word"
        negated = either = False
    asked = [f"({' OR '.join(g)})" if len(g) > 1 else g[0] for g in groups]
    out.query = " ".join([*asked, *without])
    return out
