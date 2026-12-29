"""Jobs found by Claude with WebSearch and WebFetch: career pages and sites without an API."""

from __future__ import annotations

import logging
from collections.abc import Iterable, Mapping, Sequence
from datetime import date
from typing import Any

from app.modules.collection.daily import page_of
from app.shared.claude import ClaudeError, claude_json

from .job_ad import DIRECT, PLATFORM, JobAd

log = logging.getLogger(__name__)

SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "vagas": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "link direto da vaga (não a página de busca)"},
                    "titulo": {"type": "string"},
                    "empresa": {"type": "string"},
                    "localizacao": {"type": "string"},
                    "origem": {
                        "type": "string",
                        "description": "ex.: Remotar, Nerdin, LinkedIn Publicação, "
                        "Página de Carreiras - Accenture",
                    },
                    "portal_direto": {
                        "type": "boolean",
                        "description": "true se a vaga está no site/ATS da própria empresa",
                    },
                    "resumo": {"type": "string", "description": "o que se sabe da vaga, em poucas linhas"},
                },
                "required": ["url", "titulo", "empresa", "origem", "portal_direto"],
            },
        }
    },
    "required": ["vagas"],
}


def _job_ads(items: Iterable[Mapping[str, Any]]) -> list[JobAd]:
    jobs = []
    for i in items:
        if not i.get("url", "").startswith("http"):
            continue
        jobs.append(
            JobAd(
                source=i.get("origem") or "Busca web",
                source_type=DIRECT if i.get("portal_direto") else PLATFORM,
                title=i.get("titulo", ""),
                company=i.get("empresa", ""),
                url=i["url"],
                location=i.get("localizacao", ""),
                description=i.get("resumo", ""),
                extra={"via_web": True},
            )
        )
    return jobs


def _read_pages(pages: Sequence[dict[str, Any]]) -> list[JobAd]:
    listed = "\n".join(f"- {p['empresa']}: {p['url']}" for p in pages)
    prompt = f"""Abra cada página de carreiras abaixo com WebFetch e liste TODAS as vagas abertas que aparecem nela,
com o link direto de cada vaga (se a vaga não tiver link próprio, use a URL da página com a âncora da vaga).
Se a página tiver busca ou filtro, prefira as vagas no Brasil ou remotas. Não filtre por área: o filtro é
feito depois. Origem = "Página de Carreiras - <Empresa>", portal_direto = true.

{listed}
"""  # noqa: E501 - the prompt's own lines
    return _job_ads(claude_json(prompt, SCHEMA, tools=["WebFetch", "WebSearch"]).get("vagas", []))


def career_pages(
    pages: list[dict[str, Any]], per_call: int = 5, errors: dict[str, str] | None = None
) -> list[JobAd]:
    """Reads the pages in batches (a few a call, for Claude to open all of them).

    In a batch Claude sometimes skips a page without saying so: a page that gave no job is read again, alone.

    errors: when given, receives {page url: error} for the pages Claude could not read."""
    jobs: list[JobAd] = []
    failed: dict[str, str] = {}

    def read(batch: Sequence[dict[str, Any]]) -> None:
        try:
            jobs.extend(_read_pages(batch))
        except ClaudeError as e:
            log.warning("career pages %s: %s", [p["empresa"] for p in batch], e)
            failed.update({p["url"]: "o Claude não conseguiu ler a página" for p in batch})
        else:
            for p in batch:
                failed.pop(p["url"], None)

    for i in range(0, len(pages), per_call):
        read(pages[i : i + per_call])
    seen = {p["url"] for v in jobs if (p := page_of(v, pages))}
    empty = [p for p in pages if p["url"] not in seen]
    before = len(jobs)
    for p in empty:
        read([p])
    log.info("Career pages: %d jobs; %d pages read again gave %d", len(jobs), len(empty), len(jobs) - before)
    if errors is not None:
        errors.update(failed)
    return jobs


def open_search(cfg: Mapping[str, Any], pref: Mapping[str, Any] | None = None) -> list[JobAd]:
    """The jobs Claude finds on the web for what the profile wants."""
    pref = pref or {}
    work_modes = ", ".join(pref.get("modalidades") or ["remoto, híbrido ou presencial"])
    if not cfg.get("habilitada", True):
        return []
    today = date.today().strftime("%d/%m/%Y")
    prompt = f"""Hoje é {today}. Pesquise na web vagas ABERTAS para quem mora no Brasil, modalidade: {work_modes},
publicadas nos últimos 3 dias, priorizando as das últimas 24 horas, para estes cargos: {pref.get("cargos", "")}
Não inclua: {pref.get("nao_quero", "")}

Cubra duas frentes:
1. Portais de carreira das empresas (inclusive Workday, SuccessFactors, SmartRecruiters, Ashby, Breezy, Greenhouse, Lever):
   {", ".join(cfg.get("empresas_prioritarias", []))} e outras de tecnologia, saúde, varejo e finanças no Brasil.
2. Sites de vagas e publicações: {", ".join(cfg.get("sites", []))}. Para posts do LinkedIn, use buscas como
   site:linkedin.com/posts "vaga" "engenheiro de dados".

Regras:
- Só inclua vagas com link direto para a vaga (não páginas de resultado de busca).
- Não invente vagas nem links: inclua apenas o que você encontrou e conseguiu confirmar.
- Faça quantas buscas forem necessárias; não há limite de quantidade de vagas.
"""  # noqa: E501 - the prompt's own lines
    try:
        r = claude_json(prompt, SCHEMA, tools=["WebSearch", "WebFetch"], timeout_seconds=1800)
    except ClaudeError as e:
        log.warning("web search: %s", e)
        return []
    jobs = _job_ads(r.get("vagas", []))
    log.info("Web search: %d jobs", len(jobs))
    return jobs
