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
        "company": "AB InBev",
        "url": "https://job-boards.greenhouse.io/abinbev",
        "system": "Greenhouse",
    }
    assert s["https://job-boards.greenhouse.io/stone"]["company"] == "Stone"  # no name for it: capitalized
    assert s["https://jobs.lever.co/ciandt"]["company"] == "CI&T"
    assert s["https://jobs.ashbyhq.com/nubank"]["system"] == "Ashby"
    assert s["https://jobs.smartrecruiters.com/BoschGroup"]["company"] == "Bosch"
    assert s["https://dock.inhire.app/vagas"]["system"] == "InHire"
    assert s["https://apply.workable.com/azumo/"]["system"] == "Workable"
    assert s["https://x.recruitee.com/"]["system"] == "Recruitee"
    assert s["https://a.wd1.myworkdayjobs.com/Carreiras"]["company"] == "Accenture"
    assert s["https://vemproitau.gupy.io/"]["company"] == "Itaú"
    assert s["https://ml.eightfold.ai/careers"]["system"] == "Portal próprio"
    assert {"Amazon", "Capgemini", "IBM"} <= {
        x["company"] for x in s.values() if x["system"] == "Portal próprio"
    }
    assert s["https://onetopia.com.br/carreiras/"] == {
        "company": "Onetopia",
        "url": "https://onetopia.com.br/carreiras/",
        "system": PAGE,
    }


def test_no_link_twice_and_an_empty_config() -> None:
    assert len([x for x in base_sites(CFG) if x["url"] == "https://onetopia.com.br/carreiras/"]) == 1
    assert base_sites({}) == []
