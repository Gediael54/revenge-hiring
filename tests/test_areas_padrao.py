"""As áreas de areas_padrao (config/fontes.yaml) somam os termos de busca do catálogo às fontes por palavra-chave."""
from pathlib import Path

import yaml

from conftest import CATALOG
from test_main import _args, ambiente  # noqa: F401  (fixture do main)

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
