"""The technology dictionary raw text about one's work is read with: every technology of the catalog (the
areas' ATS keywords, the synonym groups, the implied skills) with its surface forms, the area it belongs to
and the area's label. A port of web/lib/technologies.ts (buildTechDictionary), built from the same rows as
``Catalog`` and ``Vocabulary``, so the organizer, the site and the matcher name a technology the same way."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from .text import plain

DICTIONARY_TABLES = (
    "catalog_areas",
    "catalog_area_keywords",
    "technology_synonyms",
    "technology_implications",
    "technology_case_sensitive",
)


@dataclass(frozen=True)
class Term:
    """One technology: its display name, its catalog area ("" when none) and every surface form."""

    name: str
    forms: tuple[str, ...]
    area: str = ""


@dataclass(frozen=True)
class TechDictionary:
    terms: tuple[Term, ...]
    area_labels: Mapping[str, str] = field(default_factory=dict)  # area id -> the site's skills group for it
    # lowercase terms that count only as written ("Go", not "go")
    case_sensitive: frozenset[str] = frozenset()

    @classmethod
    def from_rows(cls, tables: Mapping[str, Sequence[Mapping[str, Any]]]) -> TechDictionary:
        """From the rows of DICTIONARY_TABLES ({table: rows}, as PostgREST returns them)."""
        groups: dict[str, list[str]] = {}
        for r in sorted(
            tables["technology_synonyms"], key=lambda r: (str(r["canonical"]), int(r["position"]))
        ):
            groups.setdefault(str(r["canonical"]), []).append(str(r["form"]))
        group_of = {form: g for g in groups.values() for form in g}

        def key(term: str) -> str:
            p = plain(term)
            return group_of[p][0] if p in group_of else p

        names: dict[str, tuple[str, str]] = {}  # key -> (name, area)
        forms: dict[str, list[str]] = {}

        def add(k: str, name: str, area: str, form: str) -> None:
            names.setdefault(k, (name, area))
            known = forms.setdefault(k, [])
            if all(plain(f) != plain(form) for f in known):
                known.append(form)

        areas = sorted(tables["catalog_areas"], key=lambda r: int(r["position"]))
        for area in areas:
            keywords = [r for r in tables["catalog_area_keywords"] if r["area_id"] == area["id"]]
            for r in sorted(keywords, key=lambda r: int(r["position"])):
                add(key(str(r["keyword"])), str(r["keyword"]), str(area["id"]), str(r["keyword"]))
        for g in groups.values():
            for form in g:
                add(g[0], g[0], "", form)
        for r in tables["technology_implications"]:
            skill = str(r["skill"])
            if skill not in names:
                add(skill, skill, "", skill)
        terms = [Term(name, tuple(forms[k]), area) for k, (name, area) in names.items()]
        return cls(
            terms=tuple(sorted(terms, key=lambda t: key(t.name))),
            area_labels={str(a["id"]): str(a["label"]) for a in areas},
            case_sensitive=frozenset(str(r["term"]) for r in tables["technology_case_sensitive"]),
        )
