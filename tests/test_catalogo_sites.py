from pathlib import Path

import yaml

from vagas.catalogo_sites import PAGINA, sites_da_base

CFG = {
    "greenhouse": ["abinbev", "stone"],
    "lever": ["ciandt"],
    "ashby": ["nubank"],
    "smartrecruiters": ["BoschGroup"],
    "inhire": ["dock"],
    "workable": ["azumo"],
    "recruitee": ["x"],
    "workday": [{"empresa": "Accenture", "host": "a.wd1.myworkdayjobs.com", "tenant": "a", "site": "Carreiras"}],
    "gupy": {"empresas": ["vemproitau"]},
    "eightfold": [{"empresa": "Mercado Livre", "host": "ml.eightfold.ai", "dominio": "ml.com"}],
    "amazon": True,
    "capgemini": True,
    "ibm": True,
    "paginas_carreira": [{"empresa": "Onetopia", "url": "https://onetopia.com.br/carreiras/"}, {"empresa": "Dup", "url": "https://onetopia.com.br/carreiras/"}],
}


def test_monta_uma_linha_por_fonte_com_nome_legivel_e_sistema():
    s = {x["url"]: x for x in sites_da_base(CFG)}
    assert s["https://job-boards.greenhouse.io/abinbev"] == {"empresa": "AB InBev", "url": "https://job-boards.greenhouse.io/abinbev", "sistema": "Greenhouse"}
    assert s["https://job-boards.greenhouse.io/stone"]["empresa"] == "Stone"  # sem nome no mapa: capitaliza
    assert s["https://jobs.lever.co/ciandt"]["empresa"] == "CI&T"
    assert s["https://jobs.ashbyhq.com/nubank"]["sistema"] == "Ashby"
    assert s["https://jobs.smartrecruiters.com/BoschGroup"]["empresa"] == "Bosch"
    assert s["https://dock.inhire.app/vagas"]["sistema"] == "InHire"
    assert s["https://apply.workable.com/azumo/"]["sistema"] == "Workable"
    assert s["https://x.recruitee.com/"]["sistema"] == "Recruitee"
    assert s["https://a.wd1.myworkdayjobs.com/Carreiras"]["empresa"] == "Accenture"
    assert s["https://vemproitau.gupy.io/"]["empresa"] == "Itaú"
    assert s["https://ml.eightfold.ai/careers"]["sistema"] == "Portal próprio"
    assert {"Amazon", "Capgemini", "IBM"} <= {x["empresa"] for x in s.values() if x["sistema"] == "Portal próprio"}
    assert s["https://onetopia.com.br/carreiras/"] == {"empresa": "Onetopia", "url": "https://onetopia.com.br/carreiras/", "sistema": PAGINA}


def test_nao_repete_url_e_aguenta_config_vazio():
    assert len([x for x in sites_da_base(CFG) if x["url"] == "https://onetopia.com.br/carreiras/"]) == 1
    assert sites_da_base({}) == []


def test_config_real_gera_a_base_inteira():
    cfg = yaml.safe_load((Path(__file__).parents[1] / "config" / "fontes.yaml").read_text(encoding="utf-8"))
    base = sites_da_base(cfg)
    assert len(base) > 100
    assert all(x["url"].startswith("https://") and x["empresa"] for x in base)
