"""Portais de carreira próprios de grandes empresas que expõem JSON público.

Cada função foi conferida com curl em 15/12/2026. Se um portal mudar, a função devolve lista vazia
e registra no log; as outras fontes seguem.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from ..http import SourceDown, get_json, pedir, require_json
from ..modelos import PORTAL_DIRETO, Vaga, limpar_html

log = logging.getLogger(__name__)

MODALIDADE_EIGHTFOLD = {"remote_local": "Remoto", "remote": "Remoto", "hybrid": "Híbrido", "onsite": "Presencial"}


def eightfold(sites: list[dict], termos: list[str]) -> list[Vaga]:
    """Eightfold PCSX (Mercado Livre, Microsoft). site = {empresa, host, dominio}."""
    vagas: dict[str, Vaga] = {}
    for s in sites:
        for termo in termos:
            dados = get_json(
                f"https://{s['host']}/api/pcsx/search",
                params={"domain": s["dominio"], "query": termo, "location": "Brazil", "start": 0},
            )
            for p in ((dados or {}).get("data") or {}).get("positions") or []:
                url = f"https://{s['host']}/careers/job/{p['id']}"
                ts = p.get("postedTs")
                vagas.setdefault(
                    url,
                    Vaga(
                        fonte=f"Portal {s['empresa']}",
                        tipo_fonte=PORTAL_DIRETO,
                        titulo=p.get("name", ""),
                        empresa=s["empresa"],
                        url=url,
                        localizacao="; ".join(p.get("locations") or []),
                        modalidade=MODALIDADE_EIGHTFOLD.get(p.get("workLocationOption") or "", ""),
                        publicada_em=datetime.fromtimestamp(int(ts), timezone.utc) if ts else None,
                        extra={"eightfold": (s["host"], s["dominio"], p["id"])},
                    ),
                )
    log.info("Eightfold: %d vagas", len(vagas))
    return list(vagas.values())


def eightfold_completar(vaga: Vaga) -> None:
    host, dominio, pid = vaga.extra["eightfold"]
    dados = get_json(f"https://{host}/api/pcsx/position_details", params={"position_id": pid, "domain": dominio})
    vaga.descricao = limpar_html(((dados or {}).get("data") or {}).get("jobDescription", ""))


def amazon(termos: list[str]) -> list[Vaga]:
    vagas: dict[str, Vaga] = {}
    for termo in termos:
        dados = get_json(
            "https://www.amazon.jobs/en/search.json",
            params={"normalized_country_code[]": "BRA", "result_limit": 50, "offset": 0, "base_query": termo},
        )
        for j in (dados or {}).get("jobs", []):
            url = "https://www.amazon.jobs" + j.get("job_path", "")
            try:
                data = datetime.strptime(j.get("posted_date", ""), "%B %d, %Y")
            except ValueError:
                data = None
            texto = "\n".join(
                f"{t}:\n{limpar_html(j.get(c, ''))}"
                for t, c in (("Descrição", "description"), ("Requisitos", "basic_qualifications"), ("Desejável", "preferred_qualifications"))
                if j.get(c)
            )
            vagas.setdefault(
                url,
                Vaga(
                    fonte="Portal Amazon",
                    tipo_fonte=PORTAL_DIRETO,
                    titulo=j.get("title", ""),
                    empresa="Amazon",
                    url=url,
                    localizacao=j.get("normalized_location", ""),
                    publicada_em=data,
                    descricao=texto,
                ),
            )
    log.info("Amazon: %d vagas", len(vagas))
    return list(vagas.values())


def capgemini() -> list[Vaga]:
    vagas = []
    for pagina in range(1, 6):
        # the API the public page calls (https://www.capgemini.com/br-pt/jobs/); the old one answers 403 (2026-12-28)
        dados = (require_json if pagina == 1 else get_json)(
            "https://cg-jobstream-api.azurewebsites.net/api/job-search",
            tentativas=2,
            params={"country_code": "br-pt", "size": 50, "page": pagina},
        )
        lote = (dados or {}).get("data") or []
        for j in lote:
            vagas.append(
                Vaga(
                    fonte="Portal Capgemini",
                    tipo_fonte=PORTAL_DIRETO,
                    titulo=j.get("title", ""),
                    empresa="Capgemini",
                    url=j.get("apply_job_url", ""),
                    localizacao=j.get("location", ""),
                    publicada_em=_iso(j.get("indexed_at")),
                    descricao=j.get("description_stripped") or limpar_html(j.get("description", "")),
                )
            )
        if len(lote) < 50:
            break
    log.info("Capgemini: %d vagas", len(vagas))
    return vagas


def ibm() -> list[Vaga]:
    corpo = {
        "appId": "careers", "scopes": ["careers2"], "query": {"bool": {"must": []}},
        "post_filter": {"term": {"field_keyword_05": "Brazil"}}, "size": 100, "from": 0, "lang": "zz",
        "sm": {"query": "", "lang": "zz"}, "_source": ["_id", "title", "url", "field_keyword_19", "description"],
    }
    r = pedir("POST", "https://www-api.ibm.com/search/api/v2", json=corpo)
    if r is None:
        raise SourceDown("sem resposta de www-api.ibm.com")
    vagas = []
    for h in (r.json().get("hits") or {}).get("hits", []):
        j = h.get("_source", {})
        vagas.append(
            Vaga(
                fonte="Portal IBM",
                tipo_fonte=PORTAL_DIRETO,
                titulo=j.get("title", ""),
                empresa="IBM",
                url=j.get("url", ""),
                localizacao=j.get("field_keyword_19", ""),
                descricao=limpar_html(j.get("description", "")),
            )
        )
    log.info("IBM: %d vagas", len(vagas))
    return vagas


def _iso(texto):
    from ..modelos import data_iso

    return data_iso(texto)
