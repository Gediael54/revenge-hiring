"""Solides Vagas: a busca vagas.solides.com.br/vagas/<termo> traz a lista embutida no payload
do Next.js (self.__next_f.push), dentro de {"totalPages":..,"data":[...]}."""
from __future__ import annotations

import json
import logging
import re
from datetime import datetime

from ..http import pedir
from ..modelos import PLATAFORMA, Vaga

log = logging.getLogger(__name__)

URL = "https://vagas.solides.com.br/vagas/{termo}?page={pagina}"
MODALIDADE = {"remoto": "Remoto", "hibrido": "Híbrido", "híbrido": "Híbrido", "presencial": "Presencial"}


def ler_pagina(html: str) -> list[Vaga]:
    pedacos = re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)', html, re.S)
    texto = "".join(json.loads(f'"{p}"') for p in pedacos)
    inicio = texto.find('{"totalPages"')
    if inicio < 0:
        return []
    dados, _ = json.JSONDecoder().raw_decode(texto, inicio)
    vagas = []
    for j in dados.get("data", []):
        cidade = (j.get("city") or {}).get("name", "")
        uf = (j.get("state") or {}).get("code", "")
        modalidade = MODALIDADE.get((j.get("jobType") or "").lower(), j.get("jobType") or "")
        if j.get("homeOffice"):
            modalidade = "Remoto"
        criada = j.get("createdAt")
        extra = {
            "beneficios": ", ".join(b["name"] for b in j.get("benefits") or [] if b.get("name")),
            "senioridade": ", ".join(s["name"] for s in j.get("seniority") or [] if s.get("name")),
            "contrato": ", ".join(c["name"] for c in j.get("recruitmentContractType") or [] if c.get("name")),
            "skills": ", ".join(h.get("name", "") for h in j.get("hardSkills") or [] if isinstance(h, dict)),
        }
        vagas.append(
            Vaga(
                fonte="Solides",
                tipo_fonte=PLATAFORMA,
                titulo=(j.get("title") or "").strip(),
                empresa=j.get("companyName", ""),
                url=f"https://vagas.solides.com.br/vaga/{j['id']}",
                localizacao=", ".join(p for p in (cidade, uf) if p) or "Brasil",
                modalidade=modalidade,
                publicada_em=datetime.fromisoformat(criada) if criada else None,
                extra={k: v for k, v in extra.items() if v},
            )
        )
    return vagas


def coletar(cfg: dict) -> list[Vaga]:
    vistas: dict[str, Vaga] = {}
    for termo in cfg.get("termos", []):
        slug = re.sub(r"[^a-z0-9]+", "-", termo.lower()).strip("-")
        for pagina in range(1, cfg.get("paginas_por_termo", 2) + 1):
            r = pedir("GET", URL.format(termo=slug, pagina=pagina))
            if r is None:
                break
            achadas = ler_pagina(r.text)
            for v in achadas:
                vistas.setdefault(v.url, v)
            if not achadas:
                break
    log.info("Solides: %d vagas", len(vistas))
    return list(vistas.values())
