"""The sites the robot covers, from its config."""

from typing import Any

from app.modules.collection.base_sites import PAGE, base_sites

CFG: dict[str, Any] = {
    "greenhouse": ["abinbev", "stone"],
    "lever": ["ciandt"],
    "ashby": ["nubank"],
    "smartrecruiters": ["BoschGroup"],
    "inhire": ["dock"],
    "workable": ["azumo"],
    "recruitee": ["x"],
    "workday": [
        {"empresa": "Accenture", "host": "a.wd1.myworkdayjobs.com", "tenant": "a", "site": "Carreiras"}
    ],
    "gupy": {"empresas": ["vemproitau"]},
    "eightfold": [{"empresa": "Mercado Livre", "host": "ml.eightfold.ai", "dominio": "ml.com"}],
    "amazon": True,
    "capgemini": True,
    "ibm": True,
    "paginas_carreira": [
        {"empresa": "Onetopia", "url": "https://onetopia.com.br/carreiras/"},
        {"empresa": "Dup", "url": "https://onetopia.com.br/carreiras/"},
    ],
}


def test_one_row_per_source_with_a_readable_name() -> None:
    s = {x["url"]: x for x in base_sites(CFG)}
    assert s["https://job-boards.greenhouse.io/abinbev"] == {
        "empresa": "AB InBev",
        "url": "https://job-boards.greenhouse.io/abinbev",
        "sistema": "Greenhouse",
    }
    assert s["https://job-boards.greenhouse.io/stone"]["empresa"] == "Stone"  # no name for it: capitalized
    assert s["https://jobs.lever.co/ciandt"]["empresa"] == "CI&T"
    assert s["https://jobs.ashbyhq.com/nubank"]["sistema"] == "Ashby"
    assert s["https://jobs.smartrecruiters.com/BoschGroup"]["empresa"] == "Bosch"
    assert s["https://dock.inhire.app/vagas"]["sistema"] == "InHire"
    assert s["https://apply.workable.com/azumo/"]["sistema"] == "Workable"
    assert s["https://x.recruitee.com/"]["sistema"] == "Recruitee"
    assert s["https://a.wd1.myworkdayjobs.com/Carreiras"]["empresa"] == "Accenture"
    assert s["https://vemproitau.gupy.io/"]["empresa"] == "Itaú"
    assert s["https://ml.eightfold.ai/careers"]["sistema"] == "Portal próprio"
    assert {"Amazon", "Capgemini", "IBM"} <= {
        x["empresa"] for x in s.values() if x["sistema"] == "Portal próprio"
    }
    assert s["https://onetopia.com.br/carreiras/"] == {
        "empresa": "Onetopia",
        "url": "https://onetopia.com.br/carreiras/",
        "sistema": PAGE,
    }


def test_no_link_twice_and_an_empty_config() -> None:
    assert len([x for x in base_sites(CFG) if x["url"] == "https://onetopia.com.br/carreiras/"]) == 1
    assert base_sites({}) == []
