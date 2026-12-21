"""Job tracks: which area a job title belongs to, and whether it serves a profile. No LLM.

The rules are data (tables tracks, track_rules, track_neighbors, track_promotions and track_settings, see
supabase/migrations/20261215230000_track_rules.sql). They are loaded once per run with
TrackRules.from_rows and passed to the functions below; nothing here reads files or the database. The site
runs the same algorithm in web/lib/tracks.ts over the same tables.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from .catalog import Catalog
from .text import Doc, find_terms, key, plain

# one row of a rules table, as PostgREST returns it
Row = Mapping[str, Any]

# a vague title takes the catalog area of its stack only when the stack names at least this many of its terms
MIN_STACK_TERMS = 2


@dataclass(frozen=True)
class Rule:
    track: str  # track label
    pattern: re.Pattern[str]
    exclusive: bool = False


@dataclass(frozen=True)
class Promotion:
    from_track: str
    to_track: str
    pattern: re.Pattern[str]


@dataclass(frozen=True)
class TrackRules:
    title_rules: list[Rule]
    generic_rules: list[Rule]
    fallback: str
    tech_role: re.Pattern[str]
    neighbors: dict[str, frozenset[str]] = field(default_factory=dict)  # job track -> wanted tracks it serves
    related: dict[str, frozenset[str]] = field(default_factory=dict)  # job track -> wanted tracks it is near
    related_penalty: int = 0  # points a job only near the wanted tracks loses (setting related_penalty)
    promotions: list[Promotion] = field(default_factory=list)
    area_track: dict[str, str] = field(default_factory=dict)  # catalog area -> track label

    @classmethod
    def from_rows(
        cls,
        tracks: Sequence[Row],
        rules: Sequence[Row],
        neighbors: Sequence[Row],
        promotions: Sequence[Row],
        settings: Sequence[Row],
    ) -> TrackRules:
        """Builds the rules from the rows of the five tables (as PostgREST returns them)."""
        label = {t["id"]: t["label"] for t in tracks}
        ordered = sorted(rules, key=lambda r: r["position"])

        def rule(r: Row) -> Rule:
            return Rule(label[r["track_id"]], re.compile(r["pattern"]), bool(r.get("exclusive")))

        by_closeness: dict[str, dict[str, set[str]]] = {"serves": {}, "related": {}}
        for n in neighbors:
            pairs = by_closeness[n.get("closeness") or "serves"]
            pairs.setdefault(label[n["track_id"]], set()).add(label[n["neighbor_id"]])
        values = {s["key"]: s["value"] for s in settings}
        return cls(
            title_rules=[rule(r) for r in ordered if r.get("kind", "title") == "title"],
            generic_rules=[rule(r) for r in ordered if r.get("kind") == "generic"],
            fallback=next(t["label"] for t in tracks if t.get("is_fallback")),
            tech_role=re.compile(values.get("tech_role_pattern") or r"(?!x)x"),
            neighbors={k: frozenset(v) for k, v in by_closeness["serves"].items()},
            related={k: frozenset(v) for k, v in by_closeness["related"].items()},
            related_penalty=int(values.get("related_penalty") or 0),
            promotions=[
                Promotion(label[p["from_track_id"]], label[p["to_track_id"]], re.compile(p["pattern"]))
                for p in promotions
            ],
            area_track={t["catalog_area"]: t["label"] for t in tracks if t.get("catalog_area")},
        )

    @property
    def exclusive(self) -> frozenset[str]:
        return frozenset(r.track for r in self.title_rules if r.exclusive)


def _normalize(title: str) -> tuple[str, str]:
    """(whole title, title without its notes in parentheses or brackets), lowercase and without accents."""
    t = re.sub(r"\s+", " ", re.sub(r"\((a|o|as|os)\)", "", plain(title or "")))
    return t, re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", t)


def title_track(title: str, rules: TrackRules) -> str | None:
    """Track by the title rules only; None when no rule matches. The title without its notes decides first."""
    whole, core = _normalize(title)
    usable = [r for r in rules.title_rules if not (r.exclusive and rules.tech_role.search(whole))]
    track = next((r.track for r in usable if r.pattern.search(core)), None) or next(
        (r.track for r in usable if r.pattern.search(whole)), None
    )
    for p in rules.promotions:
        if track == p.from_track and p.pattern.search(core):
            track = p.to_track
    return track


def job_track(title: str, text: str, catalog: Catalog, rules: TrackRules) -> str:
    """The job's main track: title rules; for a vague title, the catalog area most of its stack belongs to
    (2 terms or more); then the generic title rules; otherwise the fallback track."""
    track = title_track(title, rules)
    if track:
        return track
    doc = Doc(f"{title}\n{text}")
    votes: dict[str, int] = {}
    for area, track_label in rules.area_track.items():
        words = {key(k): k for k in (catalog.areas[area].keywords if area in catalog.areas else ())}
        count = len(find_terms(doc, words))
        if count:
            votes[track_label] = count
    if votes:
        best, count = max(votes.items(), key=lambda x: x[1])
        if count >= MIN_STACK_TERMS:
            return best
    whole, _ = _normalize(title)
    return next((r.track for r in rules.generic_rules if r.pattern.search(whole)), rules.fallback)


def job_tracks(title: str, text: str, catalog: Catalog, rules: TrackRules) -> set[str]:
    """Every track the title names ("Software Engineer (AI)" is Backend and AI). An exclusive main track
    stands alone, and a promoted track replaces the one it came from."""
    main = title_track(title, rules)
    if main is None:
        return {job_track(title, text, catalog, rules)}
    if main in rules.exclusive:
        return {main}
    whole, _ = _normalize(title)
    found = {r.track for r in rules.title_rules if r.pattern.search(whole) and not r.exclusive}
    found -= {p.from_track for p in rules.promotions if p.to_track == main}
    return found | {main}


def profile_tracks(roles: str, search_terms: list[str] | None, rules: TrackRules) -> set[str]:
    """Tracks of the roles a profile wants: "Analista de Dados, Engenheiro de Dados; AI Engineer" -> 3
    tracks."""
    parts = re.split(r"[,;\n]|\s+e\s+(?=[A-ZÁ-Úa-z])|\s+ou\s+", roles or "") + list(search_terms or [])
    return {t for p in parts if p.strip() and (t := title_track(p, rules))}


def serves(job: set[str], wanted: set[str], rules: TrackRules) -> bool:
    """A job serves a profile when one of its tracks is wanted, or neighbors a wanted one."""
    return any(t in wanted or rules.neighbors.get(t, frozenset()) & wanted for t in job)


def near(job: set[str], wanted: set[str], rules: TrackRules) -> set[str]:
    """The wanted tracks the job is only near ("função próxima": an AI job for a data engineering profile).
    Empty when the job serves the profile or is not near it."""
    if serves(job, wanted, rules):
        return set()
    return {w for t in job for w in rules.related.get(t, frozenset()) & wanted}


def track_options(tracks: Sequence[Row], rules: Sequence[Row]) -> list[str]:
    """The track filter's options: tracks in rule order, then the tracks no rule names, the fallback last."""
    label = {t["id"]: t["label"] for t in tracks}
    fallback = next((t["label"] for t in tracks if t.get("is_fallback")), None)
    ordered = [label[r["track_id"]] for r in sorted(rules, key=lambda r: r["position"])]
    named = [x for x in dict.fromkeys([*ordered, *(t["label"] for t in tracks)]) if x != fallback]
    return named + ([fallback] if fallback else [])
