import logging

import pytest
import yaml

from test_main import _args, ambiente  # noqa: F401  (fixture do main)
from vagas import nomenclaturas as n
from vagas.perfis import Perfil, juntar_termos

CATALOGO = {
    "dados": {"titulos": ["Engenheiro de Dados", "Data Engineer"],
              "palavras_chave": ["Python", "Airflow", "SQL"],
              "termos_busca": ["engenheiro de dados", "data engineer", "airflow"]},
    "ia": {"titulos": ["AI Engineer", "Engenheiro(a) de IA"],
           "palavras_chave": ["LLM", "python", "MCP"],
           "termos_busca": ["AI engineer", "Data Engineer"]},
}


def _gravar(caminho, dados):
    caminho.write_text(yaml.safe_dump(dados, allow_unicode=True), encoding="utf-8")
    return caminho


# ---------------- carregar ----------------

def test_carregar_le_as_areas(tmp_path):
    arq = _gravar(tmp_path / "nomenclaturas.yaml", {"senioridade": {"pleno": ["Pl"]}, "areas": CATALOGO})
    assert n.carregar(arq) == CATALOGO
    assert n.carregar(str(arq)) == CATALOGO


def test_carregar_arquivo_ausente_ou_vazio_devolve_vazio(tmp_path):
    assert n.carregar(tmp_path / "nao-existe.yaml") == {}
    (tmp_path / "vazio.yaml").write_text("", encoding="utf-8")
    assert n.carregar(tmp_path / "vazio.yaml") == {}


def test_carregar_sem_caminho_usa_o_do_repositorio(monkeypatch, tmp_path):
    monkeypatch.setattr(n, "CAMINHO", _gravar(tmp_path / "x.yaml", {"areas": CATALOGO}))
    assert n.carregar() == CATALOGO
    assert n.termos_busca(["dados"]) == ["engenheiro de dados", "data engineer", "airflow"]


def test_catalogo_real_tem_as_areas_e_termos_curtos():
    cat = n.carregar()
    esperadas = {"backend", "engenharia_de_dados", "analytics_engineering", "analise_de_dados_bi",
                 "ciencia_de_dados_ml", "ia_agentes_llm", "plataforma_devops_sre", "arquitetura"}
    assert esperadas <= set(cat)
    for chave, area in cat.items():
        assert area["titulos"] and area["palavras_chave"], chave
        assert 5 <= len(area["termos_busca"]) <= 8, chave
        minusculos = [t.casefold() for t in area["termos_busca"]]
        assert len(set(minusculos)) == len(minusculos), chave


def test_areas_padrao_do_config_existem_no_catalogo():
    cfg = yaml.safe_load((n.CAMINHO.parent / "fontes.yaml").read_text(encoding="utf-8"))
    assert set(cfg.get("areas_padrao", [])) <= set(n.carregar())


# ---------------- termos, títulos e palavras-chave ----------------

def test_palavras_chave_juntam_areas_sem_repetir_ignorando_caixa():
    assert n.palavras_chave(["dados", "ia"], CATALOGO) == ["Python", "Airflow", "SQL", "LLM", "MCP"]
    assert n.palavras_chave(["ia"], CATALOGO) == ["LLM", "python", "MCP"]
    assert n.palavras_chave([], CATALOGO) == []


def test_titulos_e_termos_busca():
    assert n.titulos(["ia"], CATALOGO) == ["AI Engineer", "Engenheiro(a) de IA"]
    assert n.termos_busca(["dados", "ia"], CATALOGO) == ["engenheiro de dados", "data engineer", "airflow",
                                                         "AI engineer"]


def test_area_desconhecida_e_ignorada_com_aviso(caplog):
    with caplog.at_level(logging.WARNING):
        assert n.palavras_chave(["fantasia", "dados"], CATALOGO) == ["Python", "Airflow", "SQL"]
    assert "fantasia" in caplog.text


def test_catalogo_vazio_devolve_listas_vazias():
    assert n.palavras_chave(["dados"], {}) == []
    assert n.termos_busca(["dados"], {}) == []


# ---------------- juntar_areas ----------------

def _cfg(**extra):
    return {"linkedin": {"termos": ["python", "Airflow"], "geo_id": 1}, "gupy": {"empresas": ["x"]},
            "workday_termos": ["data"], **extra}


def test_juntar_areas_soma_termos_sem_duplicar_e_sem_alterar_o_original():
    cfg = _cfg(areas_padrao=["dados", "ia"])
    novo = n.juntar_areas(cfg, CATALOGO)
    assert novo["linkedin"] == {"termos": ["python", "Airflow", "engenheiro de dados", "data engineer",
                                           "AI engineer"], "geo_id": 1}
    assert novo["gupy"] == {"empresas": ["x"], "termos": ["engenheiro de dados", "data engineer", "airflow",
                                                         "AI engineer"]}
    assert novo["workday_termos"] == ["data", "engenheiro de dados", "data engineer", "airflow", "AI engineer"]
    assert novo["termos_portais"] == ["engenheiro de dados", "data engineer", "airflow", "AI engineer"]
    assert "solides" not in novo
    assert cfg["linkedin"]["termos"] == ["python", "Airflow"] and "termos_portais" not in cfg


@pytest.mark.parametrize("cfg", [_cfg(), _cfg(areas_padrao=[]), _cfg(areas_padrao=None)])
def test_juntar_areas_sem_areas_padrao_mantem_o_config(cfg):
    assert n.juntar_areas(cfg, CATALOGO) is cfg


def test_juntar_areas_sem_catalogo_mantem_os_termos():
    cfg = _cfg(areas_padrao=["dados"])
    assert n.juntar_areas(cfg, {}) is cfg


def test_juntar_areas_e_depois_perfis_nao_repete():
    perfil = Perfil.do_banco({"id": "p", "nome": "P", "termos_busca": ["AI Engineer", "dbt"]},
                             {"incluir": "(x)", "excluir": "(y)", "localizacao_ok": "(z)"})
    novo = juntar_termos(n.juntar_areas(_cfg(areas_padrao=["ia"]), CATALOGO), [perfil])
    assert novo["linkedin"]["termos"] == ["python", "Airflow", "AI engineer", "Data Engineer", "dbt"]


# ---------------- main ----------------

def test_main_soma_as_areas_do_catalogo_ao_lado_do_config(ambiente):  # noqa: F811
    cfg = yaml.safe_load(ambiente["config"].read_text(encoding="utf-8"))
    cfg.update(areas_padrao=["ia"], linkedin={"termos": ["python"]})
    _gravar(ambiente["config"], cfg)
    _gravar(ambiente["config"].with_name("nomenclaturas.yaml"), {"areas": CATALOGO})
    import vagas.__main__ as m

    assert m.main(_args(ambiente, "--so-coletar")) == 0
    (cfg_usado, _, _), = ambiente["coletar"]
    assert cfg_usado["linkedin"]["termos"] == ["python", "AI engineer", "Data Engineer"]


def test_main_sem_catalogo_mantem_os_termos(ambiente):  # noqa: F811
    cfg = yaml.safe_load(ambiente["config"].read_text(encoding="utf-8"))
    cfg.update(areas_padrao=["ia"], linkedin={"termos": ["python"]})
    _gravar(ambiente["config"], cfg)
    import vagas.__main__ as m

    assert m.main(_args(ambiente, "--so-coletar")) == 0
    (cfg_usado, _, _), = ambiente["coletar"]
    assert cfg_usado["linkedin"]["termos"] == ["python"]
