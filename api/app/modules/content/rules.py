"""LinkedIn best practices checked on a post's text: by the robot on each draft, by the API while the person
edits one. The rules are rows of the table ``post_rules`` (kind + params + label), so they are tuned without a
deploy; each kind is one check below."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from app.modules.rules import plain

HASHTAG = re.compile(r"(?<![\w#])#[^\s#]+")
# a URL or a bare domain; ".net" and ".js" are left out on purpose ("ASP.NET", "Node.js" are not links)
LINK = re.compile(r"https?://|www\.|\b[\w-]+\.(?:com|io|dev|org|ly|me)(?:\.br)?(?:/|\b)", re.I)


@dataclass(frozen=True)
class PostRule:
    id: str
    kind: str
    params: Mapping[str, Any]
    label: str


@dataclass(frozen=True)
class RuleResult:
    id: str
    label: str
    passed: bool

    def as_row(self) -> dict[str, Any]:
        return {"id": self.id, "label": self.label, "passed": self.passed}


def load(rows: Iterable[Mapping[str, Any]], draft: str | None = None) -> list[PostRule]:
    """Active rules in their order, from the table's rows. With ``draft`` ("single", "story" or "tip"), only
    the rules whose applies_to lists it (a row without applies_to applies to every draft)."""
    chosen = [
        r for r in rows if r.get("active", True) and (draft is None or draft in r.get("applies_to", [draft]))
    ]
    chosen.sort(key=lambda r: r["position"])
    return [PostRule(r["id"], r["kind"], dict(r.get("params") or {}), r["label"]) for r in chosen]


def _paragraphs(text: str) -> list[str]:
    return [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]


def _prose(text: str) -> list[str]:
    """Paragraphs without the hashtag block."""
    return [p for p in _paragraphs(text) if HASHTAG.sub("", p).strip()]


def _short_hook(p: Mapping[str, Any], text: str, _topic: str) -> bool:
    lines = [line.strip() for line in text.strip().splitlines() if line.strip()][: int(p.get("lines", 2))]
    return bool(lines) and len("\n".join(lines)) <= int(p["max"])


def _mentions_topic(_p: Mapping[str, Any], text: str, topic: str) -> bool:
    # in the prose: a hashtag alone does not make the post about the topic
    word = rf"(?<![a-z0-9]){re.escape(plain(topic))}(?![a-z0-9])"
    return re.search(word, plain("\n".join(_prose(text)))) is not None


def _number_or_lesson(p: Mapping[str, Any], text: str, _topic: str) -> bool:
    body = plain("\n".join(_prose(text)))
    return bool(re.search(r"\d", body)) or any(plain(w) in body for w in p.get("lesson_words", []))


def _ends_with_question(_p: Mapping[str, Any], text: str, _topic: str) -> bool:
    prose = _prose(text)
    return bool(prose) and prose[-1].endswith("?")


# (params, text, topic) -> does the text pass?
KINDS: dict[str, Callable[[Mapping[str, Any], str, str], bool]] = {
    "hook_max_chars": _short_hook,
    "max_chars": lambda p, text, _: len(text.strip()) <= int(p["max"]),
    "mentions_topic": _mentions_topic,
    "paragraph_max_chars": lambda p, text, _: all(len(x) <= int(p["max"]) for x in _prose(text)),
    "number_or_lesson": _number_or_lesson,
    "ends_with_question": _ends_with_question,
    "hashtag_count": lambda p, text, _: int(p["min"]) <= len(HASHTAG.findall(text)) <= int(p["max"]),
    "no_links": lambda _p, text, _: LINK.search(text) is None,
}


def check(text: str, topic: str, rules: Iterable[PostRule]) -> list[RuleResult]:
    """Every rule's result, in the rules' order. A kind the code does not know is an error."""
    results = []
    for r in rules:
        if r.kind not in KINDS:
            raise ValueError(f"unknown post rule kind: {r.kind}")
        results.append(RuleResult(r.id, r.label, KINDS[r.kind](r.params, text, topic)))
    return results


def draft_kind(post: Mapping[str, Any]) -> str:
    """A single image, the metaphor carousel ("story") or the tip carousel."""
    if post["format"] != "carousel":
        return "single"
    return "tip" if post.get("tip_id") else "story"


def recheck(post: Mapping[str, Any], body: str, rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The post's results with this text: the text rules checked again, first (as the robot stores them), then
    the results of the other checks (carousel_rules, tip_rules), which the text does not change."""
    text_rules = {r["id"] for r in rows}
    others = [r for r in post["rule_results"] if r["id"] not in text_rules]
    checked = check(body, post["topic_label"], load(rows, draft_kind(post)))
    return [*(r.as_row() for r in checked), *others]
