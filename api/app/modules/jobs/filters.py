"""The job list's filters, order and counts, over jobs that already carry their labels (``Labeler``)."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from typing import Any, Literal

from .listing import ListingRules, plain
from .search import Matcher

Job = Mapping[str, Any]
Sort = Literal["recent", "oldest", "company", "title", "benefits", "salary"]

ACTIVE = "active"  # every status but the ones in job_list_settings.inactive_statuses
PUBLISHED = "published"
COMPANY = "company"


@dataclass(frozen=True)
class Facet:
    label: str  # the job's label it filters by
    every: bool = False  # the job must have all of the marked options, not any of them


FACETS: Mapping[str, Facet] = {
    "track": Facet("track"),
    "stack": Facet("stack", every=True),
    "level": Facet("levels"),
    "work_mode": Facet("work_mode"),
    "salary_band": Facet("salary_band"),
    "contract": Facet("contracts"),
    "benefit": Facet("benefits", every=True),
    COMPANY: Facet("company"),
    "platform": Facet("platform"),
}

# "Python" and "python" are one option; the same few hundred names repeat over every job
fold = lru_cache(maxsize=8192)(plain)


def _values(job: Job, facet: Facet) -> list[str]:
    value = job[facet.label]
    return [value] if isinstance(value, str) else value


@dataclass(frozen=True)
class JobFilters:
    status: str = ACTIVE
    chosen: Mapping[str, Sequence[str]] = field(default_factory=dict)  # facet -> marked options
    hide_companies: bool = False  # the marked companies are the ones to leave out
    published: int | None = None  # collected in the last N days
    text: Matcher | None = None


@dataclass
class Selection:
    """The jobs that pass every filter, and how many jobs each option would show with the other filters
    as they are."""

    jobs: list[Job]
    counts: dict[str, Counter[str]]  # facet -> folded option -> jobs ("published": days, 0 for any date)


def _collected(job: Job) -> datetime:
    at = datetime.fromisoformat(job["coletada_em"])
    return at if at.tzinfo else at.replace(tzinfo=UTC)


def select(jobs: Iterable[Job], f: JobFilters, rules: ListingRules, now: datetime) -> Selection:
    """One pass: a job that fails no filter is in the list and counts everywhere; one that fails a single
    filter counts only among that filter's options; the others count nowhere."""
    wanted = {name: {fold(v) for v in f.chosen.get(name, ())} for name in FACETS}
    out = Selection([], {name: Counter() for name in (*FACETS, PUBLISHED)})
    for job in jobs:
        inactive = job["status"] in rules.inactive_statuses
        if (inactive if f.status == ACTIVE else job["status"] != f.status) or (f.text and not f.text(job)):
            continue
        has = {name: {fold(v) for v in _values(job, facet)} for name, facet in FACETS.items()}
        age = now - _collected(job)
        failed = [
            name
            for name, facet in FACETS.items()
            if wanted[name]
            and (wanted[name] <= has[name] if facet.every else bool(wanted[name] & has[name]))
            == (name == COMPANY and f.hide_companies)
        ]
        if f.published and age > timedelta(days=f.published):
            failed.append(PUBLISHED)
        if not failed:
            out.jobs.append(job)
        for name in out.counts if not failed else failed if len(failed) == 1 else ():
            if name == PUBLISHED:
                out.counts[name].update(d for d in ("0", *_within(rules.published_days, age)))
            else:
                out.counts[name].update(has[name])
    return out


def _within(windows: Sequence[int], age: timedelta) -> list[str]:
    return [str(days) for days in windows if age <= timedelta(days=days)]


def sort_jobs(jobs: Sequence[Job], order: Sort, rules: ListingRules) -> list[Job]:
    """Ties keep the most recent first (then the highest id)."""
    recent = sorted(jobs, key=lambda j: (j["coletada_em"], j["id"]), reverse=True)
    if order == "oldest":
        return recent[::-1]
    if order == "company":
        return sorted(recent, key=lambda j: plain(j["empresa"]))
    if order == "title":
        return sorted(recent, key=lambda j: plain(j["titulo"]))
    if order == "benefits":
        return sorted(recent, key=lambda j: -len(j["benefits"]))
    if order == "salary":
        return sorted(recent, key=lambda j: (j["salario"] or rules.not_informed) == rules.not_informed)
    return recent


def names_in(jobs: Iterable[Job], facet: str) -> list[str]:
    """The options the jobs themselves give (companies, technologies, platforms), most common first; names
    that differ only in accents or case are one, written as first seen."""
    names: dict[str, str] = {}
    count: Counter[str] = Counter()
    for job in jobs:
        for key, name in {fold(v): v for v in _values(job, FACETS[facet])}.items():
            names.setdefault(key, name)
            count[key] += 1
    return [names[k] for k in sorted(names, key=lambda k: (-count[k], k))]
