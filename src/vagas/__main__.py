"""Busca diária de vagas para todos os perfis ativos.

    python -m vagas                                  # completo: perfis e vagas no Supabase
    python -m vagas --seco --perfil perfil.md        # não grava no banco: PDFs e linhas em ./saida
    python -m vagas --so-coletar                     # só lista o que as fontes trazem, sem Claude
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import re
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path

import yaml

from app.modules.jobs import Labeler

from app.modules.resumes import pdf
from app.modules.enrichment import EnrichedJob, SearchProfile, engines, enrich, translations, triage, write_parts
from app.modules.matching import DEFAULT_THRESHOLD, MatchDecision, MatchSettings
from app.shared import claude
from app.shared.claude import ClaudeError
from app.modules.collection import daily, health
from app.modules.collection.base_sites import base_sites
from app.modules.collection.sources import ats, companies, gupy, inhire, linkedin, solides, web_search
from app.modules.collection.sources.job_ad import JobAd
from app.modules.collection.search_terms import with_area_terms, with_terms

log = logging.getLogger("vagas")
RAIZ = Path(__file__).resolve().parents[2]

TODAS_AS_FONTES = (
    "linkedin", "gupy", "solides", "greenhouse", "lever", "ashby", "smartrecruiters", "workday", "inhire",
    "workable", "recruitee", "eightfold", "amazon", "capgemini", "ibm", "carreiras", "web",
)
SEM_CLAUDE = set(TODAS_AS_FONTES) - {"carreiras", "web"}

# Where Claude is used (config/fontes.yaml, block "ai"). Missing keys keep the AI path.
AI_DEFAULTS = {"decision": True, "triage": True, "enrichment": True, "about_me": True, "resume": True,
               "fallback": True}
# "ai" part names -> keys of enrichment.SCHEMA
_PART_KEYS = {"about_me": "sobre_mim", "resume": "curriculo"}


def ai_settings(cfg: dict) -> dict:
    ai = dict(AI_DEFAULTS)
    ai.update({k: bool(v) for k, v in (cfg.get("ai") or {}).items() if k in AI_DEFAULTS})
    return ai


def match_threshold(cfg: dict) -> int:
    return int((cfg.get("engines") or {}).get("match_threshold", DEFAULT_THRESHOLD))


def enrich_job(p: SearchProfile, v: JobAd, ai: dict | None = None, match: MatchSettings | None = None,
               manual: bool = False) -> EnrichedJob:
    """One job for one profile, with Claude or the deterministic engines per step (see docs/engines.md), plus the
    deterministic 'competencias_vaga' (asked skills, have/missing) on every path."""
    ai, match = ai or AI_DEFAULTS, match or MatchSettings()
    e = _enrich_job(p, v, ai, match, manual)
    if not ai.get("decision", True):
        _engine_decides(e, p, match)
    if e.data.get("competencias_vaga") is None:
        e.data["competencias_vaga"] = engines.job_skills_for(v, p)
    return e


def _engine_decides(e: EnrichedJob, p: SearchProfile, match: MatchSettings) -> None:
    """With ai.decision false the engine's verdict is final, whoever wrote the fields: Claude's opinion on the
    match is replaced by the engine's rule, reason and score. A job Claude found closed stays closed."""
    d = engines.decide(e.job, p, match=match)
    e.data.update(aderente=d.is_match, motivo=d.reason, match_rule=d.rule, match_score=d.score)


def _enrich_job(p: SearchProfile, v: JobAd, ai: dict, match: MatchSettings, manual: bool) -> EnrichedJob:
    """Profiles the engines cannot read (neither "Meu Perfil" nor its text) always take the full Claude path."""
    deterministic = {key for part, key in _PART_KEYS.items() if not ai[part]}
    if ai["enrichment"] and not deterministic:
        return enrich(v, p.text, p.preferences)
    if p.base is None:
        log.info("[%s] nothing the engines can read in the profile: %s goes fully through Claude", p.label, v.url)
        return enrich(v, p.text, p.preferences)
    if ai["enrichment"]:
        e = enrich(v, p.text, p.preferences, skip=deterministic)
        written = engines.write(v, p, e.data)
        e.data.update({k: written[k] for k in deterministic})
        return e
    e = engines.enrich_without_ai(v, p, match=match)
    ai_parts = set(_PART_KEYS.values()) - deterministic
    d = e.data
    if ai.get("fallback", True) and engines.needs_claude(v, p, d):
        ai_parts = set(_PART_KEYS.values())
    # Claude only writes for jobs that will be shown (or that the person added by hand)
    if ai_parts and (manual or (d["aderente"] and d["vaga_aberta"])):
        try:
            escritos = write_parts(v, p.text, p.preferences, ai_parts, d)
            d.update({k: escritos[k] for k in ai_parts if escritos.get(k)})
        except ClaudeError as erro:
            log.warning("[%s] Claude failed writing %s for %s; keeping the engines' version: %s",
                        p.label, ", ".join(sorted(ai_parts)), v.url, erro)
    return e


def coletar(cfg: dict, fontes: set[str] | None, perfis: list[SearchProfile],
            report: dict[str, daily.SourceResult] | None = None) -> list[JobAd]:
    """Runs the chosen sources in parallel. Each job is tagged with its source (JobAd.extra["_source"]); `report`
    receives one result per configured source (and per career page): how many jobs came back, or the error."""
    paginas = cfg.get("paginas_carreira", [])
    erros_paginas: dict[str, str] = {}
    tarefas = {
        "linkedin": lambda: linkedin.collect(cfg.get("linkedin", {})),
        "gupy": lambda: gupy.collect(cfg.get("gupy", {})) + gupy.collect_companies(cfg.get("gupy", {}).get("empresas", [])),
        "greenhouse": lambda: ats.greenhouse(cfg.get("greenhouse", [])),
        "lever": lambda: ats.lever(cfg.get("lever", [])),
        "ashby": lambda: ats.ashby(cfg.get("ashby", [])),
        "smartrecruiters": lambda: ats.smartrecruiters(cfg.get("smartrecruiters", [])),
        "inhire": lambda: inhire.collect(cfg.get("inhire", [])),
        "solides": lambda: solides.collect(cfg.get("solides", {})),
        "workable": lambda: ats.workable(cfg.get("workable", [])),
        "recruitee": lambda: ats.recruitee(cfg.get("recruitee", [])),
        "workday": lambda: ats.workday(cfg.get("workday", []), cfg.get("workday_termos", ["data"])),
        "eightfold": lambda: companies.eightfold(cfg.get("eightfold", []), cfg.get("termos_portais", ["python"])),
        "amazon": lambda: companies.amazon(cfg.get("termos_portais", ["python"])) if cfg.get("amazon") else [],
        "capgemini": lambda: companies.capgemini() if cfg.get("capgemini") else [],
        "ibm": lambda: companies.ibm() if cfg.get("ibm") else [],
        "carreiras": lambda: web_search.career_pages(paginas, errors=erros_paginas),
        # uma busca web por perfil: cada um procura cargos diferentes
        "web": lambda: [v for p in perfis for v in web_search.open_search(cfg.get("busca_web", {}), p.preferences)],
    }
    escolhidas = {k: f for k, f in tarefas.items() if not fontes or k in fontes}
    vagas: list[JobAd] = []
    if not escolhidas:
        return vagas
    resultados: dict[str, daily.SourceResult] = {}
    with ThreadPoolExecutor(max_workers=len(escolhidas)) as pool:
        futuros = {pool.submit(f): nome for nome, f in escolhidas.items()}
        for fut in as_completed(futuros):
            nome = futuros[fut]
            try:
                lote = fut.result()
            except Exception as erro:  # uma fonte fora do ar não derruba as outras
                log.exception("fonte %s falhou", nome)
                resultados[nome] = daily.SourceResult(nome, error=str(erro)[:300] or type(erro).__name__)
                continue
            for v in lote:
                v.extra[daily.SOURCE] = nome
            resultados[nome] = daily.SourceResult(nome, found=len(lote))
            vagas += lote
    if report is not None:
        report.update({k: r for k, r in resultados.items() if daily.configured(cfg, k, len(perfis))})
        if "carreiras" in report:
            # each page is alerted on its own; the family row only keeps the total (and a crash of the whole task)
            report["carreiras"].alert_on_zero = False
            if not report["carreiras"].error:
                report.update(daily.page_results(paginas, [v for v in vagas if daily.source_of(v) == "carreiras"],
                                                      erros_paginas))
    return vagas


def _completar(v: JobAd, cfg: dict) -> None:
    try:
        if v.source.startswith("LinkedIn") and not v.description:
            linkedin.complete(v, cfg.get("linkedin", {}))
        elif v.source.startswith("SmartRecruiters"):
            ats.complete_smartrecruiters(v)
        elif v.source.startswith("Workday"):
            ats.complete_workday(v)
        elif v.source.startswith("InHire"):
            inhire.complete(v)
        elif "eightfold" in v.extra:
            companies.complete_eightfold(v)
    except Exception:
        log.exception("não consegui a descrição de %s", v.url)


def completar_descricoes(vagas: list[JobAd], cfg: dict) -> None:
    """Busca o detalhe das vagas. LinkedIn vai em fila (pausas contra bloqueio); o resto em paralelo."""
    vagas = [v for v in vagas if not v.extra.get("_completada")]
    for v in vagas:
        v.extra["_completada"] = True
    fila = [v for v in vagas if v.source.startswith("LinkedIn")]
    outras = [v for v in vagas if not v.source.startswith("LinkedIn")]
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(lambda v: _completar(v, cfg), outras))
    for v in fila:
        _completar(v, cfg)


def selecionar(perfil: SearchProfile, brutas: list[JobAd], ja: tuple[set[str], set[str]], cfg: dict, limite: int | None,
               janela: daily.Window | None = None) -> list[JobAd]:
    """Vagas novas do perfil: passam no filtro, não estão no banco, mais recentes primeiro, até o limite.

    janela: the run's collection window (docs/plan.md step 12); without it (runs without the database) the profile
    filter's dias_max decides and jobs without a date pass."""
    recente = janela.allows if janela else perfil.job_filter.is_recent
    links, chaves = set(ja[0]), set(ja[1])
    excluir = re.compile(cfg["empresas_excluir"], re.I) if cfg.get("empresas_excluir") else None
    novas = []
    for v in brutas:
        if not v.url or not perfil.job_filter.accepts(v) or (v.published_at and not recente(v)):
            continue
        if excluir and excluir.search(v.company):
            continue
        if v.url_key in links or v.title_key in chaves:
            continue
        links.add(v.url_key)
        chaves.add(v.title_key)
        novas.append(v)
    # Fontes que só dão a data no detalhe: busca antes de ordenar, para não caírem no fim da fila.
    completar_descricoes([v for v in novas if v.published_at is None and v.source.startswith(("InHire", "Workday"))], cfg)
    novas = [v for v in novas if recente(v)]
    novas.sort(key=lambda v: v.published_at.timestamp() if v.published_at else 0, reverse=True)
    teto = limite if limite is not None else perfil.max_jobs
    if teto <= 0:  # 0 = sem limite
        log.info("[%s] %d vagas novas passaram no filtro; processando todas", perfil.label, len(novas))
        return novas
    log.info("[%s] %d vagas novas passaram no filtro; processando até %d", perfil.label, len(novas), teto)
    return novas[:teto]


def linha_banco(perfil_id: str, e: EnrichedJob, manual: bool = False) -> dict:
    """manual=True: vaga que a pessoa adicionou; entra como Nova e com currículo mesmo se o Claude achar fraca."""
    d, v = e.data, e.job
    aderente = bool(d["aderente"] and d["vaga_aberta"])
    completa = aderente or manual
    return {
        "perfil_id": perfil_id,
        "chave_url": v.url_key,
        "chave_titulo": v.title_key,
        "url": v.url,
        "titulo": d["titulo"] or v.title,
        "empresa": d["empresa"] or v.company,
        "tipo": d["tipo"],
        "localizacao": d["localizacao"],
        "senioridade": d["senioridade"],
        "atividades": d["atividades"],
        "requisitos": d["requisitos"],
        "beneficios": d["beneficios"],
        "salario": d["salario"],
        "plano_saude": d["plano_saude"],
        "contrato": d["contrato"],
        "frente": d["frente"],
        "origem": v.source,
        "tipo_fonte": v.source_type,
        "idioma": d["idioma"],
        "aderente": aderente,
        "motivo": d["motivo"],
        # the engine rule that decided and its score (empty / null when Claude decided)
        "match_rule": d.get("match_rule", ""),
        "match_score": d.get("match_score"),
        "sobre_mim": d["sobre_mim"] if completa else "",
        "curriculo": d["curriculo"] if completa else None,
        # [{"nome": str, "tem": bool}]: skills the job asks and whether the profile has each (jsonb column)
        "competencias_vaga": d.get("competencias_vaga"),
        "status": "Nova" if completa else "Não aderente",
    }


@dataclass
class Resultado:
    perfil: SearchProfile
    aceitas: list[EnrichedJob] = field(default_factory=list)
    descartadas: list[EnrichedJob] = field(default_factory=list)
    falhas: int = 0


def resumo_markdown(r: Resultado, hoje: str) -> str:
    titulo = f"## {r.perfil.label} — {hoje}"
    if not r.aceitas:
        return f"{titulo}\n\nNenhuma vaga nova aderente ({len(r.descartadas)} descartadas, {r.falhas} com erro).\n"
    por_tipo = Counter(e.job.source_type for e in r.aceitas)
    por_fonte = Counter(e.job.source for e in r.aceitas)
    por_frente = Counter(e.data["frente"] for e in r.aceitas)
    md = [f"{titulo}: {len(r.aceitas)} vagas novas", ""]
    md.append("**Por tipo de fonte:** " + ", ".join(f"{k}: {n}" for k, n in por_tipo.most_common()))
    md.append("")
    md.append("**Por fonte:** " + ", ".join(f"{k} ({n})" for k, n in por_fonte.most_common()))
    md.append("")
    md.append("**Por frente:** " + ", ".join(f"{k}: {n}" for k, n in por_frente.most_common()))
    md += ["", "| Empresa | Vaga | Senioridade | Frente | Salário | Plano de saúde | Contrato | Origem |",
           "|---|---|---|---|---|---|---|---|"]
    for e in r.aceitas:
        d = e.data
        md.append(
            f"| {d['empresa']} | [{d['titulo']}]({e.job.url}) | {d['senioridade']} | {d['frente']} | {d['salario']} "
            f"| {d['plano_saude']} | {d['contrato']} | {e.job.source} |"
        )
    md += ["", f"_{len(r.descartadas)} vagas lidas pelo Claude e descartadas por não serem aderentes; {r.falhas} com erro._"]
    return "\n".join(md) + "\n"


def dados_minimos(v: JobAd, motivo: str, rule: str = "", score: int | None = None) -> dict:
    """Vaga descartada na triagem: só o necessário para gravar como "Não aderente" (sem currículo)."""
    from app.modules.jobs import work_mode_of

    return {
        "aderente": False, "vaga_aberta": True, "motivo": motivo, "idioma": "pt", "frente": "", "salario": "",
        "plano_saude": "Não informado", "contrato": "", "titulo": v.title, "empresa": v.company,
        "tipo": work_mode_of(v.work_mode), "localizacao": v.location, "senioridade": "",
        "atividades": "", "requisitos": "", "beneficios": "", "sobre_mim": "", "curriculo": None,
        "match_rule": rule, "match_score": score,
    }


def triar_selecao(selecao: dict[str, list[JobAd]], perfis: list[SearchProfile], resultados: dict[str, Resultado],
                  ai: dict | None = None, match: MatchSettings | None = None) -> None:
    """Triagem barata (Haiku, em lote) antes da análise completa; o que cai aqui vira "Não aderente".

    With ai.triage false, the deterministic scorer decides (no Claude call)."""
    for p in perfis:
        vagas = selecao[p.id]
        if not vagas:
            continue
        if ai is None or (ai.get("decision", True) and ai["triage"]):
            veredito = {i: MatchDecision(ok, None, "", motivo)
                        for i, (ok, motivo) in triage.triage_jobs(vagas, p.preferences).items()}
        else:
            match = match or MatchSettings()
            veredito = {i: engines.decide(v, p, match=match)
                        for i, v in enumerate(vagas)}
        ficam = []
        for i, v in enumerate(vagas):
            d = veredito[i]
            if d.is_match:
                ficam.append(v)
            else:
                dados = dados_minimos(v, d.reason or "descartada na triagem", d.rule, d.score)
                resultados[p.id].descartadas.append(EnrichedJob(v, dados))
        log.info("[%s] triagem: %d de %d seguem para a análise completa", p.label, len(ficam), len(vagas))
        selecao[p.id] = ficam


def processar(pares: list[tuple[SearchProfile, JobAd]], resultados: dict[str, Resultado], ai: dict | None = None,
              match: MatchSettings | None = None) -> None:
    with ThreadPoolExecutor(max_workers=int(os.environ.get("LLM_PARALELO", "3"))) as pool:
        futuros = {pool.submit(enrich_job, p, v, ai, match): (p, v) for p, v in pares}
        for fut in as_completed(futuros):
            p, v = futuros[fut]
            r = resultados[p.id]
            try:
                e = fut.result()
            except ClaudeError as erro:
                r.falhas += 1
                log.warning("[%s] Claude falhou em %s: %s", p.label, v.url, erro)
                continue
            if e.data["aderente"] and e.data["vaga_aberta"]:
                r.aceitas.append(e)
            else:
                r.descartadas.append(e)
                # the reason stays in the database: it can tell what the person declared, and run logs are public
                log.info("[%s] descartada: %s | %s", p.label, v.company, v.title)
    # as chamadas terminam fora de ordem: volta para "mais recentes primeiro"
    ordem = {id(v): i for i, (_, v) in enumerate(pares)}
    for r in resultados.values():
        r.aceitas.sort(key=lambda e: ordem[id(e.job)])


def processar_pedidos(banco, perfis_por_id: dict[str, SearchProfile], ai: dict | None = None,
                      match: MatchSettings | None = None) -> int:
    """Vagas adicionadas à mão na página: uma chamada ao Claude por pedido, gravada como Nova."""
    from app.modules.collection.sources.job_ad import PLATFORM

    feitos = 0
    for p in banco.pedidos_pendentes():
        perfil = perfis_por_id.get(p["perfil_id"])
        if perfil is None:
            banco.concluir_pedido(p["id"], erro="perfil inativo ou sem Meu Perfil preenchido")
            continue
        vaga = JobAd(
            source="Adicionada manualmente",
            source_type=PLATFORM,
            title=p["titulo"],
            company=p["empresa"],
            url=p["url"] or f"manual:{p['id']}",
            description="\n".join(x for x in (p["descricao"], p["observacoes"] and f"Observações: {p['observacoes']}") if x),
        )
        try:
            e = enrich_job(perfil, vaga, ai, match, manual=True)
            vaga_id = banco.inserir_vaga(linha_banco(perfil.id, e, manual=True))
            banco.concluir_pedido(p["id"], vaga_id=vaga_id)
            feitos += 1
        except Exception as erro:  # pedido com problema não trava os outros
            log.exception("pedido %s falhou", p["id"])
            banco.concluir_pedido(p["id"], erro=str(erro))
    log.info("%d pedidos processados", feitos)
    return feitos


def conferir_amostra(cfg: dict, perfis: list[SearchProfile], brutas: list[JobAd], ja: dict[str, tuple[set[str], set[str]]],
                     relatorio: dict[str, daily.SourceResult], ajustes: daily.Settings,
                     agora: datetime) -> list[daily.SampleResult]:
    """Sample check (#21): the day's sites of the sources read in this run, read again on their own. A sampled job
    that some profile would search for must have arrived: collected now or already stored for some profile."""
    familias = {daily.family_of_key(k) for k in relatorio}
    sites = [s for s in base_sites(cfg) if health.family_of(s) in familias]
    links = {v.url_key for v in brutas}.union(*(j[0] for j in ja.values()))
    chaves = {v.title_key for v in brutas}.union(*(j[1] for j in ja.values()))
    excluir = re.compile(cfg["empresas_excluir"], re.I) if cfg.get("empresas_excluir") else None

    def elegivel(v: JobAd) -> bool:
        return not (excluir and excluir.search(v.company)) and any(p.job_filter.accepts(v) for p in perfis)

    return daily.sample_check(sites, lambda site: health.list_jobs(site, cfg), (links, chaves), elegivel,
                                   ajustes, agora.date())


def registrar_coleta(banco, cfg: dict, iniciada: str, relatorio: dict[str, daily.SourceResult],
                     alertas: dict[str, str], amostra: list[daily.SampleResult]) -> None:
    """source_runs (the next run's window starts from here), career page status and the sample check."""
    try:
        banco.record_source_runs(daily.run_rows(iniciada, relatorio, alertas))
        banco.record_sample_checks([r.row(iniciada) for r in amostra])
        banco.record_site_status(daily.page_status_rows(cfg.get("paginas_carreira", []), relatorio, alertas, iniciada))
    except Exception:  # the jobs are already stored: bookkeeping must not fail the run
        log.exception("não consegui gravar o registro da coleta")


LABELS_BATCH = 200


def refresh_job_labels(banco) -> int:
    """Stores the labels the job list filters by (table job_labels) for the jobs without them and for the ones
    labelled by older rules. The API computes what is missing, so a failure here only makes the list slower."""
    try:
        labeler = Labeler(banco.label_rules())
        stale = [job for job, version in banco.label_versions().items() if version != labeler.version]
        for i in range(0, len(stale), LABELS_BATCH):
            banco.save_job_labels([{"job_id": job["id"], "version": labeler.version, "labels": labeler.labels(job)}
                                   for job in banco.jobs_to_label(stale[i : i + LABELS_BATCH])])
    except Exception:
        log.exception("could not store the job labels")
        return 0
    log.info("labels stored for %d jobs", len(stale))
    return len(stale)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="vagas")
    ap.add_argument("--config", default=str(RAIZ / "config" / "fontes.yaml"))
    ap.add_argument("--seco", action="store_true", help="não grava no banco (só lê o catálogo): grava tudo em ./saida")
    ap.add_argument("--perfil", help="arquivo com o perfil (obrigatório com --seco)")
    ap.add_argument("--so-coletar", action="store_true", help="só coleta e filtra, sem Claude")
    ap.add_argument("--fontes", help="lista separada por vírgula: " + ",".join(TODAS_AS_FONTES))
    ap.add_argument("--max", type=int, help="máximo de vagas novas por perfil nesta execução (0 = sem limite)")
    ap.add_argument("--so-pedidos", action="store_true", help="só processa as vagas adicionadas à mão na página")
    ap.add_argument("--saida", default="saida")
    args = ap.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    cfg = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    ai = ai_settings(cfg)
    match = MatchSettings(threshold=match_threshold(cfg))
    hoje = date.today().strftime("%d/%m/%Y")
    agora = datetime.now(timezone.utc)
    iniciada = agora.isoformat()
    saida = Path(args.saida)
    saida.mkdir(parents=True, exist_ok=True)

    from .banco import Banco

    leitor = Banco()
    # the engines' catalog is data in the database (catalog_* and technology_* tables), read once per run; --seco
    # and --so-coletar read it too and write nothing
    catalog = engines.use_catalog(leitor)
    banco = None
    if args.seco or args.so_coletar:
        texto = Path(args.perfil).read_text(encoding="utf-8") if args.perfil else ""
        if not texto and not args.so_coletar:
            log.error("perfil vazio: passe --perfil")
            return 2
        # a .json profile is the structured "Meu Perfil" (same shape as perfis.perfil_estruturado)
        structured = json.loads(texto) if args.perfil and args.perfil.endswith(".json") else None
        perfis = [SearchProfile.from_config(texto, cfg, structured)]
        ja = {"local": (set(), set())}
    else:
        banco = leitor
        # the track and eligibility rules come from the database (editable without a deploy), once per run
        match = MatchSettings(threshold=match.threshold, tracks=banco.track_rules(),
                                      eligibility=banco.eligibility())
        perfis = [SearchProfile.from_row(l, cfg["filtro"]) for l in banco.perfis_ativos()]
        perfis = [p for p in perfis if p.text.strip()]
        if not perfis:
            log.error("nenhum perfil ativo com o Meu Perfil preenchido")
            return 2
        log.info("perfis ativos: %s", ", ".join(p.label for p in perfis))
        if ai["fallback"] and not (ai["about_me"] and ai["resume"]):  # the engines write: in both languages
            stored = banco.profile_translations()
            for p in perfis:
                p.translations = stored.get(p.id, {})
            translations.refresh(banco, perfis, catalog)
        processar_pedidos(banco, {p.id: p for p in perfis}, ai, match)
        if args.so_pedidos:
            refresh_job_labels(banco)
            return 0
        ja = {p.id: banco.chaves(p.id) for p in perfis}
        # a base do robô aparece na tela "Sites de carreira"; os sites que as pessoas cadastram somam-se aos do config
        try:
            banco.sincronizar_sites(base_sites(cfg))
        except Exception:  # a lista na tela é informativa: falhar aqui não pode parar a busca
            log.exception("não consegui sincronizar a base de sites")
        urls = {s["url"] for s in cfg.get("paginas_carreira", [])}
        cfg["paginas_carreira"] = cfg.get("paginas_carreira", []) + [
            s for s in banco.sites_carreira() if s["url"] not in urls
        ]

    fontes = set(args.fontes.split(",")) if args.fontes else (SEM_CLAUDE if args.so_coletar else None)
    desconhecidas = (fontes or set()) - set(TODAS_AS_FONTES)
    if desconhecidas:
        ap.error(f"fonte desconhecida: {', '.join(sorted(desconhecidas))}. Válidas: {', '.join(TODAS_AS_FONTES)}")
    # as áreas de areas_padrao somam os termos de busca do catálogo às buscas
    relatorio: dict[str, daily.SourceResult] = {}
    brutas = coletar(with_terms(with_area_terms(cfg, catalog), [t for p in perfis for t in p.search_terms]), fontes, perfis, relatorio)
    log.info("coletadas %d vagas", len(brutas))

    janela, historico, ajustes, amostra = None, [], daily.Settings(), []
    if banco:
        ajustes = daily.Settings.from_rows(banco.collection_settings())
        lidas = set(relatorio) | {daily.source_of(v) for v in brutas}
        janela, historico = daily.daily_window(banco, brutas, lidas, agora, ajustes)
        amostra = conferir_amostra(cfg, perfis, brutas, ja, relatorio, ajustes, agora)
    selecao = {p.id: selecionar(p, brutas, ja[p.id], cfg, args.max, janela) for p in perfis}

    if args.so_coletar:
        for p in perfis:
            for v in selecao[p.id]:
                print(f"{p.label:10.10} | {v.source:30.30} | {v.company:25.25} | {v.title:60.60} | {v.url}")
        return 0

    resultados = {p.id: Resultado(p) for p in perfis}
    # triagem antes de buscar descrições: o que for descartado nem gasta requisição ao LinkedIn/portais
    triar_selecao(selecao, perfis, resultados, ai, match)
    completar_descricoes([v for vs in selecao.values() for v in vs], cfg)
    processar([(p, v) for p in perfis for v in selecao[p.id]], resultados, ai, match)
    log.info("uso do Claude: %d chamadas, %d tokens de entrada, %d de saída", claude.USAGE["calls"], claude.USAGE["input"], claude.USAGE["output"])

    md_total = []
    for p in perfis:
        r = resultados[p.id]
        linhas = [linha_banco(p.id, e) for e in r.aceitas + r.descartadas]
        md = resumo_markdown(r, hoje)
        md_total.append(md)
        pasta = saida / p.label
        pasta.mkdir(parents=True, exist_ok=True)
        (pasta / "linhas.json").write_text(json.dumps(linhas, ensure_ascii=False, indent=2), encoding="utf-8")
        if banco:
            banco.inserir_vagas(linhas)
            banco.registrar_execucao(p.id, iniciada, len(r.aceitas), len(r.descartadas), r.falhas, md)
        else:
            data_arquivo = date.today().strftime("%Y-%m-%d")
            for e in r.aceitas:
                nome = pdf.file_name(e.data["empresa"] or e.job.company, e.data["titulo"] or e.job.title, data_arquivo)
                pdf.write_pdf(e.data["curriculo"], e.data["idioma"], pasta / "curriculos" / nome)

    alertas = daily.source_alerts(relatorio, historico, ajustes)
    linhas_alerta = [f"{r.label}: falhou ({r.error})" for _, r in sorted(relatorio.items()) if r.error]
    linhas_alerta += list(alertas.values()) + daily.sample_alerts(amostra, ajustes)
    if banco:
        registrar_coleta(banco, cfg, iniciada, relatorio, alertas, amostra)
    if os.environ.get("GITHUB_ACTIONS") == "true":
        for linha in linhas_alerta:
            print(daily.annotation(linha))
    md_total.append(daily.alerts_markdown(linhas_alerta))
    if banco:
        try:
            limpeza = cfg.get("limpeza", {})
            banco.arquivar_antigas(limpeza.get("arquivar_nova_apos_dias", 21), limpeza.get("apagar_nao_aderente_apos_dias", 90))
        except Exception:  # limpeza é conveniência: não derruba a execução
            log.exception("não consegui arquivar as vagas antigas")
        refresh_job_labels(banco)
    md_total.append(
        f"\n_Claude nesta execução: {claude.USAGE['calls']} chamadas, {claude.USAGE['input']:,} tokens de entrada e "
        f"{claude.USAGE['output']:,} de saída._\n".replace(",", ".")
    )
    md = "\n".join(md_total)
    (saida / "resumo.md").write_text(md, encoding="utf-8")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(md)
    print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
