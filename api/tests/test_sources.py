"""The job sources over synthetic answers in the format of the real APIs (no network)."""

import json
import random
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
import requests

from app.modules.collection.sources import ats, companies, gupy, http, inhire, linkedin, solides
from app.modules.collection.sources.job_ad import DIRECT
from tests.source_fakes import Response, fake_fetch, fake_get_json, job_ad

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def _no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def forbidden(*args: object, **_options: object) -> None:
        raise AssertionError(f"the test tried to reach the network: {args[1:]!r}")

    monkeypatch.setattr(requests.Session, "request", forbidden)


# ---------------- Greenhouse ----------------


def test_greenhouse(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[Any] = []
    answers = {
        "https://boards-api.greenhouse.io/v1/boards/nubank/jobs?content=true": {
            "jobs": [
                {
                    "title": "Data Engineer",
                    "company_name": "Nubank",
                    "absolute_url": "https://boards.greenhouse.io/nubank/jobs/1",
                    "location": {"name": "São Paulo, Brazil"},
                    "first_published": "2026-12-14T10:00:00Z",
                    "updated_at": "2026-12-15T00:00:00Z",
                    "content": "&lt;p&gt;SQL&lt;/p&gt;",
                },
                {
                    "title": "Sem empresa",
                    "absolute_url": "https://x/2",
                    "location": None,
                    "updated_at": "2026-12-13T00:00:00-03:00",
                },
            ]
        },
        # a board that is down: get_json gives None
    }
    monkeypatch.setattr(ats, "get_json", fake_get_json(answers, calls))
    a, b = ats.greenhouse(["nubank", "fora"])
    assert len(calls) == 2
    assert (a.source, a.source_type, a.company, a.location, a.description) == (
        "Greenhouse (Nubank)",
        DIRECT,
        "Nubank",
        "São Paulo, Brazil",
        "SQL",
    )
    assert a.published_at == datetime(2026, 12, 14, 10, tzinfo=UTC)
    # without company_name: the company of the job before it on the same board
    assert (
        b.company == "Nubank" and b.location == "" and b.published_at == datetime(2026, 12, 13, 3, tzinfo=UTC)
    )


# ---------------- Lever ----------------


def test_lever(monkeypatch: pytest.MonkeyPatch) -> None:
    data_ = [
        {
            "text": "Backend Engineer",
            "hostedUrl": "https://jobs.lever.co/acme/1",
            "workplaceType": "remote",
            "createdAt": 1765800000000,
            "categories": {"allLocations": ["Recife", "Remote - Brazil"], "location": "Recife"},
            "descriptionPlain": "Sobre a vaga",
            "lists": [{"text": "Requisitos", "content": "<li>Python</li>"}],
            "additionalPlain": "Benefícios",
        },
        {
            "text": "Sem data",
            "hostedUrl": "https://jobs.lever.co/acme/2",
            "categories": {"location": "Lisboa"},
        },
    ]
    monkeypatch.setattr(
        ats,
        "get_json",
        fake_get_json(
            lambda url, kw: data_ if "acme" in url else {"ok": False, "error": "Document not found"}
        ),
    )
    a, b = ats.lever(["acme", "inexistente"])
    assert a.source == "Lever (acme)" and a.company == "acme" and a.work_mode == "remote"
    assert a.location == "Recife, Remote - Brazil"
    assert a.published_at == datetime.fromtimestamp(1765800000, UTC)
    assert a.description == "Sobre a vaga\nRequisitos:\n- Python\nBenefícios"
    assert b.location == "Lisboa" and b.published_at is None and b.description == ""


# ---------------- Ashby ----------------


def test_ashby(monkeypatch: pytest.MonkeyPatch) -> None:
    data_ = {
        "jobs": [
            {
                "title": "AI Engineer",
                "jobUrl": "https://jobs.ashbyhq.com/acme/1",
                "location": "São Paulo",
                "secondaryLocations": [{"location": "Remote - Brazil"}, {}],
                "workplaceType": "Hybrid",
                "publishedAt": "2026-12-14T12:00:00.000+00:00",
                "descriptionPlain": "desc",
                "compensation": {"compensationTierSummary": "R$ 20k"},
            },
            {"title": "Oculta", "isListed": False},
            {"title": "Remota", "jobUrl": "https://jobs.ashbyhq.com/acme/3", "isRemote": True},
        ]
    }
    monkeypatch.setattr(
        ats,
        "get_json",
        fake_get_json({"https://api.ashbyhq.com/posting-api/job-board/acme?includeCompensation=true": data_}),
    )
    a, c = ats.ashby(["acme", "vazia"])
    assert a.location == "São Paulo, Remote - Brazil" and a.work_mode == "Hybrid"
    assert a.extra == {"remuneracao": "R$ 20k"} and a.description == "desc"
    assert a.published_at == datetime(2026, 12, 14, 12, tzinfo=UTC)
    assert c.title == "Remota" and c.work_mode == "Remote" and c.extra == {"remuneracao": None}


# ---------------- SmartRecruiters ----------------


def test_smartrecruiters_list_and_detail(monkeypatch: pytest.MonkeyPatch) -> None:
    listing = {
        "content": [
            {
                "id": "744",
                "name": "Engenheiro de Dados",
                "company": {"name": "Visa"},
                "releasedDate": "2026-12-14T09:00:00.000Z",
                "location": {"city": "São Paulo", "region": "SP", "remote": True},
            },
            {"id": "745", "name": "Analista", "location": {"hybrid": True}},
            {"id": "746", "name": "Presencial"},
        ]
    }
    detail = {
        "jobAd": {
            "sections": {
                "jobDescription": {"title": "Descrição", "text": "<p>Pipelines</p>"},
                "qualifications": {"title": "Requisitos", "text": "SQL"},
                "videos": [],  # a section that is not a dict is skipped
            }
        }
    }
    answers = {
        "https://api.smartrecruiters.com/v1/companies/visa/postings?country=br&limit=100": listing,
        "https://api.smartrecruiters.com/v1/companies/visa/postings/744": detail,
    }
    monkeypatch.setattr(ats, "get_json", fake_get_json(answers))
    a, b, c = ats.smartrecruiters(["visa", "fora"])
    assert a.url == "https://jobs.smartrecruiters.com/visa/744" and a.company == "Visa"
    assert a.location == "São Paulo, SP, Brasil" and a.work_mode == "Remote"
    assert b.company == "visa" and b.location == "Brasil" and b.work_mode == "Hybrid"
    assert c.work_mode == ""

    ats.complete_smartrecruiters(a)
    assert a.description == "Descrição\nPipelines\nRequisitos\nSQL"
    b.description = "intacta"
    ats.complete_smartrecruiters(b)  # detail down: untouched
    assert b.description == "intacta"


# ---------------- Workday ----------------

WD = {
    "empresa": "PwC",
    "host": "pwc.wd3.myworkdayjobs.com",
    "tenant": "pwc",
    "site": "Global_Experienced_Careers",
}


def test_workday_searches_by_term_without_repeats(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[Any] = []
    base = "https://pwc.wd3.myworkdayjobs.com/wday/cxs/pwc/Global_Experienced_Careers"

    def resp(method: str, url: str, kw: dict[str, Any]) -> Response | None:
        if kw["json"]["searchText"] == "python Brazil":
            return None  # a search that failed
        return Response(
            {
                "jobPostings": [
                    {
                        "title": "Data Engineer",
                        "externalPath": "/job/Sao-Paulo/Data-Engineer_R1",
                        "locationsText": "São Paulo",
                        "postedOn": "Posted Today",
                    },
                ]
            }
        )

    monkeypatch.setattr(ats, "fetch", fake_fetch(resp, calls))
    (v,) = ats.workday([WD], ["data", "python", "dados"])
    assert [c[2]["json"]["searchText"] for c in calls] == ["data Brazil", "python Brazil", "dados Brazil"]
    assert all(c[0] == "POST" and c[1] == f"{base}/jobs" for c in calls)
    assert calls[0][2]["json"] == {"appliedFacets": {}, "limit": 20, "offset": 0, "searchText": "data Brazil"}
    assert (
        v.url == "https://pwc.wd3.myworkdayjobs.com/Global_Experienced_Careers/job/Sao-Paulo/Data-Engineer_R1"
    )
    assert v.source == "Workday (PwC)" and v.location == "São Paulo"
    assert v.extra == {"detail": f"{base}/job/Sao-Paulo/Data-Engineer_R1", "posted": "Posted Today"}


def test_a_workday_site_with_its_own_searches(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[Any] = []
    monkeypatch.setattr(ats, "fetch", fake_fetch(lambda m, u, kw: Response({}), calls))
    assert ats.workday([{**WD, "buscas": ["Brasil"]}], ["data", "python"]) == []
    assert [c[2]["json"]["searchText"] for c in calls] == ["Brasil"]


def test_workday_detail(monkeypatch: pytest.MonkeyPatch) -> None:
    v = job_ad(location="São Paulo", extra={"detail": "https://wd/job/1"})
    monkeypatch.setattr(
        ats,
        "get_json",
        fake_get_json(
            {
                "https://wd/job/1": {
                    "jobPostingInfo": {
                        "jobDescription": "<p>Spark</p>",
                        "location": "Brazil - Remote",
                        "startDate": "2026-12-14",
                    }
                }
            }
        ),
    )
    ats.complete_workday(v)
    assert (
        v.description == "Spark"
        and v.location == "Brazil - Remote"
        and v.published_at == datetime(2026, 12, 14)
    )

    w = job_ad(location="SP", extra={"detail": "https://wd/job/fora"})
    ats.complete_workday(w)  # no detail: place and date stay
    assert w.description == "" and w.location == "SP" and w.published_at is None


# ---------------- Workable / Recruitee ----------------


def test_workable(monkeypatch: pytest.MonkeyPatch) -> None:
    data_ = {
        "name": "Acme",
        "jobs": [
            {
                "title": "Data Engineer",
                "url": "https://apply.workable.com/acme/j/1",
                "telecommuting": True,
                "locations": [{"city": "Recife", "country": "Brazil"}, {"country": "Portugal"}],
                "published_on": "2026-12-14",
                "description": "<p>dbt</p>",
            },
            {
                "title": "Outra",
                "shortlink": "https://apply.workable.com/j/2",
                "telecommuting": "false",
                "country": "Brazil",
                "city": None,
            },
        ],
    }
    monkeypatch.setattr(
        ats,
        "get_json",
        fake_get_json({"https://apply.workable.com/api/v1/widget/accounts/acme?details=true": data_}),
    )
    a, b = ats.workable(["acme", "nada"])
    assert a.source == "Workable (Acme)" and a.location == "Recife, Brazil; Portugal"
    assert a.work_mode == "Remote" and a.description == "dbt" and a.published_at == datetime(2026, 12, 14)
    assert b.url == "https://apply.workable.com/j/2" and b.location == "Brazil" and b.work_mode == ""


def test_workable_without_a_name_uses_the_account(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        ats, "get_json", fake_get_json(lambda u, kw: {"jobs": [{"title": "x", "url": "https://w/1"}]})
    )
    (v,) = ats.workable(["conta"])
    assert v.company == "conta" and v.location == ""


def test_recruitee(monkeypatch: pytest.MonkeyPatch) -> None:
    data_ = {
        "offers": [
            {
                "title": "Engenheiro",
                "company_name": "Acme BR",
                "careers_url": "https://acme.recruitee.com/o/eng",
                "city": "Recife",
                "country": "Brazil",
                "remote": True,
                "published_at": "2026-12-14 10:00:00 UTC",
                "description": "<p>Python</p>",
                "requirements": None,
            },
            {"title": "Híbrida", "careers_url": "https://acme.recruitee.com/o/h", "hybrid": True},
        ]
    }
    monkeypatch.setattr(ats, "get_json", fake_get_json({"https://acme.recruitee.com/api/offers/": data_}))
    a, b = ats.recruitee(["acme", "nada"])
    assert a.source == "Recruitee (Acme BR)" and a.location == "Recife, Brazil" and a.work_mode == "Remote"
    assert a.description == "Python"
    assert b.company == "acme" and b.work_mode == "Hybrid" and b.location == ""


# ---------------- Corporativos ----------------

EF = {"empresa": "Mercado Livre", "host": "mercadolibre.eightfold.ai", "dominio": "mercadolibre.com"}


def test_eightfold_search_and_detail(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[Any] = []

    def resp(url: str, kw: dict[str, Any]) -> object:
        if url.endswith("/search"):
            if kw["params"]["query"] == "ruim":
                return None
            return {
                "data": {
                    "positions": [
                        {
                            "id": 99,
                            "name": "Data Engineer",
                            "locations": ["São Paulo, Brazil", "Remote"],
                            "workLocationOption": "remote_local",
                            "postedTs": 1765800000,
                        },
                        {"id": 100, "name": "Sem data", "workLocationOption": "lua"},
                    ]
                }
            }
        return {"data": {"jobDescription": "<p>Kafka</p>"}}

    monkeypatch.setattr(companies, "get_json", fake_get_json(resp, calls))
    a, b = companies.eightfold([EF], ["dados", "ruim", "python"])
    search = calls[0]
    assert search[0] == "https://mercadolibre.eightfold.ai/api/pcsx/search"
    assert search[1]["params"] == {
        "domain": "mercadolibre.com",
        "query": "dados",
        "location": "Brazil",
        "start": 0,
    }
    assert len(calls) == 3
    assert a.url == "https://mercadolibre.eightfold.ai/careers/job/99" and a.source == "Portal Mercado Livre"
    assert a.location == "São Paulo, Brazil; Remote" and a.work_mode == "Remoto"
    assert a.published_at == datetime.fromtimestamp(1765800000, UTC)
    assert a.extra == {"eightfold": ("mercadolibre.eightfold.ai", "mercadolibre.com", 99)}
    assert b.work_mode == "" and b.published_at is None

    companies.complete_eightfold(a)
    assert a.description == "Kafka"
    assert calls[-1] == (
        "https://mercadolibre.eightfold.ai/api/pcsx/position_details",
        {"params": {"position_id": 99, "domain": "mercadolibre.com"}},
    )


def test_eightfold_detail_without_an_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    v = job_ad(description="antiga", extra={"eightfold": ("h", "d", 1)})
    monkeypatch.setattr(companies, "get_json", fake_get_json({}))
    companies.complete_eightfold(v)
    assert v.description == ""


def test_amazon(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[Any] = []
    job = {
        "title": "Data Engineer",
        "job_path": "/en/jobs/123/data-engineer",
        "posted_date": "December 14, 2026",
        "normalized_location": "São Paulo, BRA",
        "description": "<p>AWS</p>",
        "basic_qualifications": "SQL",
        "preferred_qualifications": "",
    }
    undated = {"title": "Outra", "job_path": "/en/jobs/124/x", "posted_date": "ontem"}

    monkeypatch.setattr(
        companies,
        "get_json",
        fake_get_json(
            lambda u, kw: {"jobs": [job, undated]} if kw["params"]["base_query"] == "dados" else None, calls
        ),
    )
    a, b = companies.amazon(["dados", "python"])
    assert calls[0] == (
        "https://www.amazon.jobs/en/search.json",
        {
            "params": {
                "normalized_country_code[]": "BRA",
                "result_limit": 50,
                "offset": 0,
                "base_query": "dados",
            }
        },
    )
    assert a.url == "https://www.amazon.jobs/en/jobs/123/data-engineer" and a.company == "Amazon"
    assert a.published_at == datetime(2026, 12, 14)
    assert a.description == "Descrição:\nAWS\nRequisitos:\nSQL"
    assert b.published_at is None and b.description == ""


def _capgemini_api(monkeypatch: pytest.MonkeyPatch, answer: Callable[..., Any]) -> None:
    monkeypatch.setattr(http, "get_json", answer)
    monkeypatch.setattr(companies, "get_json", answer)


def test_capgemini_reads_until_a_short_page(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[Any] = []
    full = [
        {
            "title": f"Vaga {i}",
            "apply_job_url": f"https://cg/{i}",
            "location": "São Paulo",
            "indexed_at": "2026-12-14T10:00:00Z",
            "description_stripped": "texto",
        }
        for i in range(50)
    ]
    last = [{"title": "Última", "apply_job_url": "https://cg/x", "description": "<b>html</b>"}]
    pages = {1: {"data": full}, 2: {"data": last}}
    _capgemini_api(monkeypatch, fake_get_json(lambda u, kw: pages.get(kw["params"]["page"]), calls))
    jobs = companies.capgemini()
    assert [c[1]["params"]["page"] for c in calls] == [1, 2]
    assert len(jobs) == 51
    assert jobs[0].published_at == datetime(2026, 12, 14, 10, tzinfo=UTC) and jobs[0].description == "texto"
    assert jobs[-1].description == "html" and jobs[-1].published_at is None


def test_capgemini_down(monkeypatch: pytest.MonkeyPatch) -> None:
    _capgemini_api(monkeypatch, fake_get_json({}))  # an error of the source, not "0 jobs"
    with pytest.raises(http.SourceDownError, match="sem resposta de cg-jobstream-api"):
        companies.capgemini()


def test_ibm(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[Any] = []
    hits = {
        "hits": {
            "hits": [
                {
                    "_source": {
                        "title": "Data Engineer",
                        "url": "https://ibm.com/j/1",
                        "field_keyword_19": "São Paulo, BR",
                        "description": "<p>DB2</p>",
                    }
                },
                {},
            ]
        }
    }
    monkeypatch.setattr(companies, "fetch", fake_fetch(lambda m, u, kw: Response(hits), calls))
    a, b = companies.ibm()
    ((method, url, kw),) = calls
    assert method == "POST" and url == "https://www-api.ibm.com/search/api/v2"
    assert kw["json"]["post_filter"] == {"term": {"field_keyword_05": "Brazil"}}
    assert (a.title, a.company, a.location, a.description) == ("Data Engineer", "IBM", "São Paulo, BR", "DB2")
    assert b.url == ""


def test_ibm_down(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(companies, "fetch", fake_fetch(lambda *a: None))
    with pytest.raises(http.SourceDownError, match="ibm"):
        companies.ibm()


# ---------------- Gupy ----------------


def _next_data(data_: object) -> str:
    return f'<html><script id="__NEXT_DATA__" type="application/json">{json.dumps(data_)}</script></html>'


def test_gupy_without_data() -> None:
    assert gupy.read_page("<html></html>") == []
    assert gupy.read_board("<html></html>", "x") == []


def test_gupy_optional_fields() -> None:
    html = _next_data(
        {
            "props": {
                "pageProps": {
                    "initialJobList": {
                        "data": [
                            {
                                "name": "Dev",
                                "careerPageName": "Acme",
                                "jobUrl": "https://acme.gupy.io/job/1",
                                "city": "Recife",
                                "state": "PE",
                                "workplaceType": "outro",
                                "applicationDeadline": "2026-12-31",
                            },
                        ]
                    }
                }
            }
        }
    )
    (v,) = gupy.read_page(html)
    assert v.location == "Recife, PE" and v.work_mode == "outro" and v.published_at is None
    assert v.company == "Acme" and v.extra == {"prazo": "2026-12-31"}


def test_gupy_by_term_without_repeats(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[Any] = []
    html = _next_data(
        {
            "props": {
                "pageProps": {
                    "initialJobList": {
                        "data": [
                            {
                                "name": "Dev",
                                "careerPageName": "Carreiras Acme",
                                "jobUrl": "https://acme.gupy.io/job/1?x=1",
                            }
                        ]
                    }
                }
            }
        }
    )
    monkeypatch.setattr(
        gupy, "fetch", fake_fetch(lambda m, u, kw: None if "falha" in u else Response(text=html), calls)
    )
    (v,) = gupy.collect({"termos": ["engenheiro de dados", "falha", "python"]})
    assert calls[0][1] == "https://portal.gupy.io/job-search/term=engenheiro%20de%20dados"
    assert len(calls) == 3
    assert v.url == "https://acme.gupy.io/job/1" and v.company == "Acme"


def test_gupy_companies(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[Any] = []
    html = _next_data(
        {
            "props": {
                "pageProps": {
                    "jobs": [
                        {
                            "id": 5,
                            "title": "Analista",
                            "type": "vacancy_type_effective",
                            "workplace": {"workplaceType": "hybrid"},
                        }
                    ]
                }
            }
        }
    )
    monkeypatch.setattr(
        gupy, "fetch", fake_fetch(lambda m, u, kw: Response(text=html) if "acme" in u else None, calls)
    )
    (v,) = gupy.collect_companies(["acme", "fora"])
    assert [c[1] for c in calls] == ["https://acme.gupy.io/", "https://fora.gupy.io/"]
    # without careerPage the name is the slug; without an address, "Brasil"
    assert (v.company, v.source, v.location, v.work_mode) == ("acme", "Gupy (acme)", "Brasil", "Híbrido")


# ---------------- InHire ----------------


def test_inhire_down(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(inhire, "get_json", fake_get_json({}))
    assert inhire.collect(["x"]) == []


def test_inhire_detail(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[Any] = []
    d = {
        "description": "<p>Airflow</p>",
        "publishedAt": "2026-12-10T00:00:00Z",
        "lastPublishedAt": "2026-12-14T00:00:00Z",
        "contractType": ["CLT", "PJ"],
    }
    monkeypatch.setattr(
        inhire, "get_json", fake_get_json(lambda u, kw: d if u.endswith("/abc") else None, calls)
    )
    v = job_ad(extra={"inhire": ("acme", "abc")})
    inhire.complete(v)
    assert calls[0] == (
        "https://api.inhire.app/job-posts/public/pages/abc",
        {"headers": {"X-Tenant": "acme"}},
    )
    assert v.description == "Airflow" and v.published_at == datetime(2026, 12, 14, tzinfo=UTC)
    assert v.extra["contrato"] == "CLT, PJ"

    w = job_ad(description="antes", extra={"inhire": ("acme", "zzz")})
    inhire.complete(w)
    assert w.description == "antes"


def test_inhire_detail_without_a_contract(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        inhire, "get_json", fake_get_json(lambda u, kw: {"publishedAt": "2026-12-10T00:00:00Z"})
    )
    v = job_ad(extra={"inhire": ("a", "b")})
    inhire.complete(v)
    assert v.published_at == datetime(2026, 12, 10, tzinfo=UTC) and "contrato" not in v.extra


# ---------------- LinkedIn ----------------


def _card(i: int) -> str:
    return (
        f'<div data-entity-urn="urn:li:jobPosting:{i}"><h3 class="base-search-card__title">Vaga {i}</h3>'
        f'<h4 class="base-search-card__subtitle">Empresa {i}</h4></div>'
    )


@pytest.fixture
def no_pause(monkeypatch: pytest.MonkeyPatch) -> list[Any]:
    pauses: list[Any] = []
    monkeypatch.setattr(time, "sleep", pauses.append)
    monkeypatch.setattr(random, "uniform", lambda a, b: (a, b))
    return pauses


def test_a_linkedin_card_without_a_number_is_skipped() -> None:
    html = 'x data-entity-urn="urn:li:jobPosting:abc">' + _card(7)
    (v,) = linkedin.read_cards(html)
    assert v.extra == {"linkedin_id": "7"} and v.title == "Vaga 7" and v.published_at is None


def test_linkedin_stops_at_a_short_page(monkeypatch: pytest.MonkeyPatch, no_pause: list[Any]) -> None:
    calls: list[Any] = []
    full_page = "".join(_card(i) for i in range(25))
    short_page = _card(3) + "".join(_card(i) for i in range(100, 123))  # 24 cards, the 3 repeated

    def resp(m: str, url: str, kw: dict[str, Any]) -> Response | None:
        if "keywords=dados" in url:
            return Response(text=full_page if "start=0" in url else short_page)
        return Response(text="   ")  # LinkedIn answers empty when it ends

    monkeypatch.setattr(linkedin, "fetch", fake_fetch(resp, calls))
    cfg = {
        "termos": ["dados", "python"],
        "paginas_por_termo": 3,
        "geo_id": 1,
        "periodo_segundos": 3600,
        "so_remoto": True,
        "pausa_segundos": [1, 2],
    }
    jobs = linkedin.collect(cfg)
    urls = [c[1] for c in calls]
    assert len(urls) == 3  # dados p0, dados p1 (short: stops), python p0 (empty: stops)
    assert "keywords=dados&geoId=1&f_TPR=r3600&start=0&f_WT=2" in urls[0]
    assert "start=25" in urls[1]
    assert len(jobs) == 25 + 23 and all(v.work_mode == "Remoto" for v in jobs)
    assert no_pause == [(1, 2)] * 3  # a pause after each request


def test_linkedin_stops_the_term_on_a_failure(monkeypatch: pytest.MonkeyPatch, no_pause: list[Any]) -> None:
    calls: list[Any] = []
    monkeypatch.setattr(linkedin, "fetch", fake_fetch(lambda *a: None, calls))
    assert linkedin.collect({"termos": ["x"]}) == []
    url = calls[0][1]
    assert "geoId=106057199" in url and "f_TPR=r86400" in url and "f_WT" not in url
    assert no_pause == [(2, 5)]


def test_linkedin_reads_the_detail(monkeypatch: pytest.MonkeyPatch, no_pause: list[Any]) -> None:
    calls: list[Any] = []
    html = """<div class="show-more-less-html__markup">Vaga <b>remota</b></div>
    <h3 class="description__job-criteria-subheader">Tipo de emprego</h3>
    <span class="description__job-criteria-text">Tempo integral</span>"""
    monkeypatch.setattr(linkedin, "fetch", fake_fetch(lambda *a: Response(text=html), calls))
    v = job_ad(source="LinkedIn Vagas", extra={"linkedin_id": "55"})
    linkedin.complete(v, {})
    assert calls[0][1] == "https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/55"
    assert v.description == "Vaga remota" and v.extra["criterios"] == {"Tipo de emprego": "Tempo integral"}


def test_linkedin_detail_without_criteria_and_down(
    monkeypatch: pytest.MonkeyPatch, no_pause: list[Any]
) -> None:
    monkeypatch.setattr(linkedin, "fetch", fake_fetch(lambda *a: Response(text="<p>nada</p>")))
    v = job_ad(description="antes", extra={"linkedin_id": "1"})
    linkedin.complete(v, {})
    assert v.description == "" and "criterios" not in v.extra

    monkeypatch.setattr(linkedin, "fetch", fake_fetch(lambda *a: None))
    w = job_ad(description="antes", extra={"linkedin_id": "2"})
    linkedin.complete(w, {})
    assert w.description == "antes"


# ---------------- Solides ----------------


def _solides(data_: dict[str, Any]) -> str:
    payload = '0:["$","div",null,{"initialData":' + json.dumps(data_) + "}]"
    return f"<script>self.__next_f.push([1,{json.dumps(payload)}])</script>"


def test_solides_without_data() -> None:
    assert solides.read_page("<html>sem dados</html>") == []


def test_solides_home_office_and_empty_fields() -> None:
    html = _solides(
        {
            "totalPages": 1,
            "data": [
                {
                    "id": 9,
                    "title": " Dev ",
                    "companyName": "Acme",
                    "jobType": "presencial",
                    "homeOffice": True,
                    "hardSkills": [{"name": "Python"}, "texto solto", {"name": "SQL"}],
                    "benefits": [{"name": ""}],
                },
                {"id": 10, "jobType": None, "city": None, "state": None},
            ],
        }
    )
    a, b = solides.read_page(html)
    assert a.title == "Dev" and a.work_mode == "Remoto" and a.location == "Brasil"
    assert a.extra == {"skills": "Python, SQL"}
    assert b.work_mode == "" and b.title == "" and b.published_at is None and b.extra == {}


def test_solides_reads_until_the_end(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[Any] = []
    full = _solides({"totalPages": 3, "data": [{"id": 1, "title": "A"}, {"id": 2, "title": "B"}]})
    empty = _solides({"totalPages": 3, "data": []})

    def resp(m: str, url: str, kw: dict[str, Any]) -> Response | None:
        if "falha" in url:
            return None
        return Response(text=full if url.endswith("page=1") else empty)

    monkeypatch.setattr(solides, "fetch", fake_fetch(resp, calls))
    jobs = solides.collect({"termos": ["Engenheiro de Dados!", "falha"], "paginas_por_termo": 5})
    assert [c[1] for c in calls] == [
        "https://vagas.solides.com.br/vagas/engenheiro-de-dados?page=1",
        "https://vagas.solides.com.br/vagas/engenheiro-de-dados?page=2",
        "https://vagas.solides.com.br/vagas/falha?page=1",
    ]
    assert [v.url for v in jobs] == [
        "https://vagas.solides.com.br/vaga/1",
        "https://vagas.solides.com.br/vaga/2",
    ]


def test_capgemini_stops_after_five_full_pages(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[Any] = []
    full = [{"title": f"Job {i}", "apply_job_url": f"https://cg/{i}"} for i in range(50)]
    _capgemini_api(monkeypatch, fake_get_json(lambda u, kw: {"data": full}, calls))
    assert len(companies.capgemini()) == 250
    assert [c[1]["params"]["page"] for c in calls] == [1, 2, 3, 4, 5]


def test_linkedin_reads_every_page_of_a_term_when_all_are_full(
    monkeypatch: pytest.MonkeyPatch, no_pause: list[Any]
) -> None:
    calls: list[Any] = []
    full = "".join(_card(i) for i in range(25))
    monkeypatch.setattr(linkedin, "fetch", fake_fetch(lambda m, url, kw: Response(text=full), calls))
    jobs = linkedin.collect({"termos": ["dados"], "paginas_por_termo": 2})
    assert len(calls) == 2 and len(jobs) == 25  # same cards on both pages: kept once
    assert all(v.work_mode != "Remoto" for v in jobs)  # so_remoto off: the source's work mode stays


def test_solides_stops_at_the_page_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[Any] = []
    page = _solides({"totalPages": 9, "data": [{"id": 1, "title": "A"}]})
    monkeypatch.setattr(solides, "fetch", fake_fetch(lambda m, url, kw: Response(text=page), calls))
    assert len(solides.collect({"termos": ["dados"], "paginas_por_termo": 2})) == 1
    assert len(calls) == 2


# ---------------- pages as the sites serve them ----------------


def test_linkedin_cards() -> None:
    (v,) = linkedin.read_cards((FIX / "linkedin_search.html").read_text())
    assert v.title == "Engenheiro de Dados Pleno"
    assert v.company == "Empresa & Cia"
    assert v.url == "https://www.linkedin.com/jobs/view/123456789"
    assert v.published_at == datetime(2026, 12, 14)


def test_linkedin_detail() -> None:
    html = """<div class="show-more-less-html__markup">Vaga <b>remota</b><br>Python</div>
    <h3 class="description__job-criteria-subheader">Nível de experiência</h3>
    <span class="description__job-criteria-text description__job-criteria-text--criteria">Pleno</span>"""
    desc, crit = linkedin.read_detail(html)
    assert "remota" in desc and "Python" in desc
    assert crit == {"Nível de experiência": "Pleno"}


def test_gupy_next_data() -> None:
    (v,) = gupy.read_page((FIX / "gupy_search.html").read_text())
    assert v.company == "Exemplo"
    assert v.work_mode == "Remoto"
    assert v.url == "https://exemplo.gupy.io/job/abc"
    assert v.description == "SQL e Python"


def test_solides_payload() -> None:

    (v,) = solides.read_page((FIX / "solides_search.html").read_text())
    assert v.title == "Engenheiro(a) de Dados Pleno"
    assert v.company == "Empresa Exemplo"
    assert v.url == "https://vagas.solides.com.br/vaga/123"
    assert v.location == "Recife, PE"
    assert v.work_mode == "Híbrido"
    assert v.extra["beneficios"] == "Plano de saúde"


def test_inhire_list(monkeypatch: pytest.MonkeyPatch) -> None:

    answer = {
        "tenantName": "Empresa X",
        "jobsPage": [
            {
                "jobId": "abc",
                "displayName": "Analista de Dados",
                "status": "published",
                "workplaceType": "Remote",
                "location": "Brasil",
            },
            {"jobId": "old", "displayName": "Vaga fechada", "status": "closed"},
        ],
    }
    calls: list[Any] = []

    monkeypatch.setattr(inhire, "get_json", fake_get_json(lambda _url, _options: answer, calls))
    (v,) = inhire.collect(["empresax"])
    assert [options for _url, options in calls] == [{"headers": {"X-Tenant": "empresax"}}]
    assert v.url == "https://empresax.inhire.app/vagas/abc"
    assert v.work_mode == "Remoto" and v.company == "Empresa X"


def test_gupy_board_skips_the_talent_pool() -> None:
    (v,) = gupy.read_board((FIX / "gupy_board.html").read_text(), "bancoexemplo")
    assert v.url == "https://bancoexemplo.gupy.io/jobs/1"
    assert v.company == "Banco Exemplo" and v.work_mode == "Remoto" and v.location == "Recife, PE"
