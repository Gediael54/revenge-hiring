"""Gupy: a busca pública do portal (portal.gupy.io) traz as vagas no __NEXT_DATA__ da página.

A antiga API portal.api.gupy.io/api/v1/jobs foi desligada (responde 404).
"""
from __future__ import annotations

import json
import logging
import re
from datetime import datetime
from urllib.parse import quote

from ..http import pedir
from ..modelos import PLATAFORMA, Vaga, limpar_html

log = logging.getLogger(__name__)

URL = "https://portal.gupy.io/job-search/term={termo}"
MODALIDADE = {"remote": "Remoto", "hybrid": "Híbrido", "on-site": "Presencial"}


def ler_pagina(html: str) -> list[Vaga]:
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if not m:
        return []
    dados = json.loads(m.group(1))
    lista = dados.get("props", {}).get("pageProps", {}).get("initialJobList", {}).get("data", [])
    vagas = []
    for j in lista:
        local = ", ".join(p for p in (j.get("city"), j.get("state")) if p)
        publicada = j.get("publishedDate")
        empresa = (j.get("careerPageName") or "").removeprefix("Carreiras ").strip()
        vagas.append(
            Vaga(
                fonte="Gupy",
                tipo_fonte=PLATAFORMA,
                titulo=j.get("name", ""),
                empresa=empresa,
                url=(j.get("jobUrl") or "").split("?")[0],
                localizacao=local or "Brasil",
                modalidade=MODALIDADE.get(j.get("workplaceType", ""), j.get("workplaceType", "")),
                publicada_em=datetime.fromisoformat(publicada.replace("Z", "+00:00")) if publicada else None,
                descricao=limpar_html(j.get("description", "")),
                extra={"prazo": j.get("applicationDeadline")},
            )
        )
    return vagas


def coletar(cfg: dict) -> list[Vaga]:
    vistas: dict[str, Vaga] = {}
    for termo in cfg.get("termos", []):
        r = pedir("GET", URL.format(termo=quote(termo)))
        if r is None:
            continue
        for v in ler_pagina(r.text):
            vistas.setdefault(v.url, v)
    log.info("Gupy: %d vagas", len(vistas))
    return list(vistas.values())


BOARD = "https://{slug}.gupy.io/"


def ler_board(html: str, slug: str) -> list[Vaga]:
    """Página de carreiras de uma empresa na Gupy (<slug>.gupy.io): lista completa, sem descrição nem data."""
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if not m:
        return []
    pp = json.loads(m.group(1)).get("props", {}).get("pageProps", {})
    empresa = (pp.get("careerPage") or {}).get("name") or slug
    vagas = []
    for j in pp.get("jobs") or []:
        if j.get("type") == "vacancy_type_talent_pool":
            continue
        lugar = j.get("workplace") or {}
        end = lugar.get("address") or {}
        vagas.append(
            Vaga(
                fonte=f"Gupy ({empresa})",
                tipo_fonte=PLATAFORMA,
                titulo=j.get("title", ""),
                empresa=empresa,
                url=f"https://{slug}.gupy.io/jobs/{j['id']}",
                localizacao=", ".join(p for p in (end.get("city"), end.get("stateShortName")) if p) or "Brasil",
                modalidade=MODALIDADE.get(lugar.get("workplaceType", ""), lugar.get("workplaceType", "")),
            )
        )
    return vagas


def coletar_empresas(slugs: list[str]) -> list[Vaga]:
    vagas = []
    for slug in slugs:
        r = pedir("GET", BOARD.format(slug=slug))
        if r is not None:
            vagas += ler_board(r.text, slug)
    log.info("Gupy (empresas): %d vagas", len(vagas))
    return vagas
