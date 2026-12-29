"""Descoberta pelo Claude com WebSearch/WebFetch: sites sem API e páginas de carreira."""
from __future__ import annotations

import logging
from datetime import date

from app.modules.collection.daily import page_of
from ..llm import ErroLLM, claude_json
from app.modules.collection.sources.job_ad import DIRECT, JobAd, PLATFORM

log = logging.getLogger(__name__)

SCHEMA = {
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
                    "origem": {"type": "string", "description": "ex.: Remotar, Nerdin, LinkedIn Publicação, Página de Carreiras - Accenture"},
                    "portal_direto": {"type": "boolean", "description": "true se a vaga está no site/ATS da própria empresa"},
                    "resumo": {"type": "string", "description": "o que se sabe da vaga, em poucas linhas"},
                },
                "required": ["url", "titulo", "empresa", "origem", "portal_direto"],
            },
        }
    },
    "required": ["vagas"],
}


def _para_vagas(itens: list[dict]) -> list[JobAd]:
    vagas = []
    for i in itens:
        if not i.get("url", "").startswith("http"):
            continue
        vagas.append(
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
    return vagas


def _read_pages(pages: list[dict]) -> list[JobAd]:
    lista = "\n".join(f"- {p['empresa']}: {p['url']}" for p in pages)
    prompt = f"""Abra cada página de carreiras abaixo com WebFetch e liste TODAS as vagas abertas que aparecem nela,
com o link direto de cada vaga (se a vaga não tiver link próprio, use a URL da página com a âncora da vaga).
Se a página tiver busca ou filtro, prefira as vagas no Brasil ou remotas. Não filtre por área: o filtro é
feito depois. Origem = "Página de Carreiras - <Empresa>", portal_direto = true.

{lista}
"""
    return _para_vagas(claude_json(prompt, SCHEMA, ferramentas=["WebFetch", "WebSearch"]).get("vagas", []))


def paginas_carreira(paginas: list[dict], por_chamada: int = 5, erros: dict[str, str] | None = None) -> list[JobAd]:
    """Lê as páginas em lotes (poucas por chamada, para o Claude abrir todas com calma).

    In a batch Claude sometimes skips a page without saying so: a page that gave no job is read again, alone.

    erros: when given, receives {page url: error} for the pages Claude could not read."""
    vagas: list[JobAd] = []
    failed: dict[str, str] = {}

    def read(pages: list[dict]) -> None:
        try:
            vagas.extend(_read_pages(pages))
        except ErroLLM as e:
            log.warning("páginas de carreira %s: %s", [p["empresa"] for p in pages], e)
            failed.update({p["url"]: "o Claude não conseguiu ler a página" for p in pages})
        else:
            for p in pages:
                failed.pop(p["url"], None)

    for i in range(0, len(paginas), por_chamada):
        read(paginas[i : i + por_chamada])
    seen = {p["url"] for v in vagas if (p := page_of(v, paginas))}
    empty = [p for p in paginas if p["url"] not in seen]
    before = len(vagas)
    for p in empty:
        read([p])
    log.info("Páginas de carreira: %d vagas; %d páginas relidas deram %d", len(vagas), len(empty), len(vagas) - before)
    if erros is not None:
        erros.update(failed)
    return vagas


def busca_aberta(cfg: dict, pref: dict | None = None) -> list[JobAd]:
    pref = pref or {}
    modalidades = ", ".join(pref.get("modalidades") or ["remoto, híbrido ou presencial"])
    if not cfg.get("habilitada", True):
        return []
    hoje = date.today().strftime("%d/%m/%Y")
    prompt = f"""Hoje é {hoje}. Pesquise na web vagas ABERTAS para quem mora no Brasil, modalidade: {modalidades},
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
"""
    try:
        r = claude_json(prompt, SCHEMA, ferramentas=["WebSearch", "WebFetch"], tempo_max=1800)
    except ErroLLM as e:
        log.warning("busca web: %s", e)
        return []
    vagas = _para_vagas(r.get("vagas", []))
    log.info("Busca web: %d vagas", len(vagas))
    return vagas
