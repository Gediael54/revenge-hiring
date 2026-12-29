"""Reliable collection (app.modules.collection.daily): window, alerts and sample check, offline."""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from app.modules.collection import daily as c
from app.modules.collection.job_filter import JobFilter
from app.modules.collection.sources import ats
from app.modules.collection.sources.job_ad import JobAd
from tests.source_fakes import fake_get_json, job_ad

NOW = datetime(2026, 12, 17, 11, 0, tzinfo=UTC)
YESTERDAY_RUN = "2026-12-16T11:00:00+00:00"
S = c.Settings()
FIXTURES = Path(__file__).parent / "fixtures" / "sample_check"


def _job(
    url: str = "https://a.example/1",
    source: str | None = "greenhouse",
    published: datetime | None = None,
    name: str = "Greenhouse (Acme)",
) -> JobAd:
    """A job tagged with its source family; ``name`` is the source as the person reads it."""
    job = job_ad(url=url, source=name, published_at=published)
    if source is not None:
        job.extra[c.SOURCE] = source
    return job


class FakeDb:
    """In-memory source_runs and job_sightings, with the same semantics as the robot's store."""

    now = NOW

    def __init__(
        self, history: Iterable[c.Row] = (), sightings: Mapping[str, tuple[datetime, bool]] | None = None
    ) -> None:
        self.history = list(history)
        self.sightings = dict(sightings or {})  # chave_url -> (first_seen_at, backlog)
        self.calls: list[tuple[str, object]] = []

    def source_history(self, since: datetime) -> list[c.Row]:
        self.calls.append(("history", since))
        return [r for r in self.history if c._history_time(r) >= since]

    def recent_sightings(self, since: datetime) -> dict[str, datetime]:
        self.calls.append(("recent", since))
        return {k: t for k, (t, backlog) in self.sightings.items() if t >= since and not backlog}

    def record_sightings(self, rows: list[c.Row]) -> dict[str, bool]:
        self.calls.append(("record", len(rows)))
        new: dict[str, bool] = {}
        for r in rows:
            if r["chave_url"] not in self.sightings:
                self.sightings[r["chave_url"]] = (self.now, r["backlog"])
                new[r["chave_url"]] = r["backlog"]
        return new


# ---------------- settings and sources ----------------


def test_settings_come_from_the_rows_and_ignore_unknown_keys() -> None:
    s = c.Settings.from_rows([{"key": "window_max_days", "value": "3"}, {"key": "nope", "value": 1}])
    assert s.window_max_days == 3 and s.window_fallback_days == 1 and s.min_jobs_per_source == 1


@pytest.mark.parametrize(
    "cfg,family,profiles,expected",
    [
        ({"linkedin": {"termos": ["python"]}}, "linkedin", 1, True),
        ({"linkedin": {"termos": []}}, "linkedin", 1, False),
        ({"gupy": {"empresas": ["acme"]}}, "gupy", 1, True),
        ({}, "gupy", 1, False),
        ({"solides": {"termos": ["dados"]}}, "solides", 1, True),
        ({"paginas_carreira": [{"url": "u"}]}, "carreiras", 1, True),
        ({}, "web", 1, True),
        ({"busca_web": {"habilitada": False}}, "web", 1, False),
        ({}, "web", 0, False),
        ({"greenhouse": ["acme"]}, "greenhouse", 1, True),
        ({"recruitee": []}, "recruitee", 1, False),
        ({"amazon": False}, "amazon", 1, False),
    ],
)
def test_configured_only_families_with_something_to_read(
    cfg: dict[str, Any], family: str, profiles: int, expected: object
) -> None:
    assert c.configured(cfg, family, profiles) is expected


def test_career_page_results_tag_each_job_with_its_page() -> None:
    pages = [
        {"empresa": "EY", "url": "https://ey/jobs"},
        {"empresa": "Globant", "url": "https://globant"},
        {"empresa": "", "url": "https://blank"},
    ]
    ey = _job("https://ey/1", "carreiras", name="Página de Carreiras - EY")
    glob = _job("https://g/1", "carreiras", name="Página de Carreiras - Globant Brasil")
    lost = _job("https://x/1", "carreiras", name="Página de Carreiras - Outra")
    empty = _job("https://x/2", "carreiras", name="")
    results = c.page_results(pages, [ey, glob, lost, empty], {"https://blank": "tempo esgotado"})
    assert {k: (r.label, r.found, r.error) for k, r in results.items()} == {
        "carreiras:https://ey/jobs": ("Página de carreira EY", 1, None),
        "carreiras:https://globant": ("Página de carreira Globant", 1, None),
        "carreiras:https://blank": ("Página de carreira https://blank", 0, "tempo esgotado"),
    }
    assert [c.source_of(v) for v in (ey, glob, lost, empty)] == [
        "carreiras:https://ey/jobs",
        "carreiras:https://globant",
        "carreiras",
        "carreiras",
    ]
    assert c.family_of_key("carreiras:https://ey/jobs") == "carreiras" and c.family_of_key("lever") == "lever"


# ---------------- window (#20) ----------------


def test_last_success_skips_runs_with_an_error_or_an_alert() -> None:
    history: list[c.Row] = [
        {"source": "lever", "run_started_at": "2026-12-15T11:00:00Z"},
        {"source": "lever", "run_started_at": "2026-12-14T11:00:00Z"},
        {"source": "lever", "run_started_at": "2026-12-16T11:00:00Z", "error": "HTTP 500"},
        {"source": "ibm", "run_started_at": "2026-12-16T11:00:00Z", "alert": "IBM: 0 vagas sem erro"},
    ]
    assert c.last_success(history) == {"lever": datetime(2026, 12, 15, 11, tzinfo=UTC)}
    assert c.known_sources(history) == {"lever", "ibm"}


def test_source_since_falls_back_overlaps_and_is_capped() -> None:
    assert c.source_since(NOW, None, S) == NOW - timedelta(days=1)
    assert c.source_since(NOW, NOW - timedelta(days=1), S) == NOW - timedelta(days=1, hours=2)
    assert c.source_since(NOW, NOW - timedelta(days=30), S) == NOW - timedelta(days=7)


def test_window_by_publication_date_per_source() -> None:
    history = [{"source": "lever", "run_started_at": "2026-12-14T11:00:00Z"}]  # missed two days
    w = c.plan_window(NOW, history, ["lever", "greenhouse"], S)
    assert w.since_by_source == {
        "lever": datetime(2026, 12, 14, 9, tzinfo=UTC),
        "greenhouse": NOW - timedelta(days=1),
    }
    assert w.earliest == datetime(2026, 12, 14, 9, tzinfo=UTC)
    two_days_old = NOW - timedelta(days=2)
    assert w.allows(
        _job(source="lever", published=two_days_old)
    )  # lever's window reaches back to its last run
    assert not w.allows(_job(source="greenhouse", published=two_days_old))
    assert w.allows(
        _job(source="other", published=NOW - timedelta(hours=3))
    )  # unknown source: default window
    assert w.allows(
        _job(source=None, published=(NOW - timedelta(hours=20)).replace(tzinfo=None))
    )  # naive = UTC


def test_a_date_without_time_counts_for_the_whole_day() -> None:
    w = c.Window(default_since=datetime(2026, 12, 16, 9, tzinfo=UTC))
    assert w.allows(_job(published=datetime(2026, 12, 16)))  # LinkedIn/Amazon give only the day
    assert not w.allows(_job(published=datetime(2026, 12, 15)))
    assert not w.allows(_job(published=datetime(2026, 12, 16, 8, 59, tzinfo=UTC)))


def test_undated_jobs_pass_only_without_sightings() -> None:
    assert c.Window(default_since=NOW).allows(_job())
    w = c.Window(default_since=NOW, undated_keep=frozenset({"a.example/1"}))
    assert w.allows(_job("https://a.example/1")) and not w.allows(_job("https://a.example/2"))


def test_sighting_rows_only_for_undated_jobs_with_a_link_once_each() -> None:
    jobs = [
        _job("https://a/1", "ibm"),
        _job("https://a/1", "ibm"),
        _job("https://a/2", "newsite"),
        _job("https://a/3", "ibm", published=NOW),
        _job("", "ibm"),
    ]
    assert c.sighting_rows(jobs, {"ibm"}) == [
        {"chave_url": "a/1", "source": "ibm", "backlog": False},
        {"chave_url": "a/2", "source": "newsite", "backlog": True},
    ]


def test_undated_keep_rules() -> None:
    w = c.Window(default_since=NOW - timedelta(days=1))
    jobs = [
        _job("https://a/new"),
        _job("https://a/backlog"),
        _job("https://a/yesterday"),
        _job("https://a/old"),
        _job("https://a/unknown"),
        _job("https://a/dated", published=NOW),
        _job(""),
    ]
    recent = {"a/yesterday": NOW - timedelta(hours=20), "a/old": NOW - timedelta(days=3)}
    inserted = {"a/new": False, "a/backlog": True}
    assert c.undated_keep(w, jobs, recent, inserted) == {"a/new", "a/yesterday"}


def _daily(db: FakeDb, jobs: list[JobAd], sources: list[str], now: datetime) -> tuple[c.Window, list[c.Row]]:
    db.now = now
    return c.daily_window(db, jobs, sources, now, S)


def test_daily_run_with_a_dated_and_an_undated_source() -> None:
    """Day 1: Greenhouse (dated) and IBM (undated) are read for the first time. Day 2: only new ones stay."""
    db = FakeDb()
    day1 = NOW
    gh_new = _job("https://gh/1", published=day1 - timedelta(hours=5))
    gh_old = _job("https://gh/2", published=day1 - timedelta(days=14))  # first run on an empty base: not kept
    ibm_a = _job("https://ibm/a", "ibm", name="Portal IBM")
    window, history = _daily(db, [gh_new, gh_old, ibm_a], ["greenhouse", "ibm"], day1)
    assert history == []
    assert [window.allows(v) for v in (gh_new, gh_old, ibm_a)] == [True, False, False]  # IBM is new: backlog

    # the run ends well: source_runs gets one row per source
    db.history += c.run_rows(
        day1.isoformat(), {"greenhouse": c.SourceResult("greenhouse", 2), "ibm": c.SourceResult("ibm", 1)}, {}
    )
    day2 = day1 + timedelta(days=1)
    gh_today = _job("https://gh/3", published=day2 - timedelta(hours=1))
    ibm_b = _job("https://ibm/b", "ibm", name="Portal IBM")
    window, history = _daily(db, [gh_new, gh_old, gh_today, ibm_a, ibm_b], ["greenhouse", "ibm"], day2)
    assert len(history) == 2
    assert [window.allows(v) for v in (gh_new, gh_old, gh_today, ibm_a, ibm_b)] == [
        False,
        False,
        True,
        False,
        True,
    ]
    assert db.calls[-2:] == [("recent", day1 - timedelta(hours=2)), ("record", 2)]


def test_a_failed_day_does_not_lose_undated_jobs() -> None:
    db = FakeDb(
        history=[{"source": "ibm", "run_started_at": "2026-12-15T11:00:00Z"}],
        sightings={"ibm/b": (datetime(2026, 12, 16, 11, 5, tzinfo=UTC), False)},
    )
    ibm_b = _job("https://ibm/b", "ibm")  # first seen yesterday, but yesterday's run crashed after collecting
    window, _ = _daily(db, [ibm_b], ["ibm"], NOW)
    assert window.allows(ibm_b)


def test_daily_window_without_undated_jobs_touches_no_sightings() -> None:
    db = FakeDb()
    window, _ = _daily(db, [_job(published=NOW)], ["greenhouse"], NOW)
    assert window.undated_keep == frozenset() and [k for k, _ in db.calls] == ["history"]


# ---------------- alerts (#19) ----------------


def test_source_alerts_only_for_empty_sources_without_error() -> None:
    history = [
        {"source": "eightfold", "run_started_at": "2026-12-15T11:00:00Z", "found": 12},
        {"source": "eightfold", "run_started_at": "2026-12-16T11:00:00Z", "found": 0},
        {"source": "eightfold", "run_started_at": "2026-12-14T11:00:00Z", "found": 3},
    ]
    results = {
        "eightfold": c.SourceResult("eightfold", 0),
        "ashby": c.SourceResult("ashby", 0),
        "lever": c.SourceResult("lever", 0, error="HTTP 500"),
        "carreiras": c.SourceResult("carreiras", 0, alert_on_zero=False),
        "greenhouse": c.SourceResult("greenhouse", 40),
    }
    assert c.source_alerts(results, history, S) == {
        "ashby": "ashby: 0 vagas sem erro",
        "eightfold": "eightfold: 0 vagas sem erro (em 15/12 vieram 12)",
    }
    strict = c.Settings(min_jobs_per_source=50)
    assert "greenhouse" in c.source_alerts(results, [], strict)


def test_run_rows_and_page_status() -> None:
    results = {
        "lever": c.SourceResult("lever", 3),
        "carreiras:https://ey": c.SourceResult("Página de carreira EY"),
        "carreiras:https://sap": c.SourceResult("Página de carreira SAP", error="tempo esgotado"),
        "carreiras:https://fleury": c.SourceResult("Página de carreira Fleury", 4),
    }
    alerts = {"carreiras:https://ey": "Página de carreira EY: 0 vagas sem erro"}
    rows = c.run_rows(YESTERDAY_RUN, results, alerts)
    assert rows[-1] == {
        "run_started_at": YESTERDAY_RUN,
        "source": "lever",
        "label": "lever",
        "found": 3,
        "error": None,
        "alert": None,
    }
    assert rows[0]["alert"] == alerts["carreiras:https://ey"] and rows[1]["alert"] is None
    pages = [{"url": "https://ey"}, {"url": "https://sap"}, {"url": "https://fleury"}, {"url": "https://off"}]
    assert c.page_status_rows(pages, results, alerts, YESTERDAY_RUN) == [
        {
            "url": "https://ey",
            "last_checked_at": YESTERDAY_RUN,
            "last_found_count": 0,
            "last_error": "nenhuma vaga lida pelo Claude nesta execução",
        },
        {
            "url": "https://sap",
            "last_checked_at": YESTERDAY_RUN,
            "last_found_count": 0,
            "last_error": "tempo esgotado",
        },
        {
            "url": "https://fleury",
            "last_checked_at": YESTERDAY_RUN,
            "last_found_count": 4,
            "last_error": None,
        },
    ]


def test_annotation_and_summary() -> None:
    assert c.annotation("EY: 0 vagas\n100%") == "::warning title=Coleta de vagas::EY: 0 vagas%0A100%25"
    assert c.alerts_markdown([]) == ""
    assert c.alerts_markdown(["a", "b"]) == "\n### Alertas da coleta\n\n- a\n- b\n"


# ---------------- sample check (#21) ----------------


def _filter() -> JobFilter:
    cfg = {
        "incluir": "(dados|data engineer|backend)",
        "excluir": "(estagio)",
        "localizacao_ok": "(brasil|brazil)",
    }
    return JobFilter(cfg)


def _fixture_board(monkeypatch: pytest.MonkeyPatch) -> list[JobAd]:
    board = json.loads((FIXTURES / "greenhouse_acme.json").read_text(encoding="utf-8"))
    monkeypatch.setattr(
        ats,
        "get_json",
        fake_get_json({"https://boards-api.greenhouse.io/v1/boards/acme/jobs?content=true": board}),
    )
    return ats.greenhouse(["acme"])


def test_pick_sites_rotates_by_day() -> None:
    sites = [{"url": f"https://s/{i}"} for i in (3, 1, 2, 0)]
    assert c.pick_sites([], 3, date(2026, 12, 17)) == [] and c.pick_sites(sites, 0, date(2026, 12, 17)) == []
    day = date(2026, 12, 17)
    first = [s["url"] for s in c.pick_sites(sites, 2, day)]
    assert first == [s["url"] for s in c.pick_sites(list(reversed(sites)), 2, day)]  # same day, same sites
    nxt = [s["url"] for s in c.pick_sites(sites, 2, day + timedelta(days=1))]
    assert sorted(first + nxt) == [f"https://s/{i}" for i in range(4)]  # two days cover the four sites
    assert len(c.pick_sites(sites, 9, day)) == 4


def test_pick_jobs_is_a_fixed_sample_of_eligible_jobs(monkeypatch: pytest.MonkeyPatch) -> None:
    shown = _fixture_board(monkeypatch)
    accepts = _filter().accepts
    sample = c.pick_jobs(shown + shown[:1] + [_job("")], 3, accepts)
    urls = [v.url for v in sample]
    assert len(urls) == 3 and len(set(urls)) == 3
    assert not {
        "https://job-boards.greenhouse.io/acme/jobs/105",
        "https://job-boards.greenhouse.io/acme/jobs/106",
    } & set(urls)
    assert urls == [v.url for v in c.pick_jobs(list(reversed(shown)), 3, accepts)]  # order does not matter


def test_compare_finds_what_arrived_by_link_or_company_and_title(monkeypatch: pytest.MonkeyPatch) -> None:
    shown = _fixture_board(monkeypatch)
    by_url = {v.url: v for v in shown}
    arrived = (
        {by_url["https://job-boards.greenhouse.io/acme/jobs/101"].url_key},
        {by_url["https://job-boards.greenhouse.io/acme/jobs/102"].title_key},
    )
    r = c.compare(
        {"url": "https://job-boards.greenhouse.io/acme", "company": "Acme"},
        shown,
        arrived,
        10,
        _filter().accepts,
    )
    assert sorted(r.sampled) == [
        f"https://job-boards.greenhouse.io/acme/jobs/{i}" for i in (101, 102, 103, 104)
    ]
    # 102 and 106 have the same company and title: a title key covers both, as the robot's dedupe does
    assert sorted(r.missing) == [
        "https://job-boards.greenhouse.io/acme/jobs/103",
        "https://job-boards.greenhouse.io/acme/jobs/104",
    ]
    assert r.coverage_pct == 50
    assert r.row(YESTERDAY_RUN) == {
        "checked_at": YESTERDAY_RUN,
        "site_url": "https://job-boards.greenhouse.io/acme",
        "label": "Acme",
        "sampled": 4,
        "found": 2,
        "missing": list(r.missing),
        "error": None,
    }


def test_sample_check_reads_each_site_and_survives_a_broken_one(monkeypatch: pytest.MonkeyPatch) -> None:
    shown = _fixture_board(monkeypatch)
    sites = [{"url": "https://ok", "company": "Acme"}, {"url": "https://broken"}]

    def read(site: c.Row) -> list[JobAd]:
        if site["url"] == "https://broken":
            raise RuntimeError("HTTP 503")
        return shown

    arrived: tuple[set[str], set[str]] = ({v.url_key for v in shown}, set())
    results = c.sample_check(
        sites, read, arrived, _filter().accepts, c.Settings(sample_jobs_per_site=2), date(2026, 12, 17)
    )
    by_url = {r.site_url: r for r in results}
    assert by_url["https://broken"].error == "HTTP 503" and by_url["https://broken"].coverage_pct == 100
    assert len(by_url["https://ok"].sampled) == 2 and by_url["https://ok"].missing == ()


def test_sample_alerts_below_the_minimum_coverage() -> None:
    low = c.SampleResult("https://a", "Acme", ("u1", "u2", "u3", "u4"), ("u3", "u4"))
    ok = c.SampleResult("https://b", "", ("u1",), ())
    broken = c.SampleResult("https://c", "", error="HTTP 503")
    nameless = c.SampleResult("https://d", "", ("u1",), ("u1",))
    assert c.sample_alerts([low, ok, broken, nameless], S) == [
        "Conferência por amostra em Acme: 2 de 4 vagas chegaram (50%); faltaram u3, u4",
        "Conferência por amostra em https://d: 0 de 1 vagas chegaram (0%); faltaram u1",
    ]
