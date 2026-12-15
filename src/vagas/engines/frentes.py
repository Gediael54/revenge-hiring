"""The "frente" (area) of a job or of a role the profile wants, by the rules in config/frentes.yaml (no LLM).

The site runs the same rules (web/lib/frentes.ts reads web/lib/frentes.json, generated from the same YAML), so
the frente shown on a job card is the one the match decision used.
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import yaml

from .catalog import Catalog
from .text import Doc, find_terms, key, plain

ARQUIVO = Path(__file__).resolve().parents[3] / "config" / "frentes.yaml"


@lru_cache(maxsize=1)
def _regras() -> dict:
    dados = yaml.safe_load(ARQUIVO.read_text(encoding="utf-8"))
    return {
        "regras": [(r["frente"], re.compile(r["titulo"])) for r in dados["regras"]],
        "exclusivas": {r["frente"] for r in dados["regras"] if r.get("exclusiva")},
        "genericas": [(r["frente"], re.compile(r["titulo"])) for r in dados.get("genericas") or []],
        "back": re.compile(dados["back_no_titulo"]),
        "tech": re.compile(dados["cargo_de_tecnologia"]),
        "outras": dados["outras"],
        "areas": dados["areas_do_catalogo"],
        "vizinhas": {k: set(v) for k, v in (dados.get("vizinhas") or {}).items()},
    }


def outras() -> str:
    return _regras()["outras"]


def _titulo(texto: str) -> tuple[str, str]:
    t = re.sub(r"\((a|o|as|os)\)", "", plain(texto or ""))
    t = re.sub(r"\s+", " ", t)
    nucleo = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", t)
    return t, nucleo


def frente_do_titulo(titulo: str) -> str | None:
    """Frente by the title rules only; None when no rule matches."""
    r = _regras()
    t, nucleo = _titulo(titulo)
    # an exclusive (non-tech) rule does not win when the title also names a tech role
    regras = [(n, rx) for n, rx in r["regras"] if not (n in r["exclusivas"] and r["tech"].search(t))]
    f = next((nome for nome, rx in regras if rx.search(nucleo)), None) or next((nome for nome, rx in regras if rx.search(t)), None)
    if f == "Front-end" and r["back"].search(nucleo):
        f = "Full Stack"
    return f


def frente_da_vaga(titulo: str, texto: str, catalog: Catalog) -> str:
    """Title rules; a vague title takes the catalog area most of the job's technologies belong to (2 or more)."""
    f = frente_do_titulo(titulo)
    if f:
        return f
    r = _regras()
    doc = Doc(f"{titulo}\n{texto}")
    votos: dict[str, int] = {}
    for area in r["areas"]:
        dados = catalog.areas.get(area) or {}
        kws = {key(str(k)): str(k) for k in dados.get("palavras_chave") or []}
        n = len(find_terms(doc, kws))
        if n:
            votos[area] = n
    if votos:
        area, n = max(votos.items(), key=lambda x: x[1])
        if n >= 2:
            return r["areas"][area]
    t, _ = _titulo(titulo)
    return next((nome for nome, rx in r["genericas"] if rx.search(t)), r["outras"])



def frentes_do_perfil(cargos: str, termos_busca: list[str] | None = None) -> set[str]:
    """Frentes of the roles a profile wants: "Analista de Dados, Engenheiro de Dados; AI Engineer" -> 3 frentes."""
    partes = re.split(r"[,;\n]|\s+e\s+(?=[A-ZÁ-Úa-z])|\s+ou\s+", cargos or "")
    partes += list(termos_busca or [])
    out = {f for p in partes if p.strip() and (f := frente_do_titulo(p))}
    return out


def frentes_da_vaga(titulo: str, texto: str, catalog: Catalog) -> set[str]:
    """Every frente the title names ("Engenheiro de Software (IA)" -> Backend and IA), or the single fallback one."""
    r = _regras()
    t, nucleo = _titulo(titulo)
    principal = frente_do_titulo(titulo)
    if principal in r["exclusivas"]:
        return {principal}
    achadas = {nome for nome, rx in r["regras"] if rx.search(t) and nome not in r["exclusivas"]}
    if principal == "Full Stack":
        achadas -= {"Front-end"}
    if principal:
        achadas.add(principal)
    return achadas or {frente_da_vaga(titulo, texto, catalog)}


def serve(frentes_vaga: set[str], do_perfil: set[str]) -> bool:
    """The job fits the profile's frentes: one of its frentes is wanted, or neighbors a wanted one."""
    viz = _regras()["vizinhas"]
    return any(f in do_perfil or viz.get(f, set()) & do_perfil for f in frentes_vaga)
