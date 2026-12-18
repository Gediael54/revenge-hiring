import importlib.util
from pathlib import Path

from conftest import CATALOG

RAIZ = Path(__file__).resolve().parents[1]


def test_json_do_site_esta_em_dia_com_o_catalogo():
    spec = importlib.util.spec_from_file_location("gerar_tecnologias", RAIZ / "scripts" / "gerar_tecnologias.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    atual = (RAIZ / "web" / "lib" / "tecnologias.json").read_text(encoding="utf-8")
    assert atual == mod.conteudo(CATALOG), "rode: PYTHONPATH=src python scripts/gerar_tecnologias.py"
