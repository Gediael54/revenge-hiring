"""The track rules endpoints (BFF), for administrators: the whole set, the check of a draft, and saving it.
The database's own policies refuse anyone else, whatever this code does."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.shared.auth import CurrentUser
from app.shared.db import UserDatabase

from .editing import (
    BY_THE_TEXT,
    TRACK_TABLES,
    Change,
    Draft,
    changes,
    compiled,
    draft_of,
    problem,
    rows_of,
    version,
)
from .tracks import Row, title_track

JOBS_COMPARED = 1000
CHANGES_SHOWN = 50
ONLY_ADMINS = "Só quem administra o site edita as regras."
STALE = "As regras mudaram desde que você abriu a tela. Recarregue a página e refaça a alteração."
SAVED = "Regras salvas. Valem na próxima execução do robô, e em até 5 minutos nos filtros da lista de vagas."


def require_admin(user: CurrentUser) -> None:
    if not user.is_admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, ONLY_ADMINS)


router = APIRouter(prefix="/rules/tracks", tags=["rules"], dependencies=[Depends(require_admin)])


def _load(db: UserDatabase) -> dict[str, list[Row]]:
    return {t: list(rows) for t, rows in db.select_many({t: {"select": "*"} for t in TRACK_TABLES}).items()}


Stored = Annotated[dict[str, list[Row]], Depends(_load)]


def _checked(draft: Draft, stored: dict[str, list[Row]]) -> None:
    wrong = problem(draft, stored["tracks"])
    if wrong:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, wrong)


class TrackRuleSet(BaseModel):
    version: str
    draft: Draft


@router.get("")
def read_rules(stored: Stored) -> TrackRuleSet:
    return TrackRuleSet(version=version(stored), draft=draft_of(stored))


class CheckRequest(BaseModel):
    draft: Draft
    title: str = ""


class CheckResult(BaseModel):
    """``changed`` of the ``compared`` jobs would go to another track (the first ones in ``changes``);
    ``title_track``: where the typed title goes."""

    compared: int
    changed: int
    changes: list[Change]
    title_track: str | None


@router.post("/check")
def check_draft(body: CheckRequest, stored: Stored, db: UserDatabase) -> CheckResult:
    """What the draft would change in the person's newest jobs. Nothing is saved."""
    _checked(body.draft, stored)
    current = compiled(rows_of(draft_of(stored), stored["tracks"]))
    new = compiled(rows_of(body.draft, stored["tracks"]))
    jobs = db.select("vagas", {"select": "titulo,empresa", "order": "id.desc", "limit": str(JOBS_COMPARED)})
    found = changes(jobs, current, new)
    title = body.title.strip()
    return CheckResult(
        compared=len(jobs),
        changed=len(found),
        changes=found[:CHANGES_SHOWN],
        title_track=(title_track(title, new) or BY_THE_TEXT) if title else None,
    )


class SaveRequest(BaseModel):
    version: str
    draft: Draft


class Saved(BaseModel):
    message: str
    version: str


@router.put("")
def save_rules(body: SaveRequest, stored: Stored, db: UserDatabase) -> Saved:
    """Replaces the whole set at once, unless someone changed it since the screen was opened."""
    if body.version != version(stored):
        raise HTTPException(status.HTTP_409_CONFLICT, STALE)
    _checked(body.draft, stored)
    db.run("save_track_rules", {"draft": rows_of(body.draft, stored["tracks"])})
    return Saved(message=SAVED, version=version(_load(db)))
