"""The post text, written by Claude in the person's voice from the topic and the person's story, and checked against
the post rules. A draft that breaks a rule goes back to Claude with the broken rules named, up to max_attempts."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable

from .. import llm
from .rules import PostRule, RuleResult, check
from .topics import Topic

SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string", "description": "headline written on the image, up to 60 characters"},
        "body": {"type": "string", "description": "the post text, without hashtags"},
        "hashtags": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["title", "body", "hashtags"],
}

SYSTEM = (
    "You write LinkedIn posts for a Brazilian tech professional, in their own voice (first person), in Brazilian "
    "Portuguese. Never invent facts, numbers, companies or results: use only what the profile and the story say. "
    "Answer only in the requested JSON format."
)

TITLE_MAX = 60


@dataclass(frozen=True)
class Draft:
    title: str
    body: str
    results: list[RuleResult]
    attempts: int

    @property
    def passed(self) -> bool:
        return all(r.passed for r in self.results)


def _hashtag(tag: str) -> str:
    return "#" + re.sub(r"[^\w]", "", tag.strip().lstrip("#"))


def assemble(answer: dict) -> tuple[str, str]:
    """(title, full text): the body plus one line of hashtags; the title is cut to fit the image."""
    tags = [t for t in (_hashtag(str(x)) for x in answer.get("hashtags") or []) if len(t) > 1]
    body = str(answer["body"]).strip()
    full = f"{body}\n\n{' '.join(dict.fromkeys(tags))}" if tags else body
    title = re.sub(r"\s+", " ", str(answer["title"])).strip()
    if len(title) > TITLE_MAX:
        title = title[: TITLE_MAX - 1].rstrip() + "…"
    return title, full


def prompt(profile_text: str, topic: Topic, rules: list[PostRule], failed: list[str]) -> str:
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
        "Profile of the person (their voice and facts):",
        profile_text.strip()[:6000],
    ]
    if failed:
        lines += ["", "The previous version broke these rules; fix them: " + "; ".join(failed) + "."]
    return "\n".join(lines)


def write_draft(profile_text: str, topic: Topic, rules: list[PostRule], max_attempts: int,
                call: Callable[..., dict] = llm.claude_json) -> Draft:
    """Raises llm.ErroLLM when Claude fails; returns the last draft even when a rule still fails."""
    failed: list[str] = []
    for attempt in range(1, max_attempts + 1):
        answer = call(prompt(profile_text, topic, rules, failed), SCHEMA, sistema=SYSTEM)
        title, body = assemble(answer)
        draft = Draft(title or topic.label, body, check(body, topic.label, rules), attempt)
        if draft.passed:
            return draft
        failed = [r.label for r in draft.results if not r.passed]
    return draft
