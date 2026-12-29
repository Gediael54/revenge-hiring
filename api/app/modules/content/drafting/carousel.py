"""Carousel posts: the topic's technology told as a short story through a metaphor, in 6 to 8 slides. Claude
writes the script (metaphor + per slide: kind, caption, scene); the checks below decide if it is usable. The
rules are rows of the table carousel_rules (kind + params + label), so limits change without a deploy; each
kind is one check. The slides themselves are drawn by the site (web/lib/posts/carousel.ts)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import Any

from app.modules.content.rules import RuleResult
from app.modules.rules import plain

# the story's beats, in the order a script tells them; the site draws one scene per kind
KINDS = ("cover", "problem", "turn", "how", "lesson", "question")

SLIDES_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "metaphor": {
            "type": "string",
            "description": "one sentence, e.g. 'O Airflow é o maestro da orquestra de dados'",
        },
        "slides": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "kind": {"type": "string", "enum": list(KINDS)},
                    "caption": {
                        "type": "string",
                        "description": "Brazilian Portuguese, written on the slide",
                    },
                    "scene": {
                        "type": "string",
                        "description": "English: what the illustration shows, no text",
                    },
                },
                "required": ["kind", "caption", "scene"],
            },
        },
    },
    "required": ["metaphor", "slides"],
}

GUIDE = (
    "This post is a carousel (a LinkedIn document post): tell what {topic} is as a short story built on one "
    "metaphor (example: 'O Airflow é o maestro da orquestra de dados'). Slides in this order: cover (the metaphor "  # noqa: E501
    "as a title), problem (life before it), turn (the moment it arrives), how (2 or 3 slides: how it works, inside "  # noqa: E501
    "the metaphor), lesson, question (closes with a question to the reader). Each caption is Brazilian Portuguese "  # noqa: E501
    "and goes on the slide. Each scene is English and says what the cartoon illustration shows: the same recurring "  # noqa: E501
    "character (a young data engineer), objects, boxes, arrows, places. Scenes never contain written words, "
    "screens with writing, brand marks or real people, and use only the topic and the metaphor: never a name of a "  # noqa: E501
    "person or company, nor anything else from the profile."
)


@dataclass(frozen=True)
class CarouselRule:
    id: str
    kind: str
    params: dict[str, Any]
    label: str


def load(rows: list[dict[str, Any]]) -> list[CarouselRule]:
    """Active rules in their order, from the table's rows."""
    ordered = sorted((r for r in rows if r.get("active", True)), key=lambda r: r["position"])
    return [CarouselRule(r["id"], r["kind"], dict(r.get("params") or {}), r["label"]) for r in ordered]


def is_carousel_day(settings: dict[str, Any], day: date) -> bool:
    """post_settings.carousel_weekdays holds ISO weekdays (1 = Monday); empty or missing means never."""
    return day.isoweekday() in {int(d) for d in settings.get("carousel_weekdays") or []}


def normalize(answer: dict[str, Any]) -> dict[str, Any]:
    """The script as stored in posts.carousel: trimmed strings, single spaces in captions."""
    slides = [
        {
            "kind": str(s.get("kind", "")).strip(),
            "caption": re.sub(r"\s+", " ", str(s.get("caption", ""))).strip(),
            "scene": re.sub(r"\s+", " ", str(s.get("scene", ""))).strip(),
        }
        for s in answer.get("slides") or []
    ]
    return {"metaphor": re.sub(r"\s+", " ", str(answer.get("metaphor", ""))).strip(), "slides": slides}


def _words(text: str) -> int:
    return len(text.split())


def _passes(rule: CarouselRule, script: dict[str, Any]) -> bool:  # noqa: PLR0911
    p, slides = rule.params, script["slides"]
    if rule.kind == "slide_count":
        return int(p["min"]) <= len(slides) <= int(p["max"])
    if rule.kind == "first_kind":
        return bool(slides) and slides[0]["kind"] == p["kind"]
    if rule.kind == "last_asks_question":
        return bool(slides) and slides[-1]["kind"] == p["kind"] and slides[-1]["caption"].endswith("?")
    if rule.kind == "has_kinds":
        return set(p["kinds"]) <= {s["kind"] for s in slides}
    if rule.kind == "kind_count":
        return int(p["min"]) <= sum(s["kind"] == p["kind"] for s in slides) <= int(p["max"])
    if rule.kind == "caption_max_words":
        return all(0 < _words(s["caption"]) <= int(p["max"]) for s in slides)
    if rule.kind == "caption_max_chars":
        return all(len(s["caption"]) <= int(p["max"]) for s in slides)
    if rule.kind == "metaphor_max_chars":
        return 0 < len(script["metaphor"]) <= int(p["max"])
    if rule.kind == "scene_forbidden_words":
        words = [plain(w) for w in p["words"]]
        return all(
            s["scene"] and not any(re.search(rf"\b{re.escape(w)}\b", plain(s["scene"])) for w in words)
            for s in slides
        )
    raise ValueError(f"unknown carousel rule kind: {rule.kind}")


def check(script: dict[str, Any], rules: list[CarouselRule]) -> list[RuleResult]:
    return [RuleResult(r.id, r.label, _passes(r, script)) for r in rules]
