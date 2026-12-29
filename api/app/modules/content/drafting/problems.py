"""Where the problems of a tip come from (docs/content-direction.md, "Where the problems come from"):

    StackOverflow       questions tagged with the topic, last 12 months, by votes, with an accepted answer
    job_problems        repetitive or manual tasks in the collected jobs (phrase rules, table problem_phrases)
    profile_problems    what the person says they do by hand (structured profile) and the achievements'
    wording RepoSource          the person's repositories: interface only, off until the access decision is
    made

Everything is deterministic: the same input gives the same Problems in the same order. The HTTP client of
Stack Overflow is injectable, so the tests use recorded fixtures and never the network.
"""

from __future__ import annotations

import html
import logging
import os
import re
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any, Protocol

import requests

from app.modules import profiles as prof
from app.modules.rules import plain

from .contracts import PROBLEM_KINDS, Problem

log = logging.getLogger(__name__)


# ---------------------------------------------------------------- phrase rules (table problem_phrases)
@dataclass(frozen=True)
class PhraseRule:
    id: str
    pattern: str  # accent-free, lowercase words, matched as whole words
    kind: str  # manual_work | repeated_code | misuse
    label: str  # Portuguese, the Problem's title
    sources: tuple[str, ...]
    tags: tuple[str, ...]  # technology hints, used to match a tip

    def matches(self, text: str) -> bool:
        return (
            re.search(rf"(?<![a-z0-9]){re.escape(plain(self.pattern))}(?![a-z0-9])", plain(text)) is not None
        )


def load_phrases(rows: list[dict[str, Any]]) -> list[PhraseRule]:
    """Active rules in their order; a kind outside the contract is an error (the table checks it too)."""
    out = []
    for r in sorted((r for r in rows if r.get("active", True)), key=lambda r: r["position"]):
        if r["kind"] not in PROBLEM_KINDS:
            raise ValueError(f"unknown problem kind: {r['kind']}")
        out.append(
            PhraseRule(
                r["id"],
                r["pattern"],
                r["kind"],
                r["label"],
                tuple(r.get("sources") or ()),
                tuple(r.get("tags") or ()),
            )
        )
    return out


def classify(text: str, phrases: list[PhraseRule], source: str, default: str = "misuse") -> str:
    """Kind of the first phrase rule of this source that matches the text; the default otherwise."""
    return next((p.kind for p in phrases if source in p.sources and p.matches(text)), default)


# ---------------------------------------------------------------- content focus (table content_focus)
@dataclass(frozen=True)
class Focus:
    id: str
    terms: frozenset[str]  # technology keys and tags, plain

    def hits(self, words: Iterable[str]) -> int:
        return len({plain(w) for w in words} & self.terms)


NO_FOCUS = Focus("", frozenset())


def load_focus(row: dict[str, Any] | None) -> Focus:
    if not row:
        return NO_FOCUS
    return Focus(row["id"], frozenset(plain(t) for t in row.get("terms") or []))


# ---------------------------------------------------------------- Stack Overflow
Getter = Callable[[str, dict[str, Any]], dict[str, Any]]
THROTTLED = 502  # the API's error_id
API = "https://api.stackexchange.com/2.3/search/advanced"


def _default_get(url: str, params: dict[str, Any]) -> dict[str, Any]:
    # the API sends gzip (requests unpacks it) and answers errors as JSON with error_id, even on HTTP 400
    r = requests.get(url, params=params, timeout=30, headers={"User-Agent": "vagas-dados-bot (content tips)"})
    data: dict[str, Any] = r.json()
    return data


class StackOverflow:
    """Public Stack Exchange API, /search/advanced. Without a key the quota is 300 requests a day per IP
    (enough for one call per profile a day); STACKEXCHANGE_KEY raises it to 10,000. The API may answer
    `backoff: N`: no call of the same method is made in the next N seconds (we wait), and on error_id 502
    (throttle) we stop for this run."""

    def __init__(  # noqa: PLR0913
        self,
        get: Getter | None = None,
        *,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
        page_size: int = 30,
        window_days: int = 365,
        phrases: list[PhraseRule] | None = None,
        key: str | None = None,
    ) -> None:
        self.get = get or _default_get
        self.sleep, self.clock = sleep, clock
        self.page_size, self.window_days = page_size, window_days
        self.phrases = phrases or []
        self.key = key if key is not None else os.environ.get("STACKEXCHANGE_KEY", "")
        self.not_before = 0.0
        self.throttled = False

    def params(self, tag: str, today: date) -> dict[str, Any]:
        since = datetime.combine(today - timedelta(days=self.window_days), datetime.min.time(), UTC)
        p = {
            "order": "desc",
            "sort": "votes",
            "tagged": tag,
            "accepted": "True",
            "fromdate": int(since.timestamp()),
            "site": "stackoverflow",
            "pagesize": self.page_size,
            "filter": "default",
        }
        if self.key:
            p["key"] = self.key
        return p

    def fetch(self, tag: str, today: date) -> dict[str, Any] | None:
        if self.throttled:
            return None
        wait = self.not_before - self.clock()
        if wait > 0:
            self.sleep(wait)
        try:
            data = self.get(API, self.params(tag, today))
        except (requests.RequestException, ValueError) as error:
            log.warning("stackoverflow: %s", error)
            return None
        if data.get("backoff"):
            self.not_before = self.clock() + float(data["backoff"])
        if "error_id" in data:
            log.warning("stackoverflow: %s %s", data.get("error_name"), data.get("error_message"))
            self.throttled = data["error_id"] == THROTTLED
            return None
        log.info("stackoverflow: quota %s of %s left", data.get("quota_remaining"), data.get("quota_max"))
        return data

    def problems(self, tag: str, today: date) -> list[Problem]:
        """Questions with an accepted answer, created in the window, by votes; ties by question id."""
        data = self.fetch(tag, today)
        if data is None:
            return []
        since = self.params(tag, today)["fromdate"]
        items = [
            q
            for q in data.get("items") or []
            if q.get("accepted_answer_id") and int(q.get("creation_date") or 0) >= since
        ]
        items.sort(key=lambda q: (-int(q["score"]), int(q["question_id"])))
        out = []
        for q in items:
            title = html.unescape(q["title"])
            out.append(
                Problem(
                    "stackoverflow",
                    q["link"],
                    title,
                    classify(title, self.phrases, "stackoverflow"),
                    int(q["score"]),
                    tuple(q.get("tags") or ()),
                )
            )
        return out


# ---------------------------------------------------------------- jobs and profile
def job_problems(jobs: list[dict[str, Any]], phrases: list[PhraseRule]) -> list[Problem]:
    """One Problem per phrase rule found in the jobs' activities and requirements; the score is how many jobs
    say it, the ref is the first such job (smallest id). The title is the rule's label, never the job's own
    text."""
    out = []
    ordered = sorted(jobs, key=lambda j: int(j.get("id") or 0))
    for rule in (p for p in phrases if "job" in p.sources):
        hits = [
            j for j in ordered if rule.matches(f"{j.get('atividades') or ''}\n{j.get('requisitos') or ''}")
        ]
        if hits:
            out.append(
                Problem("job", str(hits[0].get("url") or ""), rule.label, rule.kind, len(hits), rule.tags)
            )
    return sorted(out, key=lambda p: (-p.score, p.title))


def profile_problems(structured: object, phrases: list[PhraseRule]) -> list[Problem]:
    """From the structured profile: `trabalho_manual` (optional list of what the person still does by hand)
    and the achievements' text, matched by the phrase rules. A manual-work entry no rule matches is a Problem
    of its own."""
    raw = structured if isinstance(structured, dict) else {}
    manual = [m.strip() for m in raw.get("trabalho_manual") or [] if isinstance(m, str) and m.strip()]
    texts: list[tuple[str, str]] = [
        (f"perfil_estruturado/trabalho_manual/{i}", m) for i, m in enumerate(manual)
    ]
    for e, exp in enumerate(prof.normalize(structured)["experiencias"]):
        for a, ach in enumerate(exp["conquistas"]):
            texts.append((f"perfil_estruturado/experiencias/{e}/conquistas/{a}", prof.achievement_text(ach)))
    rules = [p for p in phrases if "profile" in p.sources]
    out = []
    for rule in rules:
        hits = [ref for ref, text in texts if rule.matches(text)]
        if hits:
            out.append(Problem("profile", hits[0], rule.label, rule.kind, len(hits), rule.tags))
    for i, m in enumerate(manual):
        if not any(r.matches(m) for r in rules):
            out.append(
                Problem("profile", f"perfil_estruturado/trabalho_manual/{i}", m[:160], "manual_work", 1)
            )
    return sorted(out, key=lambda p: (-p.score, p.ref))


# ---------------------------------------------------------------- repositories (decision open)
class ProblemSource(Protocol):
    def problems(self, tag: str, today: date) -> list[Problem]: ...


class RepoSource:
    """The person's repositories (repeated code, manual steps). Off: how read access is granted is still open
    (docs/content-direction.md). post_settings.repo_problems_enabled only logs that it is not available
    yet."""

    def __init__(self, enabled: bool = False) -> None:
        self.enabled = enabled

    def problems(self, tag: str, today: date) -> list[Problem]:
        if self.enabled:
            log.warning("repositories: no read access configured yet; no problems from repositories")
        return []
