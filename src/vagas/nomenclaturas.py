"""Catálogo de nomenclaturas de cargo e palavras-chave de ATS (config/nomenclaturas.yaml).

As áreas listadas em `areas_padrao` no config/fontes.yaml têm seus `termos_busca` somados às fontes
que buscam por palavra-chave. `palavras_chave(areas)` serve ao prompt do currículo.
"""
from __future__ import annotations

import logging
from pathlib import Path

import yaml

from .perfis import somar_termos

log = logging.getLogger(__name__)

CAMINHO = Path(__file__).resolve().parents[2] / "config" / "nomenclaturas.yaml"


def carregar(caminho: Path | str | None = None) -> dict[str, dict]:
    """Áreas do catálogo ({chave: {titulos, palavras_chave, termos_busca, ...}}); {} se o arquivo não existe."""
    caminho = Path(caminho) if caminho else CAMINHO
    if not caminho.exists():
        return {}
    dados = yaml.safe_load(caminho.read_text(encoding="utf-8")) or {}
    return dados.get("areas") or {}


def _juntar(campo: str, areas: list[str], catalogo: dict[str, dict] | None) -> list[str]:
    """Junta um campo das áreas pedidas, na ordem, sem repetir (ignorando caixa). Área desconhecida é ignorada."""
    catalogo = carregar() if catalogo is None else catalogo
    vistos: dict[str, str] = {}
    for area in areas or []:
        if area not in catalogo:
            log.warning("área desconhecida em nomenclaturas: %s", area)
            continue
        for termo in catalogo[area].get(campo) or []:
            vistos.setdefault(str(termo).casefold(), str(termo))
    return list(vistos.values())


def termos_busca(areas: list[str], catalogo: dict[str, dict] | None = None) -> list[str]:
    return _juntar("termos_busca", areas, catalogo)


def titulos(areas: list[str], catalogo: dict[str, dict] | None = None) -> list[str]:
    return _juntar("titulos", areas, catalogo)


def palavras_chave(areas: list[str], catalogo: dict[str, dict] | None = None) -> list[str]:
    """Palavras-chave de ATS das áreas, sem repetição. Ex.: palavras_chave(["engenharia_de_dados"])."""
    return _juntar("palavras_chave", areas, catalogo)


def juntar_areas(cfg: dict, catalogo: dict[str, dict] | None = None) -> dict:
    """Soma os termos_busca das áreas em cfg['areas_padrao'] às fontes por palavra-chave.

    Sem `areas_padrao` ou sem o catálogo, devolve o cfg como veio.
    """
    areas = cfg.get("areas_padrao") or []
    if not areas:
        return cfg
    return somar_termos(cfg, termos_busca(areas, catalogo))
