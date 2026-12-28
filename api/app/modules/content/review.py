"""What the person may do with a post: edit a draft's text, move it along ``post_transitions`` and type in the
numbers LinkedIn shows. Pure checks that raise ``RefusedError`` with the message for the
screen; the database has the last word (migration 20261217130000_posts_edit_approve.sql)."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta, timezone
from typing import Any

LIMITS = {"title": 120, "subtitle": 120, "body": 3000}  # characters; the body's is LinkedIn's
MAX_COUNT = 10_000_000
MAX_VIEWS = 1_000_000_000

STATUS_LABELS = {
    "draft": "Rascunho",
    "approved": "Aprovada",
    "published": "Publicada",
    "rejected": "Descartada",
}

BRAZIL = timezone(timedelta(hours=-3))  # no daylight saving time since 2019


class RefusedError(ValueError):
    """The change is not allowed; the message is for the person."""


@dataclass(frozen=True)
class Text:
    title: str
    subtitle: str
    body: str


def today(now: datetime | None = None) -> str:
    """Brazil's day: never after the database's UTC day, so a day accepted here is accepted there."""
    return (now or datetime.now(UTC)).astimezone(BRAZIL).date().isoformat()


def _is_day(day: str) -> bool:
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", day):
        return False
    try:
        date.fromisoformat(day)
    except ValueError:
        return False
    return True


def _thousands(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def clean_text(title: str, subtitle: str, body: str) -> Text:
    """Trimmed, within the limits of the table."""
    text = Text(" ".join(title.split()), " ".join(subtitle.split()), re.sub(r"\r\n?", "\n", body).strip())
    if not 1 <= len(text.title) <= LIMITS["title"]:
        raise RefusedError(f"O título precisa ter de 1 a {LIMITS['title']} caracteres.")
    if len(text.subtitle) > LIMITS["subtitle"]:
        raise RefusedError(f"O subtítulo pode ter até {LIMITS['subtitle']} caracteres.")
    if not 1 <= len(text.body) <= LIMITS["body"]:
        raise RefusedError(f"O texto precisa ter de 1 a {LIMITS['body']} caracteres (limite do LinkedIn).")
    return text


def redraws_image(post: Mapping[str, Any], text: Text) -> bool:
    """The title and the subtitle are drawn on a single post's image: new ones need a new image."""
    changed = (text.title, text.subtitle) != (post["title"], post["subtitle"])
    return post["format"] == "single" and bool(post["image_path"]) and changed


def moves_from(status: str, transitions: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The status changes offered from ``status``, in their order."""
    found = [dict(t) for t in transitions if t["from_status"] == status]
    return sorted(found, key=lambda t: t["position"])


def status_change(
    post: Mapping[str, Any],
    to: str,
    published_on: str,
    transitions: Iterable[Mapping[str, Any]],
    now: str,
) -> dict[str, Any]:
    """The columns that move the post to ``to``; "published" needs the day it went out."""
    if to not in {t["to_status"] for t in moves_from(post["status"], transitions)}:
        wanted = STATUS_LABELS.get(to, to)
        raise RefusedError(f"Não dá para passar de “{STATUS_LABELS[post['status']]}” para “{wanted}”.")
    if to != "published":
        return {"status": to}
    day, first = published_on.strip(), post["created_on"][:10]
    if not _is_day(day) or not first <= day <= now:
        raise RefusedError(f"Informe o dia em que publicou, entre {first} e {now}.")
    return {"status": to, "published_on": day}


def clean_numbers(
    measured_on: str, numbers: Mapping[str, str], post: Mapping[str, Any], now: str
) -> tuple[str, dict[str, int]]:
    """The day (between the publication and today) and the whole numbers, typed with or without dots."""
    first = post.get("published_on")
    if post["status"] != "published" or not first:
        raise RefusedError("Marque a publicação como publicada antes de informar os números.")
    day = measured_on.strip()
    if not _is_day(day) or not first <= day <= now:
        raise RefusedError(f"O dia da medição precisa estar entre {first} e {now}.")
    values = {}
    for key, name, most in (
        ("likes", "curtidas", MAX_COUNT),
        ("comments", "comentários", MAX_COUNT),
        ("views", "visualizações", MAX_VIEWS),
    ):
        raw = numbers[key].strip().replace(".", "")
        if not re.fullmatch(r"[0-9]{1,12}", raw) or int(raw) > most:
            raise RefusedError(f"Informe {name} como um número inteiro de 0 a {_thousands(most)}.")
        values[key] = int(raw)
    return day, values
