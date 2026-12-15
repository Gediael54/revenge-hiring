"""LinkedIn sem login, pelas páginas públicas (jobs-guest) que o site serve a visitantes.

Não usa conta nem cookie: a sua conta pessoal nunca entra em risco. O LinkedIn limita
visitantes (HTTP 429); por isso há pausas entre requisições e nova tentativa com espera.
Posts do feed (linkedin.com/posts) exigem login e ficam com a busca web do Claude.
"""
from __future__ import annotations

import logging
import random
import re
import time
from datetime import datetime
from html import unescape
from urllib.parse import urlencode

from ..http import pedir
from ..modelos import PLATAFORMA, Vaga, limpar_html

log = logging.getLogger(__name__)

BUSCA = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
DETALHE = "https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{id}"


def _texto(trecho: str, classe: str) -> str:
    m = re.search(r'class="[^"]*\b%s\b[^"]*"[^>]*>(.*?)</' % re.escape(classe), trecho, re.S)
    return unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip() if m else ""


def ler_cartoes(html: str) -> list[Vaga]:
    vagas = []
    for bloco in html.split('data-entity-urn="urn:li:jobPosting:')[1:]:
        id_vaga = re.match(r"\d+", bloco)
        if not id_vaga:
            continue
        titulo = _texto(bloco, "base-search-card__title")
        empresa = _texto(bloco, "base-search-card__subtitle")
        local = _texto(bloco, "job-search-card__location")
        data = re.search(r'datetime="(\d{4}-\d{2}-\d{2})"', bloco)
        vagas.append(
            Vaga(
                fonte="LinkedIn Vagas",
                tipo_fonte=PLATAFORMA,
                titulo=titulo,
                empresa=empresa,
                url=f"https://www.linkedin.com/jobs/view/{id_vaga.group(0)}",
                localizacao=local,
                publicada_em=datetime.fromisoformat(data.group(1)) if data else None,
                extra={"linkedin_id": id_vaga.group(0)},
            )
        )
    return vagas


def ler_detalhe(html: str) -> tuple[str, dict]:
    m = re.search(r'class="show-more-less-html__markup[^"]*"[^>]*>(.*?)</div>', html, re.S)
    descricao = limpar_html(m.group(1)) if m else ""
    criterios = {}
    for nome, valor in re.findall(
        r'description__job-criteria-subheader">\s*(.*?)\s*</h3>.*?description__job-criteria-text[^>]*>\s*(.*?)\s*</span>',
        html,
        re.S,
    ):
        criterios[unescape(nome.strip())] = unescape(valor.strip())
    return descricao, criterios


def _pausa(cfg) -> None:
    a, b = cfg.get("pausa_segundos", [2, 5])
    time.sleep(random.uniform(a, b))


def coletar(cfg: dict) -> list[Vaga]:
    vistas: dict[str, Vaga] = {}
    for termo in cfg.get("termos", []):
        for pagina in range(cfg.get("paginas_por_termo", 1)):
            params = {
                "keywords": termo,
                "geoId": cfg.get("geo_id", 106057199),
                "f_TPR": f"r{cfg.get('periodo_segundos', 86400)}",
                "start": pagina * 25,
            }
            if cfg.get("so_remoto"):
                params["f_WT"] = 2
            r = pedir("GET", f"{BUSCA}?{urlencode(params)}")
            _pausa(cfg)
            if r is None or not r.text.strip():
                break
            cartoes = ler_cartoes(r.text)
            for v in cartoes:
                if cfg.get("so_remoto"):
                    v.modalidade = "Remoto"
                vistas.setdefault(v.extra["linkedin_id"], v)
            if len(cartoes) < 25:
                break
    log.info("LinkedIn: %d vagas nos cartões", len(vistas))
    return list(vistas.values())


def completar(vaga: Vaga, cfg: dict) -> None:
    """Busca a descrição completa; chamada só para vagas que passaram no filtro."""
    r = pedir("GET", DETALHE.format(id=vaga.extra["linkedin_id"]))
    _pausa(cfg)
    if r is None:
        return
    descricao, criterios = ler_detalhe(r.text)
    vaga.descricao = descricao
    if criterios:
        vaga.extra["criterios"] = criterios
