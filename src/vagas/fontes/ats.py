"""Sistemas de recrutamento com API pública: Greenhouse, Lever, Ashby, SmartRecruiters e Workday.

Todas são "portal direto": a vaga vem do próprio sistema da empresa.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from ..http import get_json, pedir
from ..modelos import PORTAL_DIRETO, Vaga, data_iso, limpar_html

log = logging.getLogger(__name__)



def greenhouse(boards: list[str]) -> list[Vaga]:
    vagas = []
    for board in boards:
        dados = get_json(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true")
        if not dados:
            continue
        empresa = board
        for j in dados.get("jobs", []):
            empresa = j.get("company_name") or empresa
            vagas.append(
                Vaga(
                    fonte=f"Greenhouse ({empresa})",
                    tipo_fonte=PORTAL_DIRETO,
                    titulo=j.get("title", ""),
                    empresa=empresa,
                    url=j.get("absolute_url", ""),
                    localizacao=(j.get("location") or {}).get("name", ""),
                    publicada_em=data_iso(j.get("first_published") or j.get("updated_at")),
                    descricao=limpar_html(j.get("content", "")),
                )
            )
    log.info("Greenhouse: %d vagas", len(vagas))
    return vagas


def lever(empresas: list[str]) -> list[Vaga]:
    vagas = []
    for nome in empresas:
        dados = get_json(f"https://api.lever.co/v0/postings/{nome}?mode=json")
        if not isinstance(dados, list):
            continue
        for j in dados:
            cat = j.get("categories") or {}
            listas = "\n".join(f"{l.get('text')}:\n{limpar_html(l.get('content', ''))}" for l in j.get("lists", []))
            criada = j.get("createdAt")
            vagas.append(
                Vaga(
                    fonte=f"Lever ({nome})",
                    tipo_fonte=PORTAL_DIRETO,
                    titulo=j.get("text", ""),
                    empresa=nome,
                    url=j.get("hostedUrl", ""),
                    localizacao=", ".join(cat.get("allLocations") or [cat.get("location", "")]),
                    modalidade=j.get("workplaceType", ""),
                    publicada_em=datetime.fromtimestamp(criada / 1000, timezone.utc) if criada else None,
                    descricao="\n".join(p for p in (j.get("descriptionPlain"), listas, j.get("additionalPlain")) if p),
                )
            )
    log.info("Lever: %d vagas", len(vagas))
    return vagas


def ashby(orgs: list[str]) -> list[Vaga]:
    vagas = []
    for org in orgs:
        dados = get_json(f"https://api.ashbyhq.com/posting-api/job-board/{org}?includeCompensation=true")
        if not dados:
            continue
        for j in dados.get("jobs", []):
            if j.get("isListed") is False:
                continue
            locais = [j.get("location", "")] + [s.get("location", "") for s in j.get("secondaryLocations", [])]
            vagas.append(
                Vaga(
                    fonte=f"Ashby ({org})",
                    tipo_fonte=PORTAL_DIRETO,
                    titulo=j.get("title", ""),
                    empresa=org,
                    url=j.get("jobUrl", ""),
                    localizacao=", ".join(l for l in locais if l),
                    modalidade=j.get("workplaceType", "") or ("Remote" if j.get("isRemote") else ""),
                    publicada_em=data_iso(j.get("publishedAt")),
                    descricao=j.get("descriptionPlain", ""),
                    extra={"remuneracao": (j.get("compensation") or {}).get("compensationTierSummary")},
                )
            )
    log.info("Ashby: %d vagas", len(vagas))
    return vagas


def smartrecruiters(empresas: list[str]) -> list[Vaga]:
    vagas = []
    for emp in empresas:
        dados = get_json(f"https://api.smartrecruiters.com/v1/companies/{emp}/postings?country=br&limit=100")
        if not dados:
            continue
        for j in dados.get("content", []):
            loc = j.get("location") or {}
            vagas.append(
                Vaga(
                    fonte=f"SmartRecruiters ({emp})",
                    tipo_fonte=PORTAL_DIRETO,
                    titulo=j.get("name", ""),
                    empresa=(j.get("company") or {}).get("name", emp),
                    url=f"https://jobs.smartrecruiters.com/{emp}/{j.get('id')}",
                    localizacao=", ".join(p for p in (loc.get("city"), loc.get("region"), "Brasil") if p),
                    modalidade="Remote" if loc.get("remote") else ("Hybrid" if loc.get("hybrid") else ""),
                    publicada_em=data_iso(j.get("releasedDate")),
                    extra={"detalhe": f"https://api.smartrecruiters.com/v1/companies/{emp}/postings/{j.get('id')}"},
                )
            )
    log.info("SmartRecruiters: %d vagas", len(vagas))
    return vagas


def smartrecruiters_completar(vaga: Vaga) -> None:
    dados = get_json(vaga.extra["detalhe"])
    if not dados:
        return
    secoes = (dados.get("jobAd") or {}).get("sections") or {}
    vaga.descricao = "\n".join(
        f"{s.get('title', '')}\n{limpar_html(s.get('text', ''))}" for s in secoes.values() if isinstance(s, dict)
    )


def workday(sites: list[dict], termos: list[str]) -> list[Vaga]:
    vagas: dict[str, Vaga] = {}
    for s in sites:
        base = f"https://{s['host']}/wday/cxs/{s['tenant']}/{s['site']}"
        # alguns sites (ex.: PwC) não acham nada com "<termo> Brazil": eles têm buscas próprias no config
        buscas = s.get("buscas") or [f"{t} Brazil" for t in termos]
        for busca in buscas:
            corpo = {"appliedFacets": {}, "limit": 20, "offset": 0, "searchText": busca}
            r = pedir("POST", f"{base}/jobs", json=corpo)
            if r is None:
                continue
            for j in r.json().get("jobPostings", []):
                caminho = j.get("externalPath", "")
                url = f"https://{s['host']}/{s['site']}{caminho}"
                vagas.setdefault(
                    url,
                    Vaga(
                        fonte=f"Workday ({s['empresa']})",
                        tipo_fonte=PORTAL_DIRETO,
                        titulo=j.get("title", ""),
                        empresa=s["empresa"],
                        url=url,
                        localizacao=j.get("locationsText", ""),
                        extra={"detalhe": f"{base}{caminho}", "postado": j.get("postedOn")},
                    ),
                )
    log.info("Workday: %d vagas", len(vagas))
    return list(vagas.values())


def workday_completar(vaga: Vaga) -> None:
    dados = get_json(vaga.extra["detalhe"])
    info = (dados or {}).get("jobPostingInfo") or {}
    vaga.descricao = limpar_html(info.get("jobDescription", ""))
    vaga.localizacao = info.get("location", vaga.localizacao)
    vaga.publicada_em = data_iso(info.get("startDate")) or vaga.publicada_em


def workable(contas: list[str]) -> list[Vaga]:
    """Endpoint do widget público (o que as empresas embutem no site).

    Não use a busca /api/v3/accounts/<x>/jobs em massa: a Workable bloqueia o IP por 24h.
    """
    vagas = []
    for conta in contas:
        dados = get_json(f"https://apply.workable.com/api/v1/widget/accounts/{conta}?details=true")
        if not dados:
            continue
        empresa = dados.get("name") or conta
        for j in dados.get("jobs", []):
            locais = j.get("locations") or [{"country": j.get("country"), "city": j.get("city")}]
            local = "; ".join(", ".join(p for p in (l.get("city"), l.get("country")) if p) for l in locais)
            vagas.append(
                Vaga(
                    fonte=f"Workable ({empresa})",
                    tipo_fonte=PORTAL_DIRETO,
                    titulo=j.get("title", ""),
                    empresa=empresa,
                    url=j.get("url") or j.get("shortlink", ""),
                    localizacao=local,
                    modalidade="Remote" if str(j.get("telecommuting")).lower() == "true" else "",
                    publicada_em=data_iso(j.get("published_on")),
                    descricao=limpar_html(j.get("description", "")),
                )
            )
    log.info("Workable: %d vagas", len(vagas))
    return vagas


def recruitee(empresas: list[str]) -> list[Vaga]:
    vagas = []
    for emp in empresas:
        dados = get_json(f"https://{emp}.recruitee.com/api/offers/")
        if not dados:
            continue
        for j in dados.get("offers", []):
            vagas.append(
                Vaga(
                    fonte=f"Recruitee ({j.get('company_name') or emp})",
                    tipo_fonte=PORTAL_DIRETO,
                    titulo=j.get("title", ""),
                    empresa=j.get("company_name") or emp,
                    url=j.get("careers_url", ""),
                    localizacao=", ".join(p for p in (j.get("city"), j.get("country")) if p),
                    modalidade="Remote" if j.get("remote") else ("Hybrid" if j.get("hybrid") else ""),
                    publicada_em=data_iso(j.get("published_at")),
                    descricao=limpar_html((j.get("description") or "") + "\n" + (j.get("requirements") or "")),
                )
            )
    log.info("Recruitee: %d vagas", len(vagas))
    return vagas
