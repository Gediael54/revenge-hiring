"""Reliable daily collection (docs/plan.md, step 12; issues #19, #20 and #21).

- Window (#20): each source keeps only the jobs published since its last successful run (minus an overlap), or
  since `window_fallback_days` when it never ran, never older than `window_max_days`. A job without a
  publication date counts from the first time the robot saw it (table job_sightings); the first read of a
  source that is new to the robot is its backlog: recorded as seen, never kept.
- Alerts (#19): a source that came back with fewer than `min_jobs_per_source` jobs and no error raises an
  alert: a GitHub Actions annotation, a section of the run summary and a row in source_runs (career pages also
  show it on the "Sites de carreira" screen).
- Sample check (#21): a few sites per run are read again on their own; a deterministic sample of the jobs they
  show that some profile would search for must have arrived (collected in this run or already stored).

The thresholds live in the table collection_settings; the defaults of Settings mirror its seed and only serve
runs without the database (--dry-run, --collect-only). Everything here is pure except the functions that take
`store` or `read`.
"""

from __future__ import annotations

import hashlib
import logging
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field, fields, replace
from datetime import UTC, date, datetime, time, timedelta
from typing import Any, Protocol

from .sources.job_ad import JobAd

Row = dict[str, Any]

log = logging.getLogger(__name__)

SOURCE = "_source"  # key in JobAd.extra: the source family, or "carreiras:<url>" for a career page
PAGE_PREFIX = "carreiras:"


@dataclass(frozen=True)
class Settings:
    window_fallback_days: int = 1
    window_max_days: int = 7
    window_overlap_hours: int = 2
    history_days: int = 30
    min_jobs_per_source: int = 1
    sample_sites_per_run: int = 3
    sample_jobs_per_site: int = 5
    sample_min_coverage_pct: int = 80

    @classmethod
    def from_rows(cls, rows: Iterable[Row]) -> Settings:
        """Rows of collection_settings {key, value}: unknown keys ignored, missing ones by default."""
        names = {f.name for f in fields(cls)}
        return cls(**{r["key"]: int(r["value"]) for r in rows if r["key"] in names})


@dataclass
class SourceResult:
    label: str
    found: int = 0
    error: str | None = None
    alert_on_zero: bool = True  # False for a family whose parts (career pages) are alerted one by one


# ---------------- sources ----------------


def configured(cfg: Row, family: str, profiles: int) -> bool:
    """Whether the family has anything to read: a disabled family returning nothing is not an alert."""
    checks: dict[str, Callable[[], object]] = {
        "linkedin": lambda: (cfg.get("linkedin") or {}).get("termos"),
        "gupy": lambda: (cfg.get("gupy") or {}).get("termos") or (cfg.get("gupy") or {}).get("empresas"),
        "solides": lambda: (cfg.get("solides") or {}).get("termos"),
        "carreiras": lambda: cfg.get("paginas_carreira"),
        "web": lambda: profiles and (cfg.get("busca_web") or {}).get("habilitada", True),
    }
    return bool(checks.get(family, lambda: cfg.get(family))())


def page_key(page: Row) -> str:
    return f"{PAGE_PREFIX}{page['url']}"


def page_of(v: JobAd, pages: list[Row]) -> Row | None:
    """The configured page a job read by Claude came from: by the company in "Página de Carreiras - X"."""
    name = v.source.rsplit(" - ", 1)[-1].casefold().strip()
    if not name:
        return None
    for p in pages:
        company = p.get("empresa", "").casefold().strip()
        if company and (company == name or company in name or name in company):
            return p
    return None


def page_results(pages: list[Row], jobs: list[JobAd], errors: Mapping[str, str]) -> dict[str, SourceResult]:
    """One result per career page; tags each job with its page (jobs of no known page keep the family)."""
    results = {
        page_key(p): SourceResult(
            f"Página de carreira {p.get('empresa') or p['url']}", error=errors.get(p["url"])
        )
        for p in pages
    }
    for v in jobs:
        p = page_of(v, pages)
        if p is not None:
            v.extra[SOURCE] = page_key(p)
            results[page_key(p)].found += 1
    return results


def source_of(v: JobAd) -> str:
    return str(v.extra.get(SOURCE, ""))


def family_of_key(key: str) -> str:
    return "carreiras" if key.startswith(PAGE_PREFIX) else key


# ---------------- window (#20) ----------------


def _aware(d: datetime) -> datetime:
    return d if d.tzinfo else d.replace(tzinfo=UTC)


def _published(d: datetime) -> datetime:
    """A date without a time (midnight: LinkedIn, Amazon) counts until the end of that day."""
    d = _aware(d)
    return (
        d + timedelta(days=1) - timedelta(microseconds=1) if d.timetz().replace(tzinfo=None) == time(0) else d
    )


def _history_time(row: Row) -> datetime:
    return _aware(datetime.fromisoformat(row["run_started_at"]))


def last_success(history: list[Row]) -> dict[str, datetime]:
    """Start of the last run in which each source answered without error and without an alert."""
    out: dict[str, datetime] = {}
    for r in history:
        if r.get("error") or r.get("alert"):
            continue
        t = _history_time(r)
        if r["source"] not in out or t > out[r["source"]]:
            out[r["source"]] = t
    return out


def known_sources(history: list[Row]) -> set[str]:
    return {r["source"] for r in history}


def source_since(now: datetime, last: datetime | None, s: Settings) -> datetime:
    if last is None:
        return now - timedelta(days=s.window_fallback_days)
    return max(now - timedelta(days=s.window_max_days), last - timedelta(hours=s.window_overlap_hours))


@dataclass(frozen=True)
class Window:
    default_since: datetime
    since_by_source: Mapping[str, datetime] = field(default_factory=Row)
    undated_keep: frozenset[str] | None = (
        None  # None: jobs without a date pass (no sightings to compare with)
    )

    def since(self, v: JobAd) -> datetime:
        return self.since_by_source.get(source_of(v), self.default_since)

    def allows(self, v: JobAd) -> bool:
        if v.published_at:
            return _published(v.published_at) >= self.since(v)
        return self.undated_keep is None or v.url_key in self.undated_keep

    @property
    def earliest(self) -> datetime:
        return min([self.default_since, *self.since_by_source.values()])


def plan_window(now: datetime, history: list[Row], sources: Iterable[str], s: Settings) -> Window:
    last = last_success(history)
    return Window(
        default_since=now - timedelta(days=s.window_fallback_days),
        since_by_source={k: source_since(now, last.get(k), s) for k in sources},
    )


def sighting_rows(jobs: list[JobAd], known: set[str]) -> list[Row]:
    """job_sightings rows for the jobs without a date; backlog = the source was never read before."""
    rows: dict[str, Row] = {}
    for v in jobs:
        if v.published_at or not v.url:
            continue
        src = source_of(v)
        rows.setdefault(v.url_key, {"chave_url": v.url_key, "source": src, "backlog": src not in known})
    return list(rows.values())


def undated_keep(
    window: Window, jobs: list[JobAd], recent: Mapping[str, datetime], inserted: Mapping[str, bool]
) -> frozenset[str]:
    """Jobs without a date that are new: first seen now (not backlog) or inside the source's window.

    recent: {chave_url: first_seen_at} of non-backlog sightings since the window's earliest start.
    inserted: {chave_url: backlog} of the sightings this run recorded for the first time."""
    keep = set()
    for v in jobs:
        if v.published_at or not v.url:
            continue
        k = v.url_key
        if k in inserted:
            if not inserted[k]:
                keep.add(k)
        elif k in recent and _aware(recent[k]) >= window.since(v):
            keep.add(k)
    return frozenset(keep)


class SightingStore(Protocol):
    """What the window needs from the database."""

    def source_history(self, since: datetime) -> list[Row]:
        """Rows of source_runs since then: one per source per run."""

    def recent_sightings(self, since: datetime) -> dict[str, datetime]:
        """{chave_url: first_seen_at} of the jobs without a date first seen since then (backlog left out)."""

    def record_sightings(self, rows: list[Row]) -> dict[str, bool]:
        """Records first sightings; {chave_url: backlog} of the new rows only."""


def daily_window(
    store: SightingStore, jobs: list[JobAd], sources: Iterable[str], now: datetime, s: Settings
) -> tuple[Window, list[Row]]:
    """The run's window from the sources' history, with the undated jobs resolved against job_sightings."""
    history = store.source_history(now - timedelta(days=s.history_days))
    window = plan_window(now, history, sources, s)
    rows = sighting_rows(jobs, known_sources(history))
    if not rows:
        return replace(window, undated_keep=frozenset()), history
    recent = store.recent_sightings(window.earliest)
    inserted = store.record_sightings(rows)
    keep = undated_keep(window, jobs, recent, inserted)
    log.info("jobs without a date: %d seen, %d new kept", len(rows), len(keep))
    return replace(window, undated_keep=keep), history


# ---------------- alerts (#19) ----------------


def _last_with_jobs(history: list[Row], key: str) -> Row | None:
    rows = [r for r in history if r["source"] == key and (r.get("found") or 0) > 0]
    return max(rows, key=_history_time, default=None)


def source_alerts(results: Mapping[str, SourceResult], history: list[Row], s: Settings) -> dict[str, str]:
    """{source: alert} for the sources that came back with too few jobs and no error."""
    alerts = {}
    for key, r in sorted(results.items()):
        if r.error or not r.alert_on_zero or r.found >= s.min_jobs_per_source:
            continue
        msg = f"{r.label}: {r.found} vagas sem erro"
        before = _last_with_jobs(history, key)
        if before:
            msg += f" (em {_history_time(before):%d/%m} vieram {before['found']})"
        alerts[key] = msg
    return alerts


def run_rows(started_at: str, results: Mapping[str, SourceResult], alerts: Mapping[str, str]) -> list[Row]:
    return [
        {
            "run_started_at": started_at,
            "source": k,
            "label": r.label,
            "found": r.found,
            "error": r.error,
            "alert": alerts.get(k),
        }
        for k, r in sorted(results.items())
    ]


def page_status_rows(
    pages: list[Row], results: Mapping[str, SourceResult], alerts: Mapping[str, str], checked_at: str
) -> list[Row]:
    """The status of each career page read in this run, as the "Sites de carreira" screen shows it."""
    out = []
    for p in pages:
        r = results.get(page_key(p))
        if r is None:
            continue
        error = r.error or ("nenhuma vaga lida pelo Claude nesta execução" if page_key(p) in alerts else None)
        out.append(
            {"url": p["url"], "last_checked_at": checked_at, "last_found_count": r.found, "last_error": error}
        )
    return out


def annotation(message: str, title: str = "Coleta de vagas") -> str:
    """A GitHub Actions warning annotation (shown on the run's page)."""
    esc = message.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    return f"::warning title={title}::{esc}"


def alerts_markdown(lines: list[str]) -> str:
    if not lines:
        return ""
    return "\n### Alertas da coleta\n\n" + "\n".join(f"- {line}" for line in lines) + "\n"


# ---------------- sample check (#21) ----------------


@dataclass(frozen=True)
class SampleResult:
    site_url: str
    label: str
    sampled: tuple[str, ...] = ()
    missing: tuple[str, ...] = ()
    error: str | None = None

    @property
    def coverage_pct(self) -> int:
        if not self.sampled:
            return 100
        return round(100 * (len(self.sampled) - len(self.missing)) / len(self.sampled))

    def row(self, checked_at: str) -> Row:
        return {
            "checked_at": checked_at,
            "site_url": self.site_url,
            "label": self.label,
            "sampled": len(self.sampled),
            "found": len(self.sampled) - len(self.missing),
            "missing": list(self.missing),
            "error": self.error,
        }


def _rank(key: str) -> str:
    return hashlib.sha1(key.encode(), usedforsecurity=False).hexdigest()


def pick_sites(sites: list[Row], n: int, day: date) -> list[Row]:
    """n sites, rotating by day so every site gets its turn; same day, same sites."""
    ordered = sorted(sites, key=lambda x: x["url"])
    if not ordered or n <= 0:
        return []
    start = (day.toordinal() * n) % len(ordered)
    return [ordered[(start + i) % len(ordered)] for i in range(min(n, len(ordered)))]


def pick_jobs(shown: list[JobAd], n: int, eligible: Callable[[JobAd], bool]) -> list[JobAd]:
    """n jobs the robot should have: eligible ones, in a fixed order given by a hash of their link."""
    by_key = {v.url_key: v for v in shown if v.url and eligible(v)}
    return [by_key[k] for k in sorted(by_key, key=_rank)[:n]]


def compare(
    site: Row,
    shown: list[JobAd],
    arrived: tuple[set[str], set[str]],
    n: int,
    eligible: Callable[[JobAd], bool],
) -> SampleResult:
    """arrived = (link keys, company|title keys) of the jobs collected in this run or already stored."""
    sample = pick_jobs(shown, n, eligible)
    missing = tuple(v.url for v in sample if v.url_key not in arrived[0] and v.title_key not in arrived[1])
    return SampleResult(site["url"], site.get("company", ""), tuple(v.url for v in sample), missing)


def sample_check(  # noqa: PLR0913, PLR0917 - what to read, what arrived, what counts, and the day
    sites: list[Row],
    read: Callable[[Row], list[JobAd]],
    arrived: tuple[set[str], set[str]],
    eligible: Callable[[JobAd], bool],
    s: Settings,
    day: date,
) -> list[SampleResult]:
    """Reads the day's sites again (network in the real run: `read` is health.list_jobs) and compares."""
    out = []
    for site in pick_sites(sites, s.sample_sites_per_run, day):
        try:
            shown = read(site)
        except Exception as e:  # one broken site must not stop the check of the others
            log.exception("sample check of %s failed", site["url"])
            out.append(SampleResult(site["url"], site.get("company", ""), error=str(e)[:300]))
            continue
        out.append(compare(site, shown, arrived, s.sample_jobs_per_site, eligible))
    return out


def sample_alerts(results: list[SampleResult], s: Settings) -> list[str]:
    out = []
    for r in results:
        if r.error or r.coverage_pct >= s.sample_min_coverage_pct:
            continue
        out.append(
            f"Conferência por amostra em {r.label or r.site_url}: {len(r.sampled) - len(r.missing)} de "
            f"{len(r.sampled)} vagas chegaram ({r.coverage_pct}%); faltaram {', '.join(r.missing)}"
        )
    return out
