"""What the site needs to draw a post's image, and where it keeps the result. Drawing and uploading the files
stay on the site (docs/posts.md, "Where the image is made, and why the site"); the rows are read and written
here."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel

from app.shared.auth import CurrentUser
from app.shared.db import UserDatabase

from .store import Done, load_post, save_post

router = APIRouter()

ABANDONED_AFTER = timedelta(minutes=2)  # an older claim is of a request that died: it can be taken again


class Drawing(BaseModel):
    post: dict[str, Any]
    settings: dict[str, Any]
    model: dict[str, Any]
    checks: list[dict[str, Any]]


class Claim(BaseModel):
    claimed: bool


class Image(BaseModel):
    """The image made, or only ``image_error`` when it failed. Saving either one frees the claim."""

    image_path: str | None = None
    image_source: str | None = None
    image_model: str = ""
    image_cost_usd: float | None = None
    image_error: str = ""
    image_width: int | None = None
    image_height: int | None = None
    slide_paths: list[str] | None = None
    pdf_path: str | None = None


class ImageSets(BaseModel):
    """The carousel's sets by style, and the style shown."""

    sets: dict[str, dict[str, Any]]
    style: str


def _now() -> datetime:
    return datetime.now(UTC)


@router.get("/{post_id}/drawing")
def get_drawing(post_id: int, user: CurrentUser, db: UserDatabase) -> Drawing:
    """The post, the image settings with their model, and the checks of a carousel's slides, in order."""
    post = load_post(db, post_id)
    found = db.select_many(
        {
            "image_settings": {"select": "*"},
            "image_models": {"select": "*"},
            "image_checks": {"select": "*", "order": "position"},
        }
    )
    settings = found["image_settings"][0]
    model = next(m for m in found["image_models"] if m["id"] == settings["model_id"])
    return Drawing(post=post, settings=settings, model=model, checks=found["image_checks"])


@router.post("/{post_id}/image/claim")
def claim_image(post_id: int, user: CurrentUser, db: UserDatabase) -> Claim:
    """Marks the post as being drawn; not claimed when it has an image or another request is drawing it."""
    now = _now()
    stale = (now - ABANDONED_AFTER).isoformat()
    free = {
        "id": f"eq.{post_id}",
        "image_path": "is.null",
        "or": f'(image_claimed_at.is.null,image_claimed_at.lt."{stale}")',
    }
    return Claim(claimed=bool(db.update("posts", {"image_claimed_at": now.isoformat()}, free)))


@router.put("/{post_id}/image")
def save_image(post_id: int, body: Image, user: CurrentUser, db: UserDatabase) -> Done:
    """Saves only the fields sent."""
    made = {"image_created_at": _now().isoformat()} if body.image_path else {}
    save_post(db, post_id, {**body.model_dump(exclude_unset=True), **made, "image_claimed_at": None})
    return Done()


@router.put("/{post_id}/image-sets")
def save_sets(post_id: int, body: ImageSets, user: CurrentUser, db: UserDatabase) -> Done:
    """Keeps the sets. The cover of the one shown is the post's thumbnail, and its style is the one the next
    carousel of the profile opens on."""
    paths = body.sets.get(body.style, {}).get("slide_paths") or [None]
    values = {"image_sets": body.sets, "image_style": body.style, "image_path": paths[0]}
    post = save_post(db, post_id, values)
    db.update("profiles", {"carousel_style": body.style}, {"id": f"eq.{post['perfil_id']}"})
    return Done()
