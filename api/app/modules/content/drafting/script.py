"""Tip -> Script (the slides of a tip carousel) and the short post text.

Template path (always available, no AI): one row of carousel_templates per slide kind, Portuguese wording with
slots filled from the Tip, plus the publication title and the post's hook line. Same Tip, same Script, byte
for byte.

Claude path (optional): Claude writes the captions, chips and scene ids; the code, the subject and the version
come from the Tip, never from Claude. The script is checked by tip_rules; a broken rule goes back to Claude
with the rule named, up to max_attempts. If Claude fails or still breaks a rule, the template script is used.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from app.modules.content.rules import RuleResult
from app.shared import claude

from .coherence import TipRule, check
from .contracts import SCENE_IDS, TIP_KINDS, Code, Script, Slide, Term, Tip, tip_block
from .drafts import hashtag
from .tips import DocSources, doc_host

log = logging.getLogger(__name__)

EXTRA_KINDS = ("publication_title", "post_hook")
SLOTS = ("feature", "feature_code", "technology", "pain", "symptom", "why", "fix", "doc_section", "doc_host")


@dataclass(frozen=True)
class Template:
    id: str
    kind: str
    text: str
    scene_id: str
    with_terms: bool


@dataclass(frozen=True)
class Templates:
    slides: tuple[Template, ...]  # in the order of the story
    publication_title: str
    post_hook: str


def load_templates(rows: list[dict[str, Any]]) -> Templates:
    """Active rows in their order. Every slide kind of a tip, the publication title and the hook must be
    there."""
    ordered = [r for r in sorted(rows, key=lambda r: r["position"]) if r.get("active", True)]
    by_kind = {r["kind"]: r for r in ordered}
    missing = [k for k in (*TIP_KINDS, *EXTRA_KINDS) if k not in by_kind]
    if missing:
        raise ValueError(f"carousel_templates without: {', '.join(missing)}")
    slides = tuple(
        Template(r["id"], r["kind"], r["template"], r.get("scene_id") or "", bool(r.get("with_terms")))
        for r in ordered
        if r["kind"] in TIP_KINDS
    )
    return Templates(slides, by_kind["publication_title"]["template"], by_kind["post_hook"]["template"])


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def fill(template: str, tip: Tip) -> str:
    slots = {
        "feature": tip.feature,
        "feature_code": tip.feature_code,
        "technology": tip.technology_label,
        "pain": tip.pain,
        "symptom": tip.symptom,
        "why": tip.why,
        "fix": tip.fix,
        "doc_section": tip.doc_section,
        "doc_host": doc_host(tip.doc_url),
    }
    try:
        return _clean(template.format_map(slots))
    except (KeyError, IndexError, ValueError) as error:
        raise ValueError(
            f"template {template!r} has an unknown slot ({error}); slots: {', '.join(SLOTS)}"
        ) from error


def _code(tip: Tip) -> Code:
    return Code(tip.before.strip("\n"), tip.after.strip("\n"), tip.language)


def template_script(tip: Tip, templates: Templates) -> Script:
    slides = tuple(
        Slide(
            t.kind,
            fill(t.text, tip),
            t.scene_id,
            tip.terms if t.with_terms else (),
            _code(tip) if t.kind == "before_after" else None,
        )
        for t in templates.slides
    )
    return Script(fill(templates.publication_title, tip), tip.style_hint, slides, tip_block(tip))


def post_body(tip: Tip, templates: Templates) -> str:
    """The short post text (docs/content-direction.md): the hook line and the tip's hashtags; the image says
    the rest."""
    tags = [t for t in dict.fromkeys(hashtag(h) for h in tip.hashtags) if len(t) > 1]
    hook = fill(templates.post_hook, tip)
    return f"{hook}\n\n{' '.join(tags)}" if tags else hook


# ---------------------------------------------------------------- Claude path
CLAUDE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "publication_title": {"type": "string", "description": "Brazilian Portuguese; names the feature"},
        "slides": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "kind": {"type": "string", "enum": list(TIP_KINDS)},
                    "caption": {
                        "type": "string",
                        "description": "Brazilian Portuguese, written on the slide",
                    },
                    "scene_id": {"type": "string", "enum": list(SCENE_IDS)},
                    "terms": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {"label": {"type": "string"}, "term": {"type": "string"}},
                            "required": ["label", "term"],
                        },
                    },
                },
                "required": ["kind", "caption", "scene_id", "terms"],
            },
        },
    },
    "required": ["publication_title", "slides"],
}

SYSTEM = (
    "You write the script of a LinkedIn carousel that teaches one specific professional tip to Brazilian developers, "  # noqa: E501
    "in Brazilian Portuguese with exact accents. Use only the tip given; never invent features, options or numbers. "  # noqa: E501
    "Answer only in the requested JSON format."
)


def prompt(tip: Tip, rules: list[TipRule], failed: list[str]) -> str:
    lines = [
        f"Technology: {tip.technology_label}. Feature: {tip.feature} (in code: {tip.feature_code}).",
        f"What people do by hand: {tip.pain}. Symptom: {tip.symptom}",
        f"Why the feature is better: {tip.why}",
        f"How it fixes it: {tip.fix}",
        f"Official documentation: {tip.doc_url} (section: {tip.doc_section}).",
        f"Before ({tip.language}):\n{tip.before}",
        f"After ({tip.language}):\n{tip.after}",
        "",
        f"Slides in this order: {', '.join(TIP_KINDS)}. The before_after slide shows the code above (added by us); its "  # noqa: E501
        "chips (terms) name words of that code. Every chip's term must appear in a caption or the code of its slide "  # noqa: E501
        "or of an earlier one. Name the feature exactly as written above on the cover, the fix and the doc slides "  # noqa: E501
        "and in the publication title.",
        "",
        "Rules the script must follow:",
        *[f"- {r.label}" for r in rules],
    ]
    if failed:
        lines += ["", "The previous version broke these rules; fix them: " + "; ".join(failed) + "."]
    return "\n".join(lines)


def from_answer(answer: dict[str, Any], tip: Tip) -> Script:
    slides = []
    for s in answer.get("slides") or []:
        kind = str(s.get("kind", "")).strip()
        terms = tuple(
            Term(_clean(str(t.get("label", ""))), _clean(str(t.get("term", ""))))
            for t in s.get("terms") or []
        )
        slides.append(
            Slide(
                kind,
                _clean(str(s.get("caption", ""))),
                str(s.get("scene_id", "")).strip(),
                terms,
                _code(tip) if kind == "before_after" else None,
            )
        )
    return Script(
        _clean(str(answer.get("publication_title", ""))), tip.style_hint, tuple(slides), tip_block(tip)
    )


@dataclass(frozen=True)
class ScriptDraft:
    script: dict[str, Any]
    results: list[RuleResult]
    attempts: int  # Claude calls made (0 on the template path)
    source: str  # "template" or "claude"

    @property
    def passed(self) -> bool:
        return all(r.passed for r in self.results)


def write_script(  # noqa: PLR0913, PLR0917
    tip: Tip,
    templates: Templates,
    rules: list[TipRule],
    sources: DocSources,
    max_attempts: int,
    call: Callable[..., dict[str, Any]] | None = None,
) -> ScriptDraft:
    """Claude when `call` is given, checked by the rules and retried with the broken rules named; the template
    script when there is no call, Claude raises, or the last attempt still breaks a rule."""
    attempts = 0
    if call is not None:
        failed: list[str] = []
        for attempts in range(1, max_attempts + 1):
            try:
                answer = call(prompt(tip, rules, failed), CLAUDE_SCHEMA, system=SYSTEM)
            except claude.ClaudeError as error:
                log.warning("tip script: Claude failed (%s); using the template", error)
                break
            script = from_answer(answer, tip).as_dict()
            results = check(script, rules, sources)
            if all(r.passed for r in results):
                return ScriptDraft(script, results, attempts, "claude")
            failed = [r.label for r in results if not r.passed]
        else:
            log.warning(
                "tip script: Claude still breaks %s after %d attempts; using the template",
                ", ".join(failed),
                attempts,
            )
    script = template_script(tip, templates).as_dict()
    return ScriptDraft(script, check(script, rules, sources), attempts, "template")
