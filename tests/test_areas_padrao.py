"""As áreas de areas_padrao (config/fontes.yaml) somam os termos de busca do catálogo às fontes por palavra-chave."""
import logging
from pathlib import Path

import pytest
import yaml

from app.modules.rules import Area, Catalog, TrackGroup, vocabulary
from conftest import CATALOG
from test_main import _args, ambiente  # noqa: F401  (fixture do main)
from vagas.perfis import Perfil, juntar_areas, juntar_termos

GRUPOS = [TrackGroup("Dados", ("Dados", "Data")), TrackGroup("Misto", ("Misto", "Mixed"), is_fallback=True)]
CATALOGO = Catalog.build(
    [Area("dados", "Dados", "Dados", ("Dados", "Data"), search_terms=("engenheiro de dados", "data engineer", "airflow")),
     Area("ia", "IA", "Dados", ("IA", "AI"), search_terms=("AI engineer", "Data Engineer"))],
    GRUPOS, vocabulary())


def _cfg(**extra):
    return {"linkedin": {"termos": ["python", "Airflow"], "geo_id": 1}, "gupy": {"empresas": ["x"]},
            "workday_termos": ["data"], **extra}


def test_juntar_areas_soma_termos_sem_duplicar_e_sem_alterar_o_original():
    cfg = _cfg(areas_padrao=["dados", "ia"])
    novo = juntar_areas(cfg, CATALOGO)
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
    assert juntar_areas(cfg, CATALOGO) is cfg


def test_area_desconhecida_e_ignorada_com_aviso(caplog):
    with caplog.at_level(logging.WARNING):
        novo = juntar_areas(_cfg(areas_padrao=["fantasia", "ia"]), CATALOGO)
    assert novo["termos_portais"] == ["AI engineer", "Data Engineer"]
    assert "fantasia" in caplog.text


def test_juntar_areas_e_depois_perfis_nao_repete():
    perfil = Perfil.do_banco({"id": "p", "nome": "P", "termos_busca": ["AI Engineer", "dbt"]},
                             {"incluir": "(x)", "excluir": "(y)", "localizacao_ok": "(z)"})
    novo = juntar_termos(juntar_areas(_cfg(areas_padrao=["ia"]), CATALOGO), [perfil])
    assert novo["linkedin"]["termos"] == ["python", "Airflow", "AI engineer", "Data Engineer", "dbt"]


def test_areas_padrao_do_config_existem_no_catalogo():
    cfg = yaml.safe_load((Path(__file__).resolve().parents[1] / "config" / "fontes.yaml").read_text(encoding="utf-8"))
    assert cfg["areas_padrao"] and set(cfg["areas_padrao"]) <= set(CATALOG.areas)


def test_main_soma_os_termos_das_areas_do_catalogo(ambiente):  # noqa: F811
    cfg = yaml.safe_load(ambiente["config"].read_text(encoding="utf-8"))
    cfg.update(areas_padrao=["ia_agentes_llm"], linkedin={"termos": ["python"]})
    ambiente["config"].write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    import vagas.__main__ as m

    assert m.main(_args(ambiente, "--so-coletar")) == 0
    (cfg_usado, _, _), = ambiente["coletar"]
    assert cfg_usado["linkedin"]["termos"] == ["python", *CATALOG.search_terms(["ia_agentes_llm"])]
    assert ambiente["leitor"].catalogos_lidos == 1  # once per run, even without writing to the database
