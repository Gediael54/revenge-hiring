"""The technologies and areas endpoints (BFF), for administrators: the whole catalog, the check of a draft,
and saving it. The database's own policies refuse anyone else, whatever this code does."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.shared.db import UserDatabase

from .catalog import CATALOG_TABLES, Catalog
from .catalog_editing import (
    EDITED_TABLES,
    CatalogChange,
    CatalogDraft,
    catalog_changes,
    catalog_draft,
    catalog_problem,
    catalog_rows,
    cleaned,
)
from .editing import version
from .routes import CHANGES_SHOWN, require_admin
from .tracks import Row

JOBS_COMPARED = 500  # their whole requirements are read
STALE = "O catálogo mudou desde que você abriu a tela. Recarregue a página e refaça a alteração."
SAVED = "Catálogo salvo. Vale na próxima execução do robô, e em até 5 minutos nos filtros da lista de vagas."

router = APIRouter(prefix="/rules/catalog", tags=["rules"], dependencies=[Depends(require_admin)])


def _load(db: UserDatabase) -> dict[str, list[Row]]:
    tables = (*CATALOG_TABLES, "tracks")
    return {t: list(rows) for t, rows in db.select_many({t: {"select": "*"} for t in tables}).items()}


Stored = Annotated[dict[str, list[Row]], Depends(_load)]


def _version(stored: dict[str, list[Row]]) -> str:
    return version({t: stored[t] for t in EDITED_TABLES})


def _checked(draft: CatalogDraft, stored: dict[str, list[Row]]) -> CatalogDraft:
    clean = cleaned(draft)
    wrong = catalog_problem(clean, stored)
    if wrong:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, wrong)
    return clean


class CatalogSet(BaseModel):
    """``groups``: the ones an area can be in."""

    version: str
    draft: CatalogDraft
    groups: list[str]


@router.get("")
def read_catalog(stored: Stored) -> CatalogSet:
    groups = sorted(stored["catalog_track_groups"], key=lambda g: g["position"])
    return CatalogSet(
        version=_version(stored), draft=catalog_draft(stored), groups=[g["name"] for g in groups]
    )


class CatalogCheckRequest(BaseModel):
    draft: CatalogDraft


class CatalogCheck(BaseModel):
    """``changed`` of the ``compared`` jobs would change (the first ones in ``changes``)."""

    compared: int
    changed: int
    changes: list[CatalogChange]


@router.post("/check")
def check_catalog(body: CatalogCheckRequest, stored: Stored, db: UserDatabase) -> CatalogCheck:
    """What the draft would change in the person's newest jobs. Nothing is saved."""
    draft = _checked(body.draft, stored)
    new = Catalog.from_rows({**stored, **catalog_rows(draft)})
    query = {"select": "titulo,empresa,requisitos", "order": "id.desc", "limit": str(JOBS_COMPARED)}
    jobs = db.select("vagas", query)
    found = catalog_changes(jobs, Catalog.from_rows(stored), new)
    return CatalogCheck(compared=len(jobs), changed=len(found), changes=found[:CHANGES_SHOWN])


class CatalogSaveRequest(BaseModel):
    version: str
    draft: CatalogDraft


class CatalogSaved(BaseModel):
    """``draft``: as it was stored (tidy lines, technology names in lowercase)."""

    message: str
    version: str
    draft: CatalogDraft


@router.put("")
def save_catalog(body: CatalogSaveRequest, stored: Stored, db: UserDatabase) -> CatalogSaved:
    """Replaces the whole catalog at once, unless someone changed it since the screen was opened."""
    if body.version != _version(stored):
        raise HTTPException(status.HTTP_409_CONFLICT, STALE)
    db.run("save_catalog", {"draft": catalog_rows(_checked(body.draft, stored))})
    now = _load(db)
    return CatalogSaved(message=SAVED, version=_version(now), draft=catalog_draft(now))
