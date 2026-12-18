"""LinkedIn best practices checked on a post draft. The rules are rows of the table post_rules (kind + params +
label), so they are tuned without a deploy; each kind is one check below."""
from __future__ import annotations

import re
from dataclasses import dataclass

from app.modules.rules import plain

HASHTAG = re.compile(r"(?<![\w#])#[^\s#]+")
# a URL or a bare domain; ".net" and ".js" are left out on purpose ("ASP.NET", "Node.js" are not links)
LINK = re.compile(r"https?://|www\.|\b[\w-]+\.(?:com|io|dev|org|ly|me)(?:\.br)?(?:/|\b)", re.I)


@dataclass(frozen=True)
class PostRule:
    id: str
    kind: str
    params: dict
    label: str


@dataclass(frozen=True)
class RuleResult:
    id: str
    label: str
    passed: bool

    def as_row(self) -> dict:
        return {"id": self.id, "label": self.label, "passed": self.passed}


def load(rows: list[dict], draft: str | None = None) -> list[PostRule]:
    """Active rules in their order, from the table's rows. With `draft` ('single', 'story' or 'tip'), only the rules
    whose applies_to lists it (a row without applies_to applies to every draft)."""
    ordered = sorted((r for r in rows if r.get("active", True)
                      and (draft is None or draft in r.get("applies_to", [draft]))), key=lambda r: r["position"])
    return [PostRule(r["id"], r["kind"], dict(r.get("params") or {}), r["label"]) for r in ordered]


def _paragraphs(text: str) -> list[str]:
    return [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]


def _hashtags_only(paragraph: str) -> bool:
    return not HASHTAG.sub("", paragraph).strip()


def _prose(text: str) -> list[str]:
    """Paragraphs without the hashtag block."""
    return [p for p in _paragraphs(text) if not _hashtags_only(p)]


def _passes(rule: PostRule, text: str, topic: str) -> bool:
    p = rule.params
    prose = _prose(text)
    if rule.kind == "hook_max_chars":
        lines = [line.strip() for line in text.strip().splitlines() if line.strip()][: int(p.get("lines", 2))]
        return bool(lines) and len("\n".join(lines)) <= int(p["max"])
    if rule.kind == "max_chars":
        return len(text.strip()) <= int(p["max"])
    if rule.kind == "mentions_topic":
        # in the prose: a hashtag alone does not make the post about the topic
        return re.search(rf"(?<![a-z0-9]){re.escape(plain(topic))}(?![a-z0-9])", plain("\n".join(prose))) is not None
    if rule.kind == "paragraph_max_chars":
        return all(len(x) <= int(p["max"]) for x in prose)
    if rule.kind == "number_or_lesson":
        body = plain("\n".join(prose))
        return bool(re.search(r"\d", body)) or any(plain(w) in body for w in p.get("lesson_words", []))
    if rule.kind == "ends_with_question":
        return bool(prose) and prose[-1].rstrip().endswith("?")
    if rule.kind == "hashtag_count":
        return int(p["min"]) <= len(HASHTAG.findall(text)) <= int(p["max"])
    if rule.kind == "no_links":
        return LINK.search(text) is None
    raise ValueError(f"unknown post rule kind: {rule.kind}")


def check(text: str, topic: str, rules: list[PostRule]) -> list[RuleResult]:
    return [RuleResult(r.id, r.label, _passes(r, text, topic)) for r in rules]
