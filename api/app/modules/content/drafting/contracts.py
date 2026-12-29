"""Contracts of the tip carousel (docs/carousel-engine.md): Problem -> Tip -> Script.

The Script is what the robot stores in posts.carousel and what the site draws. Its shape is versioned: a
change of shape bumps SCRIPT_VERSION. SCRIPT_SCHEMA is the JSON Schema of it (also written to
api/tests/fixtures/tip_script/script.schema.json for the site, a test keeps both equal).

The scene vocabulary is closed and lives only here (SCENE_IDS): every style of the site draws every scene_id.
Which scene each slide kind may use is a rule row (tip_rules, kind scene_allowed), checked by coherence.py.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

SCRIPT_VERSION = 1

# slide kinds of a tip carousel, in the order the story tells them
TIP_KINDS = ("cover", "problem", "why", "fix", "before_after", "doc", "question")

# what a slide's illustration shows; closed vocabulary, every style draws each one
SCENE_IDS = (
    "cover",  # the title card: the feature as the hero of the story
    "manual",  # someone doing by hand what a tool already does
    "repeat",  # the same block of code copied again and again
    "flow",  # how the pieces connect (why it breaks, why it works)
    "fix",  # the tool feature taking over the manual work
    "checklist",  # the fix as a short list of steps that are now done
    "code",  # the before / after code panels
    "doc",  # the official documentation page the tip comes from
    "question",  # the closing question to the reader
)

STYLES = ("sistema", "isometrico", "rabisco", "diagrama")

PROBLEM_SOURCES = ("stackoverflow", "repo", "job", "profile")
PROBLEM_KINDS = ("manual_work", "repeated_code", "misuse")


@dataclass(frozen=True)
class Problem:
    """One real pain about the topic. score: votes (Stack Overflow) or how many jobs / profile entries say
    it."""

    source: str
    ref: str  # URL or path of where it was found
    title: str
    kind: str
    score: int
    tags: tuple[str, ...] = ()  # extra (robot only): tags or technology hints used to match a tip

    def as_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "ref": self.ref,
            "title": self.title,
            "kind": self.kind,
            "score": self.score,
            "tags": list(self.tags),
        }


@dataclass(frozen=True)
class Term:
    label: str  # what the chip says (Portuguese)
    term: str  # the word the chip points at, introduced on or before its slide

    def as_dict(self) -> dict[str, Any]:
        return {"label": self.label, "term": self.term}


@dataclass(frozen=True)
class Tip:
    """The documented fix for a Problem. The spec's fields are problem, feature, doc_url, doc_section, before,
    after and why; the rest are the Portuguese pieces the templates are filled with and the data the checks
    need."""

    id: str
    technology: str  # key, as in doc_sources
    technology_label: str  # "Python"
    feature: str  # name of the feature as the captions write it ("@retry do tenacity")
    feature_code: str  # how the feature appears in the after code ("@retry")
    doc_url: str
    doc_section: str
    before: str
    after: str
    language: str
    why: str
    pain: str  # what is done by hand, infinitive ("escrever laço de nova tentativa na mão")
    symptom: str
    fix: str
    terms: tuple[Term, ...] = ()
    hashtags: tuple[str, ...] = ()
    style_hint: str = "sistema"
    problem: Problem | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "technology": self.technology,
            "technology_label": self.technology_label,
            "problem": self.problem.as_dict() if self.problem else None,
            "feature": self.feature,
            "feature_code": self.feature_code,
            "doc_url": self.doc_url,
            "doc_section": self.doc_section,
            "before": self.before,
            "after": self.after,
            "language": self.language,
            "why": self.why,
            "pain": self.pain,
            "symptom": self.symptom,
            "fix": self.fix,
            "terms": [t.as_dict() for t in self.terms],
            "hashtags": list(self.hashtags),
            "style_hint": self.style_hint,
        }

    @staticmethod
    def from_dict(d: dict[str, Any]) -> Tip:
        p = d.get("problem")
        return Tip(
            id=d["id"],
            technology=d["technology"],
            technology_label=d["technology_label"],
            feature=d["feature"],
            feature_code=d["feature_code"],
            doc_url=d["doc_url"],
            doc_section=d["doc_section"],
            before=d["before"],
            after=d["after"],
            language=d["language"],
            why=d["why"],
            pain=d["pain"],
            symptom=d["symptom"],
            fix=d["fix"],
            terms=tuple(Term(t["label"], t["term"]) for t in d.get("terms") or []),
            hashtags=tuple(d.get("hashtags") or []),
            style_hint=d.get("style_hint") or "sistema",
            problem=Problem(
                p["source"], p["ref"], p["title"], p["kind"], int(p["score"]), tuple(p.get("tags") or [])
            )
            if p
            else None,
        )


@dataclass(frozen=True)
class Code:
    before: str
    after: str
    language: str

    def as_dict(self) -> dict[str, Any]:
        return {"before": self.before, "after": self.after, "language": self.language}


@dataclass(frozen=True)
class Slide:
    kind: str
    caption: str
    scene_id: str
    terms: tuple[Term, ...] = ()
    code: Code | None = None
    scene_prompt: str = ""  # optional free text for an AI scene; never set by the templates

    def as_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "kind": self.kind,
            "caption": self.caption,
            "scene_id": self.scene_id,
            "terms": [t.as_dict() for t in self.terms],
        }
        if self.code is not None:
            out["code"] = self.code.as_dict()
        if self.scene_prompt:
            out["scene_prompt"] = self.scene_prompt
        return out


@dataclass(frozen=True)
class Script:
    publication_title: str
    style_hint: str
    slides: tuple[Slide, ...]
    tip: dict[str, Any] = field(
        default_factory=dict[str, Any]
    )  # optional extra: what the story is about (see tip_block)
    version: int = SCRIPT_VERSION

    def as_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "version": self.version,
            "publication_title": self.publication_title,
            "style_hint": self.style_hint,
            "slides": [s.as_dict() for s in self.slides],
        }
        if self.tip:
            out["tip"] = dict(self.tip)
        return out


def tip_block(tip: Tip) -> dict[str, Any]:
    """The optional `tip` field of a Script: the subject of the story, filled by the robot (never by Claude),
    so the coherence checks and the site can name the feature and link the documentation."""
    return {
        "id": tip.id,
        "technology": tip.technology,
        "feature": tip.feature,
        "feature_code": tip.feature_code,
        "doc_url": tip.doc_url,
        "doc_section": tip.doc_section,
        "problem_ref": tip.problem.ref if tip.problem else "",
    }


_STR = {"type": "string"}
_TERM = {
    "type": "object",
    "additionalProperties": False,
    "required": ["label", "term"],
    "properties": {"label": {"type": "string", "minLength": 1}, "term": {"type": "string", "minLength": 1}},
}

SCRIPT_SCHEMA: dict[str, Any] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "Tip carousel script (posts.carousel)",
    "type": "object",
    "additionalProperties": False,
    "required": ["version", "publication_title", "style_hint", "slides"],
    "properties": {
        "version": {"const": SCRIPT_VERSION},
        "publication_title": {"type": "string", "minLength": 1},
        "style_hint": {"enum": list(STYLES)},
        "slides": {
            "type": "array",
            "minItems": 1,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["kind", "caption", "scene_id", "terms"],
                "properties": {
                    "kind": {"enum": list(TIP_KINDS)},
                    "caption": {"type": "string", "minLength": 1},
                    "scene_id": {"enum": list(SCENE_IDS)},
                    "terms": {"type": "array", "items": _TERM},
                    "code": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["before", "after", "language"],
                        "properties": {"before": _STR, "after": _STR, "language": _STR},
                    },
                    "scene_prompt": _STR,
                },
            },
        },
        "tip": {
            "type": "object",
            "additionalProperties": False,
            "required": [
                "id",
                "technology",
                "feature",
                "feature_code",
                "doc_url",
                "doc_section",
                "problem_ref",
            ],
            "properties": {
                k: _STR
                for k in (
                    "id",
                    "technology",
                    "feature",
                    "feature_code",
                    "doc_url",
                    "doc_section",
                    "problem_ref",
                )
            },
        },
    },
}


def contract_errors(script: dict[str, Any]) -> list[str]:
    """What in a stored script does not follow SCRIPT_SCHEMA (a small checker, no jsonschema dependency)."""
    errors: list[str] = []
    allowed = set(SCRIPT_SCHEMA["properties"])
    errors += [f"unknown field {k}" for k in script if k not in allowed]
    errors += [f"missing field {k}" for k in SCRIPT_SCHEMA["required"] if k not in script]
    if script.get("version", SCRIPT_VERSION) != SCRIPT_VERSION:
        errors.append("version")
    if not str(script.get("publication_title", "x")).strip():
        errors.append("publication_title is empty")
    if script.get("style_hint", STYLES[0]) not in STYLES:
        errors.append("style_hint")
    slides = script.get("slides", [])
    if not isinstance(slides, list) or not slides:
        errors.append("slides")
        slides = []
    slide_fields = set(SCRIPT_SCHEMA["properties"]["slides"]["items"]["properties"])
    for i, s in enumerate(slides):
        errors += [f"slide {i + 1}: unknown field {k}" for k in s if k not in slide_fields]
        if s.get("kind") not in TIP_KINDS:
            errors.append(f"slide {i + 1}: kind")
        if s.get("scene_id") not in SCENE_IDS:
            errors.append(f"slide {i + 1}: scene_id")
        if not str(s.get("caption", "")).strip():
            errors.append(f"slide {i + 1}: caption")
        terms = s.get("terms")
        if not isinstance(terms, list) or any(
            set(t) != {"label", "term"} or not t["label"] or not t["term"] for t in terms
        ):
            errors.append(f"slide {i + 1}: terms")
        code = s.get("code")
        if code is not None and set(code) != {"before", "after", "language"}:
            errors.append(f"slide {i + 1}: code")
    return errors
