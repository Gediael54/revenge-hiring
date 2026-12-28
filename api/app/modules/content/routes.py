"""The "Publicações do LinkedIn" screens: the list, one post, and what the person changes on it. Row Level
Security limits every call to the posts of the person's own profile."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel

from app.shared.auth import CurrentUser
from app.shared.db import Database, UserDatabase

from . import review, rules

router = APIRouter(prefix="/posts", tags=["posts"])

PAGE = 6
MOST_SHOWN = 600
LISTED = "id,created_on,title,body,topic_label,image_path,format,status,published_on,carousel"
NUMBERS = "post_id,measured_on,likes,comments,views"


class Summary(BaseModel):
    """A post in the list; ``slides`` is 0 unless it is a carousel."""

    id: int
    created_on: str
    title: str
    body: str
    topic_label: str
    image_path: str | None
    status: str
    published_on: str | None
    slides: int
    latest: dict[str, Any] | None  # the last numbers typed in


class Posts(BaseModel):
    posts: list[Summary]
    total: int
    rejected: int  # by the robot: failed the rules
    discarded: int  # by the person


class PostPage(BaseModel):
    post: dict[str, Any]
    image_size: dict[str, int] | None
    moves: list[dict[str, Any]]
    metrics: list[dict[str, Any]]
    today: str
    limits: dict[str, int]
    carousel_style: str | None


class Body(BaseModel):
    body: str


class Results(BaseModel):
    results: list[dict[str, Any]]


class TextInput(BaseModel):
    title: str
    subtitle: str
    body: str


class SavedText(BaseModel):
    text: TextInput
    results: list[dict[str, Any]]
    image_reset: bool


class Move(BaseModel):
    to: str
    published_on: str = ""


class Numbers(BaseModel):
    measured_on: str
    likes: str
    comments: str
    views: str


class Title(BaseModel):
    title: str


class Done(BaseModel):
    ok: bool = True


def _refused(error: review.RefusedError) -> HTTPException:
    return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error))


def _not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, "Publicação não encontrada.")


def _post(db: Database, post_id: int) -> dict[str, Any]:
    rows = db.select("posts", {"select": "*", "id": f"eq.{post_id}"})
    if not rows:
        raise _not_found()
    return rows[0]


def _save(db: Database, post_id: int, values: dict[str, Any]) -> None:
    if not db.update("posts", values, {"id": f"eq.{post_id}"}):
        raise _not_found()


def _slides(post: dict[str, Any]) -> int:
    script = post["carousel"] if post["format"] == "carousel" else None
    return len((script or {}).get("slides") or [])


@router.get("")
def list_posts(
    user: CurrentUser, db: UserDatabase, limit: Annotated[int, Query(ge=1, le=MOST_SHOWN)] = PAGE
) -> Posts:
    """The newest posts, without the rejected ones, which are only counted: by the robot or by the person."""
    found = db.select_many(
        {
            "posts": {
                "select": LISTED,
                "status": "neq.rejected",
                "order": "created_on.desc,id.desc",
                "limit": str(limit),
            },
            "posts#all": {"select": "status,status_changed_at"},
        }
    )
    published = [str(p["id"]) for p in found["posts"] if p["status"] == "published"]
    numbers = (
        db.select(
            "post_metrics",
            {"select": NUMBERS, "post_id": f"in.({','.join(published)})", "order": "measured_on"},
        )
        if published
        else []
    )
    latest = {n["post_id"]: n for n in numbers}  # the last one of each post wins
    rejected = [p for p in found["posts#all"] if p["status"] == "rejected"]
    discarded = sum(1 for p in rejected if p["status_changed_at"])
    return Posts(
        posts=[Summary(**p, slides=_slides(p), latest=latest.get(p["id"])) for p in found["posts"]],
        total=len(found["posts#all"]) - len(rejected),
        rejected=len(rejected) - discarded,
        discarded=discarded,
    )


@router.get("/{post_id}")
def get_post(post_id: int, user: CurrentUser, db: UserDatabase) -> PostPage:
    """Everything the post's screen shows."""
    post = _post(db, post_id)
    found = db.select_many(
        {
            "image_settings": {"select": "width,height"},
            "post_transitions": {"select": "from_status,to_status,position,label"},
            "post_metrics": {"select": "*", "post_id": f"eq.{post_id}", "order": "measured_on.desc"},
            "perfis": {"select": "carousel_style", "id": f"eq.{post['perfil_id']}"},
        }
    )
    return PostPage(
        post=post,
        image_size=next(iter(found["image_settings"]), None),
        moves=review.moves_from(post["status"], found["post_transitions"]),
        metrics=found["post_metrics"],
        today=review.today(),
        limits=review.LIMITS,
        carousel_style=next((p["carousel_style"] for p in found["perfis"]), None),
    )


def _rule_rows(db: Database) -> list[dict[str, Any]]:
    return db.select("post_rules", {"select": "id,position,kind,params,label,active,applies_to"})


@router.post("/{post_id}/check")
def check_text(post_id: int, body: Body, user: CurrentUser, db: UserDatabase) -> Results:
    """The rules on a text being typed; nothing is saved."""
    return Results(results=rules.recheck(_post(db, post_id), body.body, _rule_rows(db)))


@router.put("/{post_id}/text")
def save_text(post_id: int, body: TextInput, user: CurrentUser, db: UserDatabase) -> SavedText:
    """The draft's new text, checked again. A single post with a new title gets a new
    image when next opened."""
    post = _post(db, post_id)
    try:
        if post["status"] != "draft":
            raise review.RefusedError(
                "Só um rascunho pode ser editado. Volte a publicação para rascunho antes."
            )
        text = review.clean_text(body.title, body.subtitle, body.body)
    except review.RefusedError as e:
        raise _refused(e) from e
    results = rules.recheck(post, text.body, _rule_rows(db))
    reset = review.redraws_image(post, text)
    saved = {"title": text.title, "subtitle": text.subtitle, "body": text.body}
    image = {"image_path": None, "image_claimed_at": None} if reset else {}
    _save(db, post_id, {**saved, "rule_results": results, **image})
    return SavedText(text=TextInput(**saved), results=results, image_reset=reset)


@router.patch("/{post_id}/status")
def change_status(post_id: int, body: Move, user: CurrentUser, db: UserDatabase) -> Done:
    """Approves, discards, marks as published or goes back to draft, as ``post_transitions`` allows."""
    post = _post(db, post_id)
    transitions = db.select("post_transitions", {"select": "from_status,to_status,position,label"})
    try:
        values = review.status_change(post, body.to, body.published_on, transitions, review.today())
    except review.RefusedError as e:
        raise _refused(e) from e
    _save(db, post_id, values)
    return Done()


@router.put("/{post_id}/title")
def save_publication_title(post_id: int, body: Title, user: CurrentUser, db: UserDatabase) -> Title:
    """The title LinkedIn asks for a document: the PDF's title and file name."""
    title = " ".join(body.title.split())
    if not 1 <= len(title) <= review.LIMITS["title"]:
        raise _refused(
            review.RefusedError(f"O título precisa ter de 1 a {review.LIMITS['title']} caracteres.")
        )
    _save(db, post_id, {"publication_title": title})
    return Title(title=title)


@router.put("/{post_id}/metrics")
def save_numbers(post_id: int, body: Numbers, user: CurrentUser, db: UserDatabase) -> Done:
    """The numbers of a day: the same day is corrected, another day is added."""
    typed = {"likes": body.likes, "comments": body.comments, "views": body.views}
    try:
        day, values = review.clean_numbers(body.measured_on, typed, _post(db, post_id), review.today())
    except review.RefusedError as e:
        raise _refused(e) from e
    if not db.update("post_metrics", values, {"post_id": f"eq.{post_id}", "measured_on": f"eq.{day}"}):
        db.insert("post_metrics", {"post_id": post_id, "measured_on": day, **values})
    return Done()


@router.delete("/{post_id}/metrics/{metric_id}")
def delete_numbers(post_id: int, metric_id: int, user: CurrentUser, db: UserDatabase) -> Done:
    if not db.delete("post_metrics", {"post_id": f"eq.{post_id}", "id": f"eq.{metric_id}"}):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Medição não encontrada.")
    return Done()
