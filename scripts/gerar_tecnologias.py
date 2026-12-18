"""Generates web/lib/tecnologias.json, the technology dictionary the site uses to organize raw profile text.

Single source of truth: the catalog tables (areas and their ATS keywords, technology synonyms and implied skills),
the same ones the engines match jobs against. Run after changing them (reads the database in SUPABASE_URL):

    PYTHONPATH=src python scripts/gerar_tecnologias.py

tests/test_tecnologias_json.py fails when the JSON is out of date with the catalog seed. The site will read the
tables itself (docs/plan.md, step 1); this file goes away then.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
from app.modules.rules import Catalog, plain  # noqa: E402

DESTINO = RAIZ / "web" / "lib" / "tecnologias.json"


def gerar(catalog: Catalog) -> dict:
    words = catalog.vocabulary
    termos: dict[str, dict] = {}  # canonical key -> {nome, area, formas}
    for area in catalog.areas.values():
        for nome in area.keywords:
            t = termos.setdefault(words.key(nome), {"nome": nome, "area": area.id, "formas": []})
            if plain(nome) not in {plain(x) for x in t["formas"]}:
                t["formas"].append(nome)
    for grupo in words.synonyms:
        t = termos.setdefault(grupo[0], {"nome": grupo[0], "area": "", "formas": []})
        for f in grupo:
            # compare the plain text: key() already maps a synonym to its group, so it would drop "claude"
            if plain(f) not in {plain(x) for x in t["formas"]}:
                t["formas"].append(f)
    for k in words.implies:
        termos.setdefault(k, {"nome": k, "area": "", "formas": [k]})
    lista = sorted(termos.values(), key=lambda t: words.key(t["nome"]))
    rotulos = {area.id: area.label for area in catalog.areas.values()}
    return {"_gerado_por": "scripts/gerar_tecnologias.py", "areas": rotulos, "termos": lista}


def conteudo(catalog: Catalog) -> str:
    return json.dumps(gerar(catalog), ensure_ascii=False, indent=1) + "\n"


if __name__ == "__main__":
    from vagas.banco import Banco

    catalogo = Banco().catalog()
    DESTINO.write_text(conteudo(catalogo), encoding="utf-8")
    print(f"{DESTINO.relative_to(RAIZ)}: {len(gerar(catalogo)['termos'])} termos")
