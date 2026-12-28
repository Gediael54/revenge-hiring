"""Editing the track rules: a draft of the whole set, what is wrong with it, and which jobs it would move to
another track. Pure: the endpoints (routes.py) load the rows and save the draft."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterable, Mapping, Sequence
from typing import Any, Literal

from pydantic import BaseModel, Field

from .tracks import Row, TrackRules, title_track

TRACK_TABLES = ("tracks", "track_rules", "track_neighbors", "track_promotions", "track_settings")
IDENTIFIED = ("tracks", "catalog_areas")  # the tables whose id is data; in the others it is only a number
POSITION_STEP = 10
MAX_PATTERN = 4000
BY_THE_TEXT = "pelo texto da vaga"  # no title rule matches: the job's text decides
ID = re.compile(r"[a-z][a-z0-9_]*")


class Track(BaseModel):
    id: str
    label: str = Field(max_length=80)
    is_fallback: bool = False


class TitleRule(BaseModel):
    track_id: str
    kind: Literal["title", "generic"] = "title"
    exclusive: bool = False
    pattern: str = Field(max_length=MAX_PATTERN)


class Neighbor(BaseModel):
    track_id: str
    neighbor_id: str
    closeness: Literal["serves", "related"] = "serves"


class PromotionRule(BaseModel):
    from_track_id: str
    to_track_id: str
    pattern: str = Field(max_length=MAX_PATTERN)


class Draft(BaseModel):
    """The whole set as the screen edits it; the rules in the order they are tried."""

    tracks: list[Track]
    rules: list[TitleRule]
    neighbors: list[Neighbor]
    promotions: list[PromotionRule]
    tech_role_pattern: str = Field(max_length=MAX_PATTERN)
    related_penalty: int = Field(ge=0, le=100)


class Change(BaseModel):
    """A job whose title would go to another track."""

    title: str
    company: str
    before: str
    after: str


def version(tables: Mapping[str, Sequence[Row]]) -> str:
    """The same for the same rows: a draft made over an older set is not saved over a newer one."""
    rows = {
        t: sorted(
            json.dumps({k: v for k, v in r.items() if k != "id" or t in IDENTIFIED}, sort_keys=True)
            for r in rs
        )
        for t, rs in tables.items()
    }
    return hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()[:16]


def draft_of(tables: Mapping[str, Sequence[Row]]) -> Draft:
    """The stored rules as a draft."""
    settings = {s["key"]: s["value"] for s in tables["track_settings"]}
    return Draft(
        tracks=[Track.model_validate(t) for t in sorted(tables["tracks"], key=lambda t: t["label"])],
        rules=[
            TitleRule.model_validate(r) for r in sorted(tables["track_rules"], key=lambda r: r["position"])
        ],
        neighbors=[Neighbor.model_validate(n) for n in tables["track_neighbors"]],
        promotions=[PromotionRule.model_validate(p) for p in tables["track_promotions"]],
        tech_role_pattern=settings.get("tech_role_pattern", ""),
        related_penalty=int(settings.get("related_penalty") or 0),
    )


def rows_of(draft: Draft, stored: Sequence[Row]) -> dict[str, list[dict[str, Any]]]:
    """The draft as rows. What the screen does not edit (catalog area, which track is the fallback) comes from
    the stored tracks."""
    known = {t["id"]: t for t in stored}
    # the generic rules only run after the others: they are numbered last
    ordered = sorted(draft.rules, key=lambda r: r.kind == "generic")
    return {
        "tracks": [
            {
                "id": t.id,
                "label": t.label.strip(),
                "catalog_area": known.get(t.id, {}).get("catalog_area"),
                "is_fallback": bool(known.get(t.id, {}).get("is_fallback")),
            }
            for t in draft.tracks
        ],
        "rules": [{"position": n * POSITION_STEP, **r.model_dump()} for n, r in enumerate(ordered, 1)],
        "neighbors": [n.model_dump() for n in draft.neighbors],
        "promotions": [p.model_dump() for p in draft.promotions],
        "settings": [
            {"key": "tech_role_pattern", "value": draft.tech_role_pattern},
            {"key": "related_penalty", "value": str(draft.related_penalty)},
        ],
    }


def compiled(rows: Mapping[str, Sequence[Row]]) -> TrackRules:
    return TrackRules.from_rows(
        rows["tracks"], rows["rules"], rows["neighbors"], rows["promotions"], rows["settings"]
    )


def _pattern_problem(pattern: str) -> str | None:
    if not pattern.strip():
        return "está vazia"
    letters = re.sub(r"\\.", "", pattern)
    if any(c.isalpha() and (c.isupper() or not c.isascii()) for c in letters):
        return "tem maiúscula ou acento (os títulos são comparados em minúsculas e sem acento)"
    try:
        found = re.compile(pattern)
    except re.error:
        return "não é uma expressão válida"
    return "combina com qualquer título" if found.search("") else None


def _repeated(values: Iterable[object]) -> bool:
    seen = list(values)
    return len(set(seen)) < len(seen)


def problem(draft: Draft, stored: Sequence[Row]) -> str | None:
    """The first thing wrong with the draft, in words for the person; None when it can be saved."""
    labels = {t.id: t.label.strip() for t in draft.tracks}
    fallback = next((t for t in stored if t.get("is_fallback")), None)
    links = [(n.track_id, n.neighbor_id) for n in draft.neighbors]
    moves = [(p.from_track_id, p.to_track_id) for p in draft.promotions]
    used = {r.track_id for r in draft.rules}.union(*links, *moves)
    lost = fallback["label"] if fallback and fallback["id"] not in labels else None
    names = [name.casefold() for name in labels.values()]
    checks = (
        (not all(names), "Toda área precisa de um nome."),
        (_repeated(names) or len(labels) < len(draft.tracks), "Há duas áreas com o mesmo nome."),
        (not all(ID.fullmatch(i) for i in labels), "Há uma área com código inválido."),
        (lost is not None, f'A área "{lost}" recebe as vagas sem regra e não pode ser removida.'),
        (bool(used - labels.keys()), "Há uma regra de uma área que não existe mais."),
        (
            any(a == b for a, b in links + moves) or _repeated(links) or _repeated(moves),
            "Há uma ligação repetida, ou de uma área com ela mesma.",
        ),
    )
    wrong = next((message for failed, message in checks if failed), None)
    if wrong:
        return wrong
    patterns = [
        *((f"A regra de {labels[r.track_id]}", r.pattern) for r in draft.rules),
        *(
            (f"A troca de {labels[p.from_track_id]} para {labels[p.to_track_id]}", p.pattern)
            for p in draft.promotions
        ),
        ("A lista de cargos de tecnologia", draft.tech_role_pattern),
    ]
    return next((f"{name} {why}." for name, p in patterns if (why := _pattern_problem(p))), None)


def changes(jobs: Sequence[Row], before: TrackRules, after: TrackRules) -> list[Change]:
    """The jobs whose title goes to another track."""
    found = []
    for job in jobs:
        title = job.get("titulo") or ""
        old, new = title_track(title, before) or BY_THE_TEXT, title_track(title, after) or BY_THE_TEXT
        if old != new:
            found.append(Change(title=title, company=job.get("empresa") or "", before=old, after=new))
    return found
