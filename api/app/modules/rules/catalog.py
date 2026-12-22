"""What the engines know about job families: the catalog areas (titles, ATS keywords, search terms), the track
groups they sort into and the technology vocabulary, all data (tables catalog_* and technology_*, see
supabase/migrations/20261218100000_catalog_tables.sql). Built once per process with Catalog.from_rows and
installed with ``install``; nothing here reads files or the database.

- keywords: every ATS keyword of every area ({key: display}). - title_area: which area a job title belongs
to (longest catalog title contained in it). - track_scores / track_of: the track group, the "frente"
(Backend / Engenharia de Dados / Agentes de IA / Misto)."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from functools import cached_property
from typing import Any

from .dictionary import TechDictionary
from .text import Doc, Vocabulary, VocabularyNotInstalledError, find_terms, install_vocabulary, plain

# the tables a catalog is built from, in the order Catalog.from_rows reads them
CATALOG_TABLES = (
    "catalog_track_groups",
    "catalog_areas",
    "catalog_area_titles",
    "catalog_area_keywords",
    "catalog_area_search_terms",
    "technology_synonyms",
    "technology_implications",
    "technology_case_sensitive",
)

TITLE_BONUS = 5  # a title match weighs as much as five track-specific keywords
# "Misto" when the second track has at least this many keywords and this share of the first one
MIXED_MIN_KEYWORDS = 3
MIXED_RATIO = 0.6


@dataclass(frozen=True)
class TrackGroup:
    """One value of vagas.frente; the fallback one ("Misto") is the job of no single group."""

    name: str
    resume_label: tuple[str, str]  # (pt, en)
    is_fallback: bool = False


@dataclass(frozen=True)
class Area:
    id: str
    label: str  # the site's skills group for the area
    track_group: str
    resume_label: tuple[str, str]  # (pt, en), gender-free
    titles: tuple[str, ...] = ()
    keywords: tuple[str, ...] = ()
    search_terms: tuple[str, ...] = ()


def normalize_title(title: str) -> str:
    """'Engenheiro(a) de Dados [Sr]' -> 'engenheiro de dados'."""
    t = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", title or "")
    t = re.sub(r"/[ao]\b", " ", t)
    return re.sub(r"[^a-z0-9+#. ]+", " ", plain(t)).strip()


def _ordered(rows: Sequence[Mapping[str, Any]], column: str) -> dict[str, tuple[str, ...]]:
    """{area_id: values of column in position order}."""
    out: dict[str, list[str]] = {}
    for r in sorted(rows, key=lambda r: (str(r["area_id"]), int(r["position"]))):
        out.setdefault(str(r["area_id"]), []).append(str(r[column]))
    return {k: tuple(v) for k, v in out.items()}


@dataclass
class Catalog:
    areas: dict[str, Area]
    groups: dict[str, TrackGroup]
    vocabulary: Vocabulary
    keywords: dict[str, str] = field(default_factory=dict)  # key -> display
    titles: list[tuple[str, str]] = field(default_factory=list)  # (normalized title, area), longest first
    track_keywords: dict[str, dict[str, str]] = field(default_factory=dict)  # track group -> {key: display}

    @classmethod
    def build(cls, areas: Sequence[Area], groups: Sequence[TrackGroup], vocabulary: Vocabulary) -> Catalog:
        if sum(g.is_fallback for g in groups) != 1:
            raise ValueError("the catalog needs exactly one fallback track group")
        c = cls({a.id: a for a in areas}, {g.name: g for g in groups}, vocabulary)
        groups_of_key: dict[str, set[str]] = {}
        for area in areas:
            for kw in area.keywords:
                k = c.vocabulary.key(kw)
                c.keywords.setdefault(k, kw)
                groups_of_key.setdefault(k, set()).add(area.track_group)
            for t in area.titles:
                n = normalize_title(t)
                if n:
                    c.titles.append((n, area.id))
        c.titles.sort(key=lambda x: -len(x[0]))
        # only keywords that belong to a single group help tell the groups apart (Python, SQL, Docker do not)
        for k, found in groups_of_key.items():
            if len(found) == 1:
                c.track_keywords.setdefault(next(iter(found)), {})[k] = c.keywords[k]
        return c

    @classmethod
    def from_rows(cls, tables: Mapping[str, Sequence[Mapping[str, Any]]]) -> Catalog:
        """From the rows of CATALOG_TABLES ({table: rows}, as PostgREST returns them)."""
        titles = _ordered(tables["catalog_area_titles"], "title")
        keywords = _ordered(tables["catalog_area_keywords"], "keyword")
        terms = _ordered(tables["catalog_area_search_terms"], "term")
        areas = [
            Area(
                id=str(r["id"]),
                label=str(r["label"]),
                track_group=str(r["track_group"]),
                resume_label=(str(r["resume_label_pt"]), str(r["resume_label_en"])),
                titles=titles.get(str(r["id"]), ()),
                keywords=keywords.get(str(r["id"]), ()),
                search_terms=terms.get(str(r["id"]), ()),
            )
            for r in sorted(tables["catalog_areas"], key=lambda r: int(r["position"]))
        ]
        groups = [
            TrackGroup(
                str(r["name"]), (str(r["resume_label_pt"]), str(r["resume_label_en"])), bool(r["is_fallback"])
            )
            for r in sorted(tables["catalog_track_groups"], key=lambda r: int(r["position"]))
        ]
        vocabulary = Vocabulary.from_rows(
            tables["technology_synonyms"],
            tables["technology_implications"],
            tables["technology_case_sensitive"],
        )
        return cls.build(areas, groups, vocabulary)

    @cached_property
    def dictionary(self) -> TechDictionary:
        """The technology dictionary of the same tables (TechDictionary.from_rows), for a caller that has only
        the catalog; built once."""
        v = self.vocabulary
        areas = list(self.areas.values())
        return TechDictionary.from_rows(
            {
                "catalog_areas": [{"id": a.id, "label": a.label, "position": i} for i, a in enumerate(areas)],
                "catalog_area_keywords": [
                    {"area_id": a.id, "position": i, "keyword": k}
                    for a in areas
                    for i, k in enumerate(a.keywords)
                ],
                "technology_synonyms": [
                    {"canonical": g[0], "position": i, "form": f} for g in v.synonyms for i, f in enumerate(g)
                ],
                "technology_implications": [
                    {"skill": s, "implied": x} for s, implied in v.implies.items() for x in implied
                ],
                "technology_case_sensitive": [{"term": t} for t in v.case_sensitive],
            }
        )

    @property
    def fallback_group(self) -> str:
        """The group of a job no single group claims ("Misto")."""
        return next(g.name for g in self.groups.values() if g.is_fallback)  # build checked there is one

    def group_of(self, area: str) -> str:
        """The track group of an area; the fallback group for an area not in the catalog."""
        return self.areas[area].track_group if area in self.areas else self.fallback_group

    def group_label(self, group: str, language: str) -> str:
        """How the resume names a track group; the fallback group's label for an unknown group."""
        pt, en = (self.groups.get(group) or self.groups[self.fallback_group]).resume_label
        return en if language == "en" else pt

    def search_terms(self, areas: Sequence[str]) -> list[str]:
        """The search terms of the given areas, in order, without repeats (case ignored); unknown areas
        skipped."""
        seen: dict[str, str] = {}
        for area in areas:
            for term in self.areas[area].search_terms if area in self.areas else ():
                seen.setdefault(term.casefold(), term)
        return list(seen.values())

    def title_areas(self, text: str) -> list[str]:
        """Areas whose catalog titles appear in the text, the longest match first, without repeats."""
        n = f" {normalize_title(text)} "
        out: list[str] = []
        for t, area in self.titles:
            if f" {t} " in n and area not in out:
                out.append(area)
        return out

    def title_area(self, title: str) -> str | None:
        areas = self.title_areas(title)
        return areas[0] if areas else None

    def track_scores(self, title: str, text: str) -> Counter[str]:
        doc = Doc(f"{title}\n{text}")
        scores: Counter[str] = Counter(
            {t: len(find_terms(doc, kws)) for t, kws in self.track_keywords.items()}
        )
        area = self.title_area(title)
        if area:
            scores[self.group_of(area)] += TITLE_BONUS
        return scores

    def track_of(self, title: str, text: str) -> str:
        """Top track group; the fallback ('Misto') when nothing matches or when a second group is nearly as
        strong."""
        mixed = self.fallback_group
        ranked = [(n, t) for t, n in self.track_scores(title, text).most_common() if t != mixed]
        if not ranked or ranked[0][0] == 0:
            return mixed
        runner_up = ranked[1][0] if len(ranked) > 1 else 0
        if runner_up >= MIXED_MIN_KEYWORDS and runner_up >= MIXED_RATIO * ranked[0][0]:
            return mixed
        return ranked[0][1]

    def label(self, title: str, track: str, language: str) -> str:
        """The resume subtitle: the title's area label, else the track group's."""
        area = self.title_area(title)
        if area is None:
            return self.group_label(track, language)
        pt, en = self.areas[area].resume_label
        return en if language == "en" else pt


_installed: list[Catalog] = []  # at most one


def install(catalog: Catalog) -> None:
    """Make the catalog (and its vocabulary) the one the engines use in this process."""
    _installed[:] = [catalog]
    install_vocabulary(catalog.vocabulary)


def active_catalog() -> Catalog:
    if not _installed:
        raise VocabularyNotInstalledError("load the catalog (Catalog.from_rows) and install it first")
    return _installed[0]
