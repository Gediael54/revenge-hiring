"""The whole tip carousel must make sense (docs/carousel-engine.md, story checks). The rules are rows of the
table tip_rules (kind + params + label), so limits change without a deploy; each kind is one check below. The
caption kinds shared with the story carousel (slide_count, has_kinds, last_asks_question, caption_max_words,
caption_max_chars) run the same code as carousel.py.

A failure sends the script back to Claude with the rule named, or to the template; never to the person.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from itertools import combinations
from typing import Any

from app.modules.content.rules import RuleResult
from app.modules.rules import plain

from . import carousel
from .contracts import SCENE_IDS
from .tips import DocSources

SHARED = {
    "slide_count",
    "has_kinds",
    "last_asks_question",
    "caption_max_words",
    "caption_max_chars",
    "first_kind",
}


@dataclass(frozen=True)
class TipRule:
    id: str
    kind: str
    params: dict[str, Any]
    label: str


def load(rows: list[dict[str, Any]]) -> list[TipRule]:
    ordered = sorted((r for r in rows if r.get("active", True)), key=lambda r: r["position"])
    return [TipRule(r["id"], r["kind"], dict(r.get("params") or {}), r["label"]) for r in ordered]


def _has(text: str, words: str) -> bool:
    return bool(words) and plain(words) in plain(text)


def _of_kind(slides: list[dict[str, Any]], kind: str) -> list[dict[str, Any]]:
    return [s for s in slides if s["kind"] == kind]


def _arc(slides: list[dict[str, Any]], order: list[str]) -> bool:
    """Every kind is known, the kinds never go back in the order, the first and the last are the order's
    ends."""
    if not slides or any(s["kind"] not in order for s in slides):
        return False
    idx = [order.index(s["kind"]) for s in slides]
    return idx == sorted(idx) and slides[0]["kind"] == order[0] and slides[-1]["kind"] == order[-1]


def _one_subject(script: dict[str, Any]) -> bool:
    """The feature is named on the cover, on every fix slide and on the doc slide."""
    feature = (script.get("tip") or {}).get("feature", "")
    slides = script["slides"]
    named = [s for s in slides if s["kind"] in ("cover", "fix", "doc")]
    kinds = {s["kind"] for s in named}
    return kinds == {"cover", "fix", "doc"} and all(_has(s["caption"], feature) for s in named)


def _terms_introduced(slides: list[dict[str, Any]]) -> bool:
    """Each chip has a label and a term, and the term is said (caption or code) on its slide or an earlier
    one."""
    said = ""
    for s in slides:
        code = s.get("code") or {}
        said += f"\n{s['caption']}\n{code.get('before', '')}\n{code.get('after', '')}"
        for t in s.get("terms") or []:
            if not (str(t.get("label") or "").strip() and str(t.get("term") or "").strip()) or not _has(
                said, t["term"]
            ):
                return False
    return True


def _norm_code(code: str) -> str:
    return re.sub(r"\s+", " ", code).strip()


def _before_after(script: dict[str, Any]) -> bool:
    feature_code = (script.get("tip") or {}).get("feature_code", "")
    codes = [s.get("code") for s in _of_kind(script["slides"], "before_after")]
    return bool(codes) and all(
        c
        and _norm_code(c["before"])
        and _norm_code(c["after"])
        and _norm_code(c["before"]) != _norm_code(c["after"])
        and feature_code
        and feature_code.lower() in c["after"].lower()
        for c in codes
    )


def _code_lines(slides: list[dict[str, Any]], max_lines: int, max_chars: int) -> bool:
    for s in slides:
        code = s.get("code")
        if code:
            for part in (code["before"], code["after"]):
                lines = part.split("\n")
                if len(lines) > max_lines or any(len(line) > max_chars for line in lines):
                    return False
    return True


def similarity(a: str, b: str) -> float:
    """Normalised text similarity (0..1): accents, case and punctuation ignored."""

    def norm(t: str) -> str:
        return re.sub(r"[^a-z0-9 ]", "", plain(t))

    return SequenceMatcher(None, norm(a), norm(b), autojunk=False).ratio()


def _passes(rule: TipRule, script: dict[str, Any], sources: DocSources) -> bool:  # noqa: PLR0911
    p, slides = rule.params, script["slides"]
    if rule.kind in SHARED:
        return carousel._passes(carousel.CarouselRule(rule.id, rule.kind, p, rule.label), script)
    if rule.kind == "arc_order":
        return _arc(slides, list(p["order"]))
    if rule.kind == "one_subject":
        return _one_subject(script)
    if rule.kind == "doc_allow_listed":
        tip = script.get("tip") or {}
        return bool(tip) and sources.allows(tip.get("technology", ""), tip.get("doc_url", ""))
    if rule.kind == "terms_introduced":
        return _terms_introduced(slides)
    if rule.kind == "before_after":
        return _before_after(script)
    if rule.kind == "code_max_lines":
        return _code_lines(slides, int(p["max_lines"]), int(p["max_chars"]))
    if rule.kind == "no_repeats":
        return all(
            similarity(a["caption"], b["caption"]) < float(p["max_similarity"])
            for a, b in combinations(slides, 2)
        )
    if rule.kind == "scene_allowed":
        scenes = p["scenes"]
        return all(s["scene_id"] in SCENE_IDS and s["scene_id"] in scenes.get(s["kind"], []) for s in slides)
    if rule.kind == "title_max_chars":
        return int(p.get("min", 1)) <= len(script["publication_title"].strip()) <= int(p["max"])
    if rule.kind == "title_names_feature":
        return _has(script["publication_title"], (script.get("tip") or {}).get("feature", ""))
    raise ValueError(f"unknown tip rule kind: {rule.kind}")


def check(script: dict[str, Any], rules: list[TipRule], sources: DocSources) -> list[RuleResult]:
    return [RuleResult(r.id, r.label, _passes(r, script, sources)) for r in rules]
