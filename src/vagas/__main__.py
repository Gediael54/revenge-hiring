"""Busca diária de vagas.

    python -m vagas                 # execução completa (Google + Claude)
    python -m vagas --seco --perfil perfil.md   # sem Google: grava PDFs e linhas em ./saida
    python -m vagas --so-coletar    # só lista o que as fontes trazem, sem Claude
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from pathlib import Path

import yaml

from . import curriculo_pdf
from .enriquecer import RAIZ, VagaEnriquecida, enriquecer
from .filtros import Filtro
from .fontes import ats, corporativos, gupy, inhire, linkedin, solides, web
from .llm import ErroLLM
from .modelos import Vaga

log = logging.getLogger("vagas")


def coletar(cfg: dict, fontes: set[str] | None) -> list[Vaga]:
    tarefas = {
        "linkedin": lambda: linkedin.coletar(cfg.get("linkedin", {})),
        "gupy": lambda: gupy.coletar(cfg.get("gupy", {})) + gupy.coletar_empresas(cfg.get("gupy", {}).get("empresas", [])),
        "greenhouse": lambda: ats.greenhouse(cfg.get("greenhouse", [])),
        "lever": lambda: ats.lever(cfg.get("lever", [])),
        "ashby": lambda: ats.ashby(cfg.get("ashby", [])),
        "smartrecruiters": lambda: ats.smartrecruiters(cfg.get("smartrecruiters", [])),
        "inhire": lambda: inhire.coletar(cfg.get("inhire", [])),
        "solides": lambda: solides.coletar(cfg.get("solides", {})),
        "workable": lambda: ats.workable(cfg.get("workable", [])),
        "recruitee": lambda: ats.recruitee(cfg.get("recruitee", [])),
        "workday": lambda: ats.workday(cfg.get("workday", []), cfg.get("workday_termos", ["data"])),
        "eightfold": lambda: corporativos.eightfold(cfg.get("eightfold", []), cfg.get("termos_portais", ["python"])),
        "amazon": lambda: corporativos.amazon(cfg.get("termos_portais", ["python"])) if cfg.get("amazon") else [],
        "capgemini": lambda: corporativos.capgemini() if cfg.get("capgemini") else [],
        "ibm": lambda: corporativos.ibm() if cfg.get("ibm") else [],
        "carreiras": lambda: web.paginas_carreira(cfg.get("paginas_carreira", [])),
        "web": lambda: web.busca_aberta(cfg.get("busca_web", {}), cfg.get("preferencias", {})),
    }
    escolhidas = {k: f for k, f in tarefas.items() if not fontes or k in fontes}
    vagas: list[Vaga] = []
    with ThreadPoolExecutor(max_workers=len(escolhidas)) as pool:
        futuros = {pool.submit(f): nome for nome, f in escolhidas.items()}
        for fut in as_completed(futuros):
            try:
                vagas += fut.result()
            except Exception:  # uma fonte fora do ar não derruba as outras
                log.exception("fonte %s falhou", futuros[fut])
    return vagas


def _completar(v: Vaga, cfg: dict) -> None:
    try:
        if v.fonte.startswith("LinkedIn") and not v.descricao:
            linkedin.completar(v, cfg.get("linkedin", {}))
        elif v.fonte.startswith("SmartRecruiters"):
            ats.smartrecruiters_completar(v)
        elif v.fonte.startswith("Workday"):
            ats.workday_completar(v)
        elif v.fonte.startswith("InHire"):
            inhire.completar(v)
        elif "eightfold" in v.extra:
            corporativos.eightfold_completar(v)
    except Exception:
        log.exception("não consegui a descrição de %s", v.url)


def completar_descricoes(vagas: list[Vaga], cfg: dict) -> None:
    """Busca o detalhe das vagas. LinkedIn vai em fila (pausas contra bloqueio); o resto em paralelo."""
    fila = [v for v in vagas if v.fonte.startswith("LinkedIn")]
    outras = [v for v in vagas if not v.fonte.startswith("LinkedIn")]
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(lambda v: _completar(v, cfg), outras))
    for v in fila:
        _completar(v, cfg)


def linha_planilha(e: VagaEnriquecida, link_pdf: str, hoje: str) -> dict:
    d = e.dados
    return {
        "Data da Coleta": hoje,
        "Título da Vaga": d["titulo"] or e.vaga.titulo,
        "Empresa": d["empresa"] or e.vaga.empresa,
        "Tipo da Vaga": d["tipo"],
        "Localização": d["localizacao"],
        "Nível de Senioridade": d["senioridade"],
        "Atividades (O que será realizado)": d["atividades"],
        "Requisitos / Desejado": d["requisitos"],
        "Benefícios": f"Plano de saúde: {d['plano_saude']} | Salário: {d['salario']} | Contrato: {d['contrato']} | {d['beneficios']}",
        "Origem da Vaga": e.vaga.fonte,
        "Link da Vaga": ("Acessar Vaga", e.vaga.url),
        "Currículo PDF (Link)": ("Ver Currículo PDF", link_pdf) if link_pdf.startswith("http") else link_pdf,
        "Status": "Nova",
        "Resumo para Candidatura (Sobre Mim)": d["sobre_mim"],
    }


def resumo_markdown(aceitas: list[tuple[VagaEnriquecida, str]], descartadas: int, falhas: int, hoje: str) -> str:
    if not aceitas:
        return f"# Vagas {hoje}\n\nNenhuma vaga nova aderente hoje ({descartadas} descartadas, {falhas} com erro).\n"
    por_tipo = Counter(e.vaga.tipo_fonte for e, _ in aceitas)
    por_fonte = Counter(e.vaga.fonte for e, _ in aceitas)
    por_frente = Counter(e.dados["frente"] for e, _ in aceitas)
    md = [f"# Vagas {hoje}: {len(aceitas)} novas no topo da aba Vagas", ""]
    md.append("**Por tipo de fonte:** " + ", ".join(f"{k}: {n}" for k, n in por_tipo.most_common()))
    md.append("")
    md.append("**Por fonte:** " + ", ".join(f"{k} ({n})" for k, n in por_fonte.most_common()))
    md.append("")
    md.append("**Por frente:** " + ", ".join(f"{k}: {n}" for k, n in por_frente.most_common()))
    md += ["", "| Empresa | Vaga | Senioridade | Frente | Salário | Plano de saúde | Contrato | Origem | Links |",
           "|---|---|---|---|---|---|---|---|---|"]
    for e, pdf in aceitas:
        d = e.dados
        md.append(
            f"| {d['empresa']} | {d['titulo']} | {d['senioridade']} | {d['frente']} | {d['salario']} | {d['plano_saude']} "
            f"| {d['contrato']} | {e.vaga.fonte} | [Vaga]({e.vaga.url}) · [PDF]({pdf}) |"
        )
    md += ["", f"_{descartadas} vagas lidas pelo Claude e descartadas por não serem aderentes; {falhas} com erro._"]
    return "\n".join(md) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="vagas")
    ap.add_argument("--config", default=str(RAIZ / "config" / "fontes.yaml"))
    ap.add_argument("--seco", action="store_true", help="não usa Google: grava tudo em ./saida")
    ap.add_argument("--perfil", help="arquivo com o perfil (obrigatório com --seco)")
    ap.add_argument("--so-coletar", action="store_true", help="só coleta e filtra, sem Claude")
    ap.add_argument("--fontes", help="lista separada por vírgula: linkedin,gupy,solides,greenhouse,lever,ashby,smartrecruiters,workday,inhire,workable,recruitee,eightfold,amazon,capgemini,ibm,carreiras,web")
    ap.add_argument("--max", type=int, help="máximo de vagas novas para processar")
    ap.add_argument("--saida", default="saida")
    args = ap.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    cfg = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    hoje = date.today().strftime("%d/%m/%Y")
    saida = Path(args.saida)
    saida.mkdir(parents=True, exist_ok=True)

    planilha = drive = None
    if args.seco or args.so_coletar:
        perfil = Path(args.perfil).read_text(encoding="utf-8") if args.perfil else ""
        links, chaves = set(), set()
    else:
        from .google_api import Drive, Planilha

        planilha = Planilha(os.environ["PLANILHA_ID"])
        drive = Drive(os.environ["PASTA_CURRICULOS_ID"])
        perfil = planilha.perfil()
        links, chaves = planilha.ja_cadastradas()
        log.info("planilha: %d links já cadastrados", len(links))
    if not perfil and not args.so_coletar:
        log.error("perfil vazio: preencha a aba Meu Perfil ou passe --perfil")
        return 2

    fontes = set(args.fontes.split(",")) if args.fontes else None
    if args.so_coletar and not fontes:
        fontes = {"linkedin", "gupy", "greenhouse", "lever", "ashby", "smartrecruiters", "workday",
                  "inhire", "solides", "workable", "recruitee", "eightfold", "amazon", "capgemini", "ibm"}
    brutas = coletar(cfg, fontes)
    pref = cfg.get("preferencias", {})
    filtro = Filtro(cfg["filtro"], pref.get("modalidades"))

    novas: list[Vaga] = []
    vistos_url, vistas_chave = set(links), set(chaves)
    for v in brutas:
        if not v.url or not filtro.passa(v):
            continue
        if v.chave_url in vistos_url or v.chave_titulo in vistas_chave:
            continue
        vistos_url.add(v.chave_url)
        vistas_chave.add(v.chave_titulo)
        novas.append(v)
    # Fontes que só dão a data no detalhe: busca antes de ordenar, para não caírem no fim da fila.
    sem_data = [v for v in novas if v.publicada_em is None and v.fonte.startswith(("InHire", "Workday"))]
    completar_descricoes(sem_data, cfg)
    novas = [v for v in novas if filtro.recente(v)]
    # vagas com data mais recente primeiro
    novas.sort(key=lambda v: v.publicada_em.timestamp() if v.publicada_em else 0, reverse=True)
    limite = args.max or cfg.get("max_vagas_por_execucao", 60)
    log.info("%d vagas novas passaram no filtro", len(novas))
    if len(novas) > limite:
        log.warning("%d vagas novas; processando as %d mais recentes", len(novas), limite)
        novas = novas[:limite]
    log.info("coletadas %d, novas após filtro e dedupe: %d", len(brutas), len(novas))

    if args.so_coletar:
        for v in novas:
            print(f"{v.fonte:32.32} | {v.empresa:25.25} | {v.titulo:60.60} | {v.url}")
        return 0

    completar_descricoes([v for v in novas if v not in sem_data], cfg)

    aceitas: list[tuple[VagaEnriquecida, str]] = []
    descartadas = falhas = 0
    data_arquivo = date.today().strftime("%Y-%m-%d")
    with ThreadPoolExecutor(max_workers=int(os.environ.get("LLM_PARALELO", "3"))) as pool:
        futuros = {pool.submit(enriquecer, v, perfil, pref): v for v in novas}
        for fut in as_completed(futuros):
            v = futuros[fut]
            try:
                e = fut.result()
            except ErroLLM as erro:
                falhas += 1
                log.warning("Claude falhou em %s: %s", v.url, erro)
                continue
            if not (e.dados["aderente"] and e.dados["vaga_aberta"]):
                descartadas += 1
                log.info("descartada: %s | %s (%s)", v.empresa, v.titulo, e.dados["motivo"])
                continue
            nome = curriculo_pdf.nome_arquivo(e.dados["empresa"] or v.empresa, e.dados["titulo"] or v.titulo, data_arquivo)
            pdf = curriculo_pdf.gerar(e.dados["curriculo"], e.dados["idioma"], saida / "curriculos" / nome)
            try:
                link_pdf = drive.enviar_pdf(pdf) if drive else str(pdf)
            except Exception:
                log.exception("upload do PDF falhou: %s", pdf.name)
                link_pdf = "Falha no upload"
            aceitas.append((e, link_pdf))

    # As chamadas terminam fora de ordem: volta para "mais recentes primeiro".
    posicao = {id(v): i for i, v in enumerate(novas)}
    aceitas.sort(key=lambda par: posicao[id(par[0].vaga)])
    linhas = [linha_planilha(e, link_pdf, hoje) for e, link_pdf in aceitas]
    # Grava antes de mexer na planilha: se a inserção falhar, as linhas não se perdem.
    (saida / "linhas.json").write_text(json.dumps(linhas, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    if planilha:
        planilha.inserir_no_topo(linhas)

    md = resumo_markdown(aceitas, descartadas, falhas, hoje)
    (saida / "resumo.md").write_text(md, encoding="utf-8")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(md)
    print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
