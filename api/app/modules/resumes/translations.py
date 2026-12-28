"""The profile's lines in the other language, for the person to see and correct (table
``profile_translations``). The robot writes the missing ones; what the person saves here stays."""

from __future__ import annotations

import hashlib
from typing import Any

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from app.modules.profiles import (
    ProfileData,
    faithful,
    load_dictionary,
    load_profile,
    other_language,
    profile_state,
    source_lines,
)
from app.shared.auth import CurrentUser
from app.shared.db import Database, UserDatabase

from .about import base_language

router = APIRouter(prefix="/translations")

MAX_CHARS = 2000


class Line(BaseModel):
    source: str
    field: str
    text: str | None  # None: the robot has not translated it yet
    edited: bool


class Translations(BaseModel):
    language: str
    lines: list[Line]


class Correction(BaseModel):
    source: str
    text: str


class Saved(BaseModel):
    message: str
    warning: bool


def _say(message: str, code: int = status.HTTP_422_UNPROCESSABLE_CONTENT) -> HTTPException:
    return HTTPException(code, message)


def _profile(db: Database, user_id: str) -> tuple[str, ProfileData, str]:
    """The profile's id, its lines, and the language they are translated to."""
    row = load_profile(db, user_id)
    if row is None:
        raise _say("Perfil não encontrado.", status.HTTP_404_NOT_FOUND)
    base = profile_state(row).base
    return row["id"], base, other_language(base_language(base))


@router.get("")
def list_translations(user: CurrentUser, db: UserDatabase) -> Translations:
    """Every line of the profile, in its order, with its translation."""
    profile_id, base, language = _profile(db, user.id)
    rows = db.select(
        "profile_translations",
        {"select": "source,text,edited", "perfil_id": f"eq.{profile_id}", "language": f"eq.{language}"},
    )
    known: dict[str, dict[str, Any]] = {r["source"]: r for r in rows}
    nothing: dict[str, Any] = {"text": None, "edited": False}
    lines = [
        Line(source=s, field=f, text=known.get(s, nothing)["text"], edited=known.get(s, nothing)["edited"])
        for s, f in source_lines(base).items()
    ]
    return Translations(language=language, lines=lines)


@router.put("")
def correct_translation(body: Correction, user: CurrentUser, db: UserDatabase) -> Saved:
    """Saves the person's own translation of a line. Theirs is the last word: one with other numbers or
    technologies is saved too, with a warning."""
    text = body.text.strip()
    if not text:
        raise _say("Escreva a tradução.")
    if len(text) > MAX_CHARS:
        raise _say(f"Texto grande demais: até {MAX_CHARS} caracteres.")
    profile_id, base, language = _profile(db, user.id)
    if body.source not in source_lines(base):
        raise _say("Esta linha mudou no seu perfil: recarregue a página.")
    line = {"perfil_id": f"eq.{profile_id}", "language": f"eq.{language}"}
    digest = hashlib.md5(body.source.encode(), usedforsecurity=False).hexdigest()  # as the table computes it
    values = {"text": text, "edited": True}
    if not db.update("profile_translations", values, {**line, "source_hash": f"eq.{digest}"}):
        db.insert(
            "profile_translations",
            {"perfil_id": profile_id, "language": language, "source": body.source, **values},
        )
    if faithful(body.source, text, load_dictionary(db)):
        return Saved(message="Tradução salva.", warning=False)
    return Saved(
        message="Tradução salva, mas os números ou as tecnologias não batem com a linha original. Confira.",
        warning=True,
    )
