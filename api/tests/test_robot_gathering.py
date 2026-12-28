"""Reading the sources (app.robot.gathering), with every source replaced."""

from collections.abc import Callable
from types import ModuleType
from typing import Any

import pytest

from app.modules.collection import JobAd, daily
from app.modules.collection.sources import ats, companies, gupy, inhire, linkedin, solides, web_search
from app.robot.gathering import COMPLETED, SOURCES, Report, collect, complete_descriptions
from tests.robot_samples import ad, profile

Arguments = dict[str, tuple[Any, ...]]


@pytest.fixture
def sources(monkeypatch: pytest.MonkeyPatch) -> Arguments:
    """Every source brings one job with the source's name; the arguments it received are noted."""
    received: Arguments = {}

    def source(name: str) -> Callable[..., list[JobAd]]:
        def read(*args: object, **_options: object) -> list[JobAd]:
            received[name] = args
            return [ad(name, url=f"https://{name}/0")]

        return read

    def replace(module: ModuleType, **names: str) -> None:
        for function, name in names.items():
            monkeypatch.setattr(module, function, source(name))

    replace(linkedin, collect="linkedin")
    replace(inhire, collect="inhire")
    replace(solides, collect="solides")
    replace(gupy, collect="gupy", collect_companies="gupy_companies")
    boards = ("greenhouse", "lever", "ashby", "smartrecruiters", "workable", "recruitee", "workday")
    replace(ats, **{n: n for n in boards})
    replace(companies, **{n: n for n in ("eightfold", "amazon", "capgemini", "ibm")})
    replace(web_search, career_pages="carreiras", open_search="web")
    return received


def test_every_source_with_its_configuration(sources: Arguments) -> None:
    cfg = {
        "linkedin": {"termos": ["a"]},
        "gupy": {"termos": ["b"], "empresas": ["acme"]},
        "greenhouse": ["nubank"],
        "workday": [{"empresa": "x"}],
        "eightfold": [{"empresa": "ml"}],
        "termos_portais": ["dados"],
        "amazon": True,
        "capgemini": True,
        "ibm": True,
        "paginas_carreira": [{"url": "u"}],
        "busca_web": {"sites": []},
    }
    jobs = collect(cfg, None, [profile("p1", "Ana"), profile("p2", "Bia", cargos="Backend")])
    assert {job.title for job in jobs} == {*SOURCES, "gupy_companies"}
    assert sum(job.title == "web" for job in jobs) == 2  # one web search per profile
    assert sources["linkedin"] == ({"termos": ["a"]},)
    assert sources["gupy_companies"] == (["acme"],)
    assert sources["greenhouse"] == (["nubank"],) and sources["lever"] == ([],)
    assert sources["workday"] == ([{"empresa": "x"}], ["data"])  # Workday's default terms
    assert sources["eightfold"] == ([{"empresa": "ml"}], ["dados"]) and sources["amazon"] == (["dados"],)
    assert sources["carreiras"] == ([{"url": "u"}],)
    assert sources["web"][0] == {"sites": []} and sources["web"][1]["cargos"] == "Backend"


def test_only_the_chosen_sources_and_the_portals_turned_on(sources: Arguments) -> None:
    jobs = collect({}, {"gupy", "amazon", "capgemini", "ibm", "eightfold"}, [])
    assert {job.title for job in jobs} == {"gupy", "gupy_companies", "eightfold"} == set(sources)
    assert sources["eightfold"] == ([], ["python"])
    assert collect({}, {"linkdin"}, []) == []
    report: Report = {}
    collect({"greenhouse": ["acme"]}, {"greenhouse"}, [], report)
    assert list(report) == ["greenhouse"]


@pytest.mark.usefixtures("sources")
def test_the_report_has_each_configured_source_and_career_page(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def pages(_pages: object, errors: dict[str, str]) -> list[JobAd]:
        errors["https://sap"] = "tempo esgotado"
        return [
            ad("Eng EY", url="https://ey/1", source="Página de Carreiras - EY"),
            ad("Eng ?", url="https://x/1", source="Página de Carreiras - Outra"),
        ]

    def broken(*_args: object) -> list[JobAd]:
        raise ConnectionError

    monkeypatch.setattr(web_search, "career_pages", pages)
    monkeypatch.setattr(ats, "lever", broken)
    cfg = {
        "greenhouse": ["acme"],
        "lever": ["x"],
        "paginas_carreira": [
            {"empresa": "EY", "url": "https://ey"},
            {"empresa": "SAP", "url": "https://sap"},
        ],
    }
    report: Report = {}
    jobs = collect(cfg, {"greenhouse", "lever", "ashby", "carreiras"}, [], report)
    assert {k: (r.found, r.error, r.alert_on_zero) for k, r in report.items()} == {
        "greenhouse": (1, None, True),
        "lever": (0, "ConnectionError", True),
        "carreiras": (2, None, False),  # the pages are alerted one by one
        "carreiras:https://ey": (1, None, True),
        "carreiras:https://sap": (0, "tempo esgotado", True),
    }  # ashby has nothing configured: no row, no alert
    assert sorted(daily.source_of(job) for job in jobs) == [
        "ashby",
        "carreiras",
        "carreiras:https://ey",
        "greenhouse",
    ]
    assert "source lever failed" in caplog.text


@pytest.mark.usefixtures("sources")
def test_a_crash_of_the_career_pages_has_no_page_rows(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(_pages: object, errors: dict[str, str]) -> list[JobAd]:
        raise RuntimeError(f"claude is not installed{errors or ''}")

    monkeypatch.setattr(web_search, "career_pages", broken)
    report: Report = {}
    cfg = {"paginas_carreira": [{"empresa": "EY", "url": "https://ey"}]}
    collect(cfg, {"carreiras"}, [], report)
    assert list(report) == ["carreiras"] and report["carreiras"].error == "claude is not installed"


def test_each_source_completes_its_jobs_and_an_error_is_only_logged(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    done: list[str] = []

    def note(name: str) -> Callable[..., None]:
        return lambda _job, *cfg: done.append(f"{name} {cfg}" if cfg else name)

    def broken(_job: JobAd) -> None:
        raise ValueError("the portal changed")

    monkeypatch.setattr(linkedin, "complete", note("linkedin"))
    monkeypatch.setattr(ats, "complete_smartrecruiters", note("smartrecruiters"))
    monkeypatch.setattr(ats, "complete_workday", note("workday"))
    monkeypatch.setattr(inhire, "complete", note("inhire"))
    monkeypatch.setattr(companies, "complete_eightfold", broken)
    jobs = [
        ad(source="LinkedIn Vagas"),
        ad(source="LinkedIn Vagas", description="already here"),  # not read again
        ad(source="SmartRecruiters (x)"),
        ad(source="Workday (x)"),
        ad(source="InHire (x)"),
        ad(source="Portal Microsoft", eightfold=("h", "d", 1)),
        ad(source="Gupy"),
    ]
    complete_descriptions(jobs, {"linkedin": {"pause": 0}})
    assert sorted(done) == ["inhire", "linkedin ({'pause': 0},)", "smartrecruiters", "workday"]
    assert all(job.extra[COMPLETED] for job in jobs) and "could not read the description" in caplog.text
    done.clear()
    complete_descriptions(jobs, {})  # already completed
    assert done == []
