"""Source health check (src/vagas/health.py): each system is read through its collector, pages only opened."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from vagas import health
from vagas.catalogo_sites import PAGINA


@pytest.fixture
def collectors(monkeypatch):
    """Every collector replaced by a fake that records its arguments and returns one job per call."""
    calls: list[tuple] = []

    def fake(name):
        def collect(*args):
            calls.append((name, *args))
            return ["job"]
        return collect

    for name in ("greenhouse", "lever", "ashby", "smartrecruiters", "workable", "recruitee", "workday"):
        monkeypatch.setattr(health.ats, name, fake(name))
    monkeypatch.setattr(health.inhire, "coletar", fake("inhire"))
    monkeypatch.setattr(health.gupy, "coletar_empresas", fake("gupy"))
    for name in ("eightfold", "amazon", "capgemini", "ibm"):
        monkeypatch.setattr(health.corporativos, name, fake(name))
    return calls


@pytest.mark.parametrize("system,url,call", [
    ("Greenhouse", "https://boards.greenhouse.io/nubank/jobs", ("greenhouse", ["nubank"])),
    ("Lever", "https://jobs.lever.co/acme", ("lever", ["acme"])),
    ("Ashby", "https://jobs.ashbyhq.com/acme", ("ashby", ["acme"])),
    ("SmartRecruiters", "https://careers.smartrecruiters.com/Acme", ("smartrecruiters", ["Acme"])),
    ("Workable", "https://apply.workable.com/acme/", ("workable", ["acme"])),
    ("Recruitee", "https://acme.recruitee.com/", ("recruitee", ["acme"])),
    ("InHire", "https://acme.inhire.app/vagas", ("inhire", ["acme"])),
    ("Gupy", "https://acme.gupy.io/", ("gupy", ["acme"])),
    ("Portal próprio", "https://www.amazon.jobs/pt", ("amazon", ["software"])),
    ("Portal próprio", "https://www.capgemini.com/br-pt/carreiras", ("capgemini",)),
    ("Portal próprio", "https://www.ibm.com/careers", ("ibm",)),
])
def test_count_jobs_reads_each_system_through_its_collector(collectors, system, url, call):
    assert health.count_jobs({"url": url, "sistema": system}, {}) == 1
    assert collectors == [call]


def test_count_jobs_token_missing_from_the_path_is_empty(collectors):
    health.count_jobs({"url": "https://boards.greenhouse.io", "sistema": "Greenhouse"}, {})
    assert collectors == [("greenhouse", [""])]


def test_workday_uses_the_configured_host_and_first_term(collectors):
    cfg = {"workday": [{"host": "acme.wd1.myworkdayjobs.com"}, {"host": "other"}], "workday_termos": ["dados", "x"]}
    site = {"url": "https://acme.wd1.myworkdayjobs.com/careers", "sistema": "Workday"}
    assert health.count_jobs(site, cfg) == 1
    assert collectors == [("workday", [{"host": "acme.wd1.myworkdayjobs.com"}], ["dados"])]
    assert health.count_jobs({"url": "https://unknown.myworkdayjobs.com", "sistema": "Workday"}, cfg) == 0
    assert len(collectors) == 1


def test_workday_default_term_is_data(collectors):
    site = {"url": "https://acme.wd1.myworkdayjobs.com/careers", "sistema": "Workday"}
    health.count_jobs(site, {"workday": [{"host": "acme.wd1"}]})
    assert collectors[0][2] == ["data"]


def test_eightfold_portals_match_the_configured_host(collectors):
    cfg = {"eightfold": [{"host": "careers.microsoft.com"}, {"host": "x.eightfold.ai"}]}
    assert health.count_jobs({"url": "https://careers.microsoft.com/v2", "sistema": "Portal próprio"}, cfg) == 1
    assert collectors == [("eightfold", [{"host": "careers.microsoft.com"}], ["python"])]
    health.count_jobs({"url": "https://y.eightfold.ai/careers", "sistema": "Portal próprio"}, {})
    assert collectors[-1] == ("eightfold", [], ["python"])


def test_unknown_own_portal_counts_zero_and_unknown_system_raises(collectors):
    assert health.count_jobs({"url": "https://acme.com/careers", "sistema": "Portal próprio"}, {}) == 0
    with pytest.raises(ValueError, match="unknown system Taleo"):
        health.count_jobs({"url": "https://x", "sistema": "Taleo"}, {})
    assert collectors == []


@pytest.mark.parametrize("response,expected", [
    (None, (None, "a página não abriu")),
    (SimpleNamespace(text="<h1>Sobre nós</h1><p>Somos uma empresa</p>"), (None, "a página abriu, mas não mostra sinais de vagas")),
    (SimpleNamespace(text="<a href='/x'>Trabalhe conosco</a>"), (None, None)),
    (SimpleNamespace(text="<p>Open positions</p>"), (None, None)),
])
def test_check_page_only_opens_the_page_and_looks_for_job_signs(monkeypatch, response, expected):
    seen = []
    monkeypatch.setattr(health, "pedir", lambda method, url, **kw: seen.append((method, url, kw)) or response)
    assert health.check_page("https://acme.com/carreiras") == expected
    assert seen == [("GET", "https://acme.com/carreiras", {"tentativas": 2, "espera_base": 2})]


def test_check_all_records_count_empty_error_and_pages(monkeypatch):
    base = [
        {"url": "https://ok", "sistema": "Lever"},
        {"url": "https://empty", "sistema": "Lever"},
        {"url": "https://broken", "sistema": "Lever"},
    ]
    monkeypatch.setattr(health, "sites_da_base", lambda cfg: base)

    def count(site, cfg):
        if site["url"] == "https://broken":
            raise RuntimeError("x" * 400)
        return 3 if site["url"] == "https://ok" else 0

    monkeypatch.setattr(health, "count_jobs", count)
    monkeypatch.setattr(health, "check_page", lambda url: (None, None if url.endswith("good") else "a página não abriu"))
    results = health.check_all({}, [{"url": "https://page/good"}, {"url": "https://page/bad"}], workers=2)

    by_url = {r["url"]: r for r in results}
    assert [r["url"] for r in results] == ["https://ok", "https://empty", "https://broken", "https://page/good", "https://page/bad"]
    assert (by_url["https://ok"]["last_found_count"], by_url["https://ok"]["last_error"]) == (3, None)
    assert (by_url["https://empty"]["last_found_count"], by_url["https://empty"]["last_error"]) == (0, "nenhuma vaga retornada pela fonte")
    assert by_url["https://broken"]["last_found_count"] is None and by_url["https://broken"]["last_error"] == "x" * 300
    assert by_url["https://page/good"]["last_error"] is None and by_url["https://page/bad"]["last_error"] == "a página não abriu"
    assert len({r["last_checked_at"] for r in results}) == 1


def test_check_all_without_extra_pages(monkeypatch):
    monkeypatch.setattr(health, "sites_da_base", lambda cfg: [{"url": "https://ok", "sistema": PAGINA}])
    monkeypatch.setattr(health, "check_page", lambda url: (None, None))
    assert [r["url"] for r in health.check_all({})] == ["https://ok"]


def test_save_patches_each_row_by_url():
    sent = []

    class Response:
        def raise_for_status(self):
            sent.append("checked")

    class Http:
        def patch(self, url, **kw):
            sent.append((url, kw))
            return Response()

    banco = SimpleNamespace(url="https://db/rest/v1", http=Http())
    row = {"url": "https://ok", "last_checked_at": "2026-12-16T00:00:00+00:00", "last_found_count": 3, "last_error": None, "extra": 1}
    health.save(banco, [row])
    assert sent == [
        ("https://db/rest/v1/sites_carreira", {
            "params": {"url": "eq.https://ok"},
            "json": {"last_checked_at": "2026-12-16T00:00:00+00:00", "last_found_count": 3, "last_error": None},
            "headers": {"Prefer": "return=minimal"},
            "timeout": 60,
        }),
        "checked",
    ]


@pytest.mark.parametrize("site,family", [
    ({"url": "https://jobs.lever.co/acme", "sistema": "Lever"}, "lever"),
    ({"url": "https://acme.gupy.io/", "sistema": "Gupy"}, "gupy"),
    ({"url": "https://careers.microsoft.com/v2", "sistema": "Portal próprio"}, "eightfold"),
    ({"url": "https://www.amazon.jobs/en", "sistema": "Portal próprio"}, "amazon"),
    ({"url": "https://www.ibm.com/careers", "sistema": "Portal próprio"}, "ibm"),
    ({"url": "https://acme.com/careers", "sistema": "Portal próprio"}, None),
    ({"url": "https://ey.com/careers", "sistema": PAGINA}, None),
])
def test_family_of_maps_a_site_to_the_daily_run_source(site, family):
    assert health.family_of(site) == family


def test_list_jobs_returns_the_jobs_themselves(collectors):
    assert health.list_jobs({"url": "https://jobs.lever.co/acme", "sistema": "Lever"}, {}) == ["job"]
