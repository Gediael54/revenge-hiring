"""Reads and writes of one post, shared by the routes."""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException, status
from pydantic import BaseModel

from app.shared.db import Database


class Done(BaseModel):
    ok: bool = True


def _not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, "Publicação não encontrada.")


def load_post(db: Database, post_id: int) -> dict[str, Any]:
    rows = db.select("posts", {"select": "*", "id": f"eq.{post_id}"})
    if not rows:
        raise _not_found()
    return rows[0]


def save_post(db: Database, post_id: int, values: dict[str, Any]) -> dict[str, Any]:
    """The post as saved."""
    rows = db.update("posts", values, {"id": f"eq.{post_id}"})
    if not rows:
        raise _not_found()
    return rows[0]
