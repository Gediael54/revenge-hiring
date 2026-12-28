"""The Tip: the documented fix for a Problem.

    doc_sources   allow-list of official documentation base URLs per technology (table doc_sources)
    load_tips     the seed catalogue (table tips): real tips written from the official docs, no AI
    select_tip    the topic's tip that best matches the Problems found, in the profile's focus, not used
    before propose_tip   optional Claude path: Problem + a documentation page -> a Tip, refused unless the
    page is allowed

Same input, same Tip.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Any
from urllib.parse import urlsplit

from app.modules.rules import plain, skill_key
from app.shared import claude

from .contracts import STYLES, Problem, Term, Tip
from .problems import NO_FOCUS, Focus

log = logging.getLogger(__name__)


# ---------------------------------------------------------------- allow-list (table doc_sources)
@dataclass(frozen=True)
class DocSource:
    technology: str
    label: str
    base_urls: tuple[str, ...]
    stackoverflow_tag: str


class DocSources:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self.by_key = {
            skill_key(r["technology"]): DocSource(
                skill_key(r["technology"]),
                r["label"],
                tuple(r.get("base_urls") or ()),
                r.get("stackoverflow_tag") or "",
            )
            for r in rows
            if r.get("active", True)
        }

    def get(self, technology: str) -> DocSource | None:
        return self.by_key.get(skill_key(technology))

    def allows(self, technology: str, url: str) -> bool:
        """https, same host and a path under one of the technology's base URLs (no look-alike hosts or
        ../)."""
        source = self.get(technology)
        u = urlsplit(url)
        if source is None or u.scheme != "https" or ".." in u.path:
            return False
        for base in source.base_urls:
            b = urlsplit(base)
            prefix = b.path if b.path.endswith("/") else b.path + "/"
            if u.netloc == b.netloc and (
                u.path == b.path or u.path.startswith(prefix) or b.path in ("", "/")
            ):
                return True
        return False


def doc_host(url: str) -> str:
    return urlsplit(url).netloc


# ---------------------------------------------------------------- the catalogue (table tips)
@dataclass(frozen=True)
class CatalogueTip:
    tip: Tip
    keywords: tuple[str, ...]  # plain words matched against a Problem's title and tags


def load_tips(rows: list[dict[str, Any]], sources: DocSources) -> list[CatalogueTip]:
    """Active tips whose doc_url is in their technology's allow-list (a tip outside it is dropped and
    logged)."""
    out = []
    for r in sorted((r for r in rows if r.get("active", True)), key=lambda r: r["id"]):
        source = sources.get(r["technology"])
        if source is None or not sources.allows(r["technology"], r["doc_url"]):
            log.warning(
                "tips: %s dropped, %s is not in the allow-list of %s", r["id"], r["doc_url"], r["technology"]
            )
            continue
        tip = Tip(
            id=r["id"],
            technology=source.technology,
            technology_label=source.label,
            feature=r["feature"],
            feature_code=r["feature_code"],
            doc_url=r["doc_url"],
            doc_section=r["doc_section"],
            before=r["before"],
            after=r["after"],
            language=r["language"],
            why=r["why"],
            pain=r["pain"],
            symptom=r["symptom"],
            fix=r["fix"],
            terms=tuple(Term(t["label"], t["term"]) for t in r.get("terms") or []),
            hashtags=tuple(r.get("hashtags") or ()),
            style_hint=r.get("style_hint") or STYLES[0],
        )
        out.append(CatalogueTip(tip, tuple(plain(k) for k in r.get("keywords") or [])))
    return out


def matches(entry: CatalogueTip, problem: Problem) -> bool:
    title = plain(problem.title)
    tags = {plain(t) for t in problem.tags}
    return any(
        k in tags or re.search(rf"(?<![a-z0-9]){re.escape(k)}(?![a-z0-9])", title) for k in entry.keywords
    )


def candidates(topic_key: str, catalogue: list[CatalogueTip]) -> list[CatalogueTip]:
    """Tips of the topic's technology, or tagged with it ("llm" finds the Claude tips)."""
    k = skill_key(topic_key)
    return [c for c in catalogue if c.tip.technology == k or k in c.keywords]


def select_tip(
    topic_key: str,
    problems: list[Problem],
    catalogue: list[CatalogueTip],
    used: set[str],
    focus: Focus = NO_FOCUS,
) -> Tip | None:
    """The topic's tip, in this order: not used by the profile before; matched by a Problem; more terms of the
    profile's focus; the strongest matching Problem; the id. The Tip carries its best Problem (None if
    none)."""
    ranked = []
    for c in candidates(topic_key, catalogue):
        found = sorted((p for p in problems if matches(c, p)), key=lambda p: (-p.score, p.source, p.ref))
        best = found[0] if found else None
        focus_hits = focus.hits((c.tip.technology, *c.keywords))
        ranked.append(
            (
                (c.tip.id in used, best is None, -focus_hits, -(best.score if best else 0), c.tip.id),
                replace(c.tip, problem=best),
            )
        )
    return min(ranked, key=lambda x: x[0])[1] if ranked else None


# ---------------------------------------------------------------- optional: Claude proposes a Tip
TIP_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "feature": {
            "type": "string",
            "description": "the feature as captions write it, e.g. '@retry do tenacity'",
        },
        "feature_code": {"type": "string", "description": "how the feature appears in the after code"},
        "doc_section": {"type": "string", "description": "the section of the documentation page"},
        "before": {"type": "string", "description": "the manual or repeated way, up to 10 short lines"},
        "after": {"type": "string", "description": "the same with the feature, up to 10 short lines"},
        "language": {"type": "string"},
        "why": {"type": "string", "description": "Brazilian Portuguese, one sentence"},
        "pain": {"type": "string", "description": "Brazilian Portuguese infinitive: what is done by hand"},
        "symptom": {"type": "string", "description": "Brazilian Portuguese, one sentence"},
        "fix": {"type": "string", "description": "Brazilian Portuguese, one short sentence"},
        "terms": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"label": {"type": "string"}, "term": {"type": "string"}},
                "required": ["label", "term"],
            },
        },
        "hashtags": {"type": "array", "items": {"type": "string"}},
    },
    "required": [
        "feature",
        "feature_code",
        "doc_section",
        "before",
        "after",
        "language",
        "why",
        "pain",
        "symptom",
        "fix",
        "terms",
        "hashtags",
    ],
}

TIP_SYSTEM = (
    "You write technical tips for LinkedIn carousels for Brazilian developers. Use only what the documentation page "  # noqa: E501
    "says; never invent APIs, options or numbers. Answer only in the requested JSON format."
)


def propose_tip(  # noqa: PLR0913, PLR0917
    problem: Problem,
    technology: str,
    doc_url: str,
    page_text: str,
    sources: DocSources,
    call: Callable[..., dict[str, Any]] = claude.claude_json,
) -> Tip | None:
    """A Tip written by Claude from the Problem and the text of an allowed documentation page. None when the
    page is not in the technology's allow-list (Claude is not even called), Claude fails, or the answer is not
    usable."""
    source = sources.get(technology)
    if source is None or not sources.allows(technology, doc_url):
        log.warning("tips: %s is not an allowed documentation page of %s", doc_url, technology)
        return None
    prompt = "\n".join(
        [
            f"Problem ({problem.source}): {problem.title}",
            f"Technology: {source.label}",
            f"Official documentation page: {doc_url}",
            "Write the tip: the manual or repeated way (before) and the documented feature that removes it (after).",  # noqa: E501
            "",
            "Page text:",
            page_text[:12000],
        ]
    )
    try:
        a = call(prompt, TIP_SCHEMA, system=TIP_SYSTEM)
    except claude.ClaudeError as error:
        log.warning("tips: Claude failed proposing a tip: %s", error)
        return None
    text = {k: str(a.get(k) or "").strip() for k in TIP_SCHEMA["required"] if k not in ("terms", "hashtags")}
    terms = tuple(
        Term(str(t.get("label") or "").strip(), str(t.get("term") or "").strip())
        for t in a.get("terms") or []
    )
    if (
        not all(text.values())
        or text["feature_code"] not in text["after"]
        or text["before"] == text["after"]
        or not all(t.label and t.term for t in terms)
    ):
        log.warning("tips: Claude's tip is incomplete or its after code does not use the feature")
        return None
    return Tip(
        id=f"claude-{source.technology}-{plain(text['feature_code']).replace(' ', '-')}",
        technology=source.technology,
        technology_label=source.label,
        doc_url=doc_url,
        terms=terms,
        hashtags=tuple(str(h) for h in a.get("hashtags") or []),
        problem=problem,
        **text,
    )
