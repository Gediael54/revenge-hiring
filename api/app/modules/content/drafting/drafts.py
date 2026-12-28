"""The post text, written by Claude in the person's voice from the topic and the person's story, and checked
against the post rules. A draft that breaks a rule goes back to Claude with the broken rules named, up to
max_attempts."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from app.modules.content import rules as post_rules
from app.modules.content.rules import PostRule, RuleResult
from app.shared import claude

from . import carousel as car
from .topics import Topic

SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "title": {"type": "string", "description": "headline written on the image, up to 60 characters"},
        "body": {"type": "string", "description": "the post text, without hashtags"},
        "hashtags": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["title", "body", "hashtags"],
}

# a carousel draft: the same text fields plus the script of the slides
CAROUSEL_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {**SCHEMA["properties"], **car.SLIDES_SCHEMA["properties"]},
    "required": SCHEMA["required"] + car.SLIDES_SCHEMA["required"],
}

SYSTEM = (
    "You write LinkedIn posts for a Brazilian tech professional, in their own voice (first person), in Brazilian "  # noqa: E501
    "Portuguese. Never invent facts, numbers, companies or results: use only what the profile and the story say. "  # noqa: E501
    "Answer only in the requested JSON format."
)

TITLE_MAX = 60


@dataclass(frozen=True)
class Draft:
    title: str
    body: str
    results: list[RuleResult]
    attempts: int
    carousel: dict[str, Any] | None = None  # {"metaphor", "slides"} when the draft is a carousel

    @property
    def format(self) -> str:
        return "single" if self.carousel is None else "carousel"

    @property
    def passed(self) -> bool:
        return all(r.passed for r in self.results)


def hashtag(tag: str) -> str:
    return "#" + re.sub(r"[^\w]", "", tag.strip().lstrip("#"))


def assemble(answer: dict[str, Any]) -> tuple[str, str]:
    """(title, full text): the body plus one line of hashtags; the title is cut to fit the image."""
    tags = [t for t in (hashtag(str(x)) for x in answer.get("hashtags") or []) if len(t) > 1]
    body = str(answer["body"]).strip()
    full = f"{body}\n\n{' '.join(dict.fromkeys(tags))}" if tags else body
    title = re.sub(r"\s+", " ", str(answer["title"])).strip()
    if len(title) > TITLE_MAX:
        title = title[: TITLE_MAX - 1].rstrip() + "…"
    return title, full


def prompt(
    profile_text: str,
    topic: Topic,
    rules: list[PostRule],
    failed: list[str],
    carousel_rules: list[car.CarouselRule] | None = None,
) -> str:
    story = topic.story["texto"] if topic.story else "(no specific story: use the profile)"
    lines = [
        f"Topic of the post: {topic.label}.",
        f"Why now: it is asked in {topic.jobs} of the {topic.total} recent job openings for this person "
        f"({topic.percent}%).",
        f"The person's story to tell (the core of the post): {story}",
        "",
        "Rules the post must follow:",
        *[f"- {r.label}" for r in rules],
        "",
        "The title goes on the image: short, no names of people or companies.",
        "",
    ]
    if carousel_rules is not None:
        lines += [
            car.GUIDE.format(topic=topic.label),
            "Rules the carousel must follow:",
            *[f"- {r.label}" for r in carousel_rules],
            "",
        ]
    lines += [
        "Profile of the person (their voice and facts):",
        profile_text.strip()[:6000],
    ]
    if failed:
        lines += ["", "The previous version broke these rules; fix them: " + "; ".join(failed) + "."]
    return "\n".join(lines)


def write_draft(  # noqa: PLR0913, PLR0917
    profile_text: str,
    topic: Topic,
    rules: list[PostRule],
    max_attempts: int,
    call: Callable[..., dict[str, Any]] = claude.claude_json,
    carousel_rules: list[car.CarouselRule] | None = None,
) -> Draft:
    """Raises claude.ClaudeError when Claude fails; returns the last draft even when a rule still fails. With
    carousel_rules (even an empty list) the draft is a carousel: Claude also writes the slides, checked by
    them."""
    failed: list[str] = []
    schema = SCHEMA if carousel_rules is None else CAROUSEL_SCHEMA
    for attempt in range(1, max_attempts + 1):
        answer = call(prompt(profile_text, topic, rules, failed, carousel_rules), schema, system=SYSTEM)
        title, body = assemble(answer)
        results = post_rules.check(body, topic.label, rules)
        script = None
        if carousel_rules is not None:
            script = car.normalize(answer)
            results += car.check(script, carousel_rules)
        draft = Draft(title or topic.label, body, results, attempt, script)
        if draft.passed:
            return draft
        failed = [r.label for r in draft.results if not r.passed]
    return draft
