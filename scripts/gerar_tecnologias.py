"""Generates web/lib/tecnologias.json (and web/lib/frentes.json from config/frentes.yaml), the technology dictionary the site uses to organize raw profile text.

Single source of truth: the ATS keywords per area in config/nomenclaturas.yaml plus the synonyms and implied skills
of src/vagas/engines/text.py (the same ones the resume engine matches against jobs). Run after changing either:

    PYTHONPATH=src python scripts/gerar_tecnologias.py

tests/test_tecnologias_json.py fails when the JSON is out of date.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
from vagas.engines.text import IMPLIES, SYNONYMS, key, plain  # noqa: E402

DESTINO = RAIZ / "web" / "lib" / "tecnologias.json"

# How each catalog area is called when the site creates a skills group for it.
ROTULOS = {
    "backend": "Backend",
    "engenharia_de_dados": "Engenharia de Dados",
    "analytics_engineering": "Analytics Engineering",
    "analise_de_dados_bi": "Análise de Dados e BI",
    "ciencia_de_dados_ml": "Ciência de Dados e ML",
    "ia_agentes_llm": "IA e Agentes",
    "plataforma_devops_sre": "Plataforma, DevOps e SRE",
    "arquitetura": "Arquitetura",
}


def gerar() -> dict:
    cat = yaml.safe_load((RAIZ / "config" / "nomenclaturas.yaml").read_text(encoding="utf-8"))
    termos: dict[str, dict] = {}  # canonical key -> {nome, area, formas}
    sinonimo_de = {key(f): grupo[0] for grupo in SYNONYMS for f in grupo}
    for area, dados in cat["areas"].items():
        for nome in dados.get("palavras_chave") or []:
            k = sinonimo_de.get(key(nome), key(nome))
            t = termos.setdefault(k, {"nome": nome, "area": area, "formas": []})
            if plain(nome) not in {plain(x) for x in t["formas"]}:
                t["formas"].append(nome)
    for grupo in SYNONYMS:
        k = grupo[0]
        t = termos.setdefault(k, {"nome": grupo[0], "area": "", "formas": []})
        for f in grupo:
            # compare the plain text: key() already maps a synonym to its group, so it would drop "claude"
            if plain(f) not in {plain(x) for x in t["formas"]}:
                t["formas"].append(f)
    for k in IMPLIES:
        termos.setdefault(k, {"nome": k, "area": "", "formas": [k]})
    lista = sorted(termos.values(), key=lambda t: key(t["nome"]))
    return {"_gerado_por": "scripts/gerar_tecnologias.py", "areas": ROTULOS, "termos": lista}


def conteudo() -> str:
    return json.dumps(gerar(), ensure_ascii=False, indent=1) + "\n"


FRENTES_YAML = RAIZ / "config" / "frentes.yaml"
FRENTES_JSON = RAIZ / "web" / "lib" / "frentes.json"


def conteudo_frentes() -> str:
    """config/frentes.yaml as JSON for the site: the same rules on both sides."""
    import yaml

    dados = yaml.safe_load(FRENTES_YAML.read_text(encoding="utf-8"))
    return json.dumps({"_gerado_por": "scripts/gerar_tecnologias.py (de config/frentes.yaml)", **dados}, ensure_ascii=False, indent=1) + "\n"


if __name__ == "__main__":
    DESTINO.write_text(conteudo(), encoding="utf-8")
    print(f"{DESTINO.relative_to(RAIZ)}: {len(gerar()['termos'])} termos")
    FRENTES_JSON.write_text(conteudo_frentes(), encoding="utf-8")
    print(f"{FRENTES_JSON.relative_to(RAIZ)}: {len(yaml_regras := __import__('yaml').safe_load(FRENTES_YAML.read_text(encoding='utf-8'))['regras'])} regras")
