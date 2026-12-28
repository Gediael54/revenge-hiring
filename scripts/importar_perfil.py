"""Preenche o perfil de um usuário no Supabase, a partir de um arquivo de perfil ou da planilha antiga do Gemini.

    # planilha antiga (abas "Meu Perfil" e "Vagas"): importa o perfil e as vagas, mantendo os status
    python scripts/importar_perfil.py --email ana@exemplo.com --nome Ana --xlsx "Vagas de Analista de Dados.xlsx"

    # arquivo de texto com o perfil, e as preferências do config/fontes.yaml
    python scripts/importar_perfil.py --email eu@exemplo.com --nome Gediael --perfil perfil.md

O usuário é criado no Supabase Auth se ainda não existir (e entra depois pelo link mágico do site). Each account has
exactly one profile, created with the account by the database (trigger account_profile): this script fills it in.
Usa SUPABASE_URL e SUPABASE_SERVICE_ROLE_KEY.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from datetime import date, datetime
from pathlib import Path

import requests
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from app.modules.collection.sources.job_ad import company_title_key, normalize_url# noqa: E402

RAIZ = Path(__file__).resolve().parents[1]
STATUS_VALIDOS = {"Nova", "Candidatei", "Entrevista", "Proposta", "Encerrada", "Descartada", "Não aderente"}
# status usados na planilha antiga -> status do sistema novo
STATUS_ANTIGOS = {"aplicado": "Candidatei", "finalizado": "Encerrada", "candidatado": "Candidatei", "candidatura enviada": "Candidatei", "inscrito": "Candidatei",
                  "entrevista": "Entrevista", "descartada": "Descartada", "encerrada": "Descartada", "proposta": "Proposta"}

PREFERENCIAS_DADOS = {
    "cargos": "Analista de Dados, Analytics Engineer, Engenheiro de Dados, Cientista de Dados, Analista de BI / "
              "Power BI, Arquiteto de Dados e funções correlatas; AI Engineer, desenvolvimento e orquestração de "
              "agentes de IA, MCP, Skills e automação com LLMs.",
    "nao_quero": "",
    "modalidades": ["Remoto", "Híbrido", "Presencial"],
    "salario_minimo": 0,
    "beneficios_desejados": "",
    "termos_busca": ["analista de dados", "analytics engineer", "cientista de dados", "power bi", "business intelligence"],
}


class Supabase:
    def __init__(self):
        self.base = os.environ["SUPABASE_URL"].rstrip("/")
        chave = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
        self.h = {"apikey": chave, "Authorization": f"Bearer {chave}"}

    def usuario(self, email: str) -> str:
        r = requests.post(f"{self.base}/auth/v1/admin/users", headers=self.h,
                          json={"email": email, "email_confirm": True}, timeout=30)
        if r.ok:
            return r.json()["id"]
        pagina = 1
        while True:
            lista = requests.get(f"{self.base}/auth/v1/admin/users", headers=self.h,
                                 params={"page": pagina, "per_page": 200}, timeout=30).json().get("users", [])
            for u in lista:
                if (u.get("email") or "").lower() == email.lower():
                    return u["id"]
            if len(lista) < 200:
                raise SystemExit(f"não consegui criar nem achar o usuário {email}: {r.text}")
            pagina += 1

    def preencher_perfil(self, dono: str, dados: dict) -> dict:
        """Fills the account's only profile (created by the database with the account) and switches it on."""
        r = requests.patch(f"{self.base}/rest/v1/perfis", headers={**self.h, "Prefer": "return=representation"},
                           params={"dono": f"eq.{dono}"}, json={**dados, "ativo": True}, timeout=60)
        if not r.ok or not r.json():
            raise SystemExit(f"erro ao gravar o perfil: {r.status_code} {r.text[:500]}")
        return r.json()[0]

    def inserir(self, tabela: str, linhas, retorno: bool = False, conflito: str | None = None):
        h = {**self.h, "Prefer": ("return=representation" if retorno else "return=minimal")
             + (",resolution=ignore-duplicates" if conflito else "")}
        r = requests.post(f"{self.base}/rest/v1/{tabela}", headers=h, json=linhas,
                          params={"on_conflict": conflito} if conflito else None, timeout=60)
        if not r.ok:
            raise SystemExit(f"erro ao gravar em {tabela}: {r.status_code} {r.text[:500]}")
        return r.json() if retorno else None


def _link(valor) -> str:
    """=HYPERLINK("url";"texto") ou URL solta -> URL."""
    texto = str(valor or "")
    m = re.search(r'https?://[^"\s;,]+', texto)
    return m.group(0) if m else ""


def ler_planilha(caminho: str) -> tuple[str, list[dict]]:
    import openpyxl

    wb = openpyxl.load_workbook(caminho)
    linhas_perfil = []
    for linha in wb["Meu Perfil"].iter_rows(min_row=2, values_only=True):
        categoria, campo, valor = (list(linha) + [None, None, None])[:3]
        if valor:
            linhas_perfil.append(f"{categoria} | {campo} | {valor}")
    ws = wb["Vagas"]
    cab = [str(c or "") for c in next(ws.iter_rows(min_row=1, max_row=1, values_only=True))]

    def col(nome):
        return next(i for i, h in enumerate(cab) if h.lower().startswith(nome.lower()))

    idx = {k: col(k) for k in ("Data da Coleta", "Título", "Empresa", "Tipo", "Localiza", "Nível", "Atividades",
                               "Requisitos", "Benefícios", "Origem", "Link da Vaga", "Currículo", "Status", "Resumo")}
    vagas = []
    for linha in ws.iter_rows(min_row=2, values_only=True):
        url = _link(linha[idx["Link da Vaga"]])
        titulo = str(linha[idx["Título"]] or "").strip()
        if not url or not titulo:
            continue
        data = linha[idx["Data da Coleta"]]
        if isinstance(data, datetime):
            data = data.date()
        elif isinstance(data, str):
            try:
                data = datetime.strptime(data.strip(), "%d/%m/%Y").date()
            except ValueError:
                data = date.today()
        status = str(linha[idx["Status"]] or "Nova").strip()
        status = status if status in STATUS_VALIDOS else STATUS_ANTIGOS.get(status.lower(), "Nova")
        empresa = str(linha[idx["Empresa"]] or "").strip()
        vagas.append({
            "coletada_em": (data or date.today()).isoformat(),
            "chave_url": normalize_url(url), "chave_titulo": company_title_key(empresa, titulo),
            "url": url, "titulo": titulo, "empresa": empresa,
            "tipo": str(linha[idx["Tipo"]] or ""), "localizacao": str(linha[idx["Localiza"]] or ""),
            "senioridade": str(linha[idx["Nível"]] or ""), "atividades": str(linha[idx["Atividades"]] or ""),
            "requisitos": str(linha[idx["Requisitos"]] or ""), "beneficios": str(linha[idx["Benefícios"]] or ""),
            "origem": str(linha[idx["Origem"]] or ""), "sobre_mim": str(linha[idx["Resumo"]] or ""),
            "curriculo_link": _link(linha[idx["Currículo"]]) or None, "status": status,
        })
    return "\n".join(linhas_perfil), vagas


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--email", required=True)
    ap.add_argument("--nome", required=True)
    grupo = ap.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--xlsx", help="planilha antiga do Gemini (abas Meu Perfil e Vagas)")
    grupo.add_argument("--perfil", help="arquivo de texto com o Meu Perfil; preferências vêm do config")
    args = ap.parse_args()

    sb = Supabase()
    dono = sb.usuario(args.email)
    if args.xlsx:
        texto, vagas = ler_planilha(args.xlsx)
        pref = PREFERENCIAS_DADOS
    else:
        texto, vagas = Path(args.perfil).read_text(encoding="utf-8"), []
        cfg = yaml.safe_load((RAIZ / "config" / "fontes.yaml").read_text(encoding="utf-8"))
        pref = {**cfg["preferencias"], "termos_busca": []}

    perfil = sb.preencher_perfil(dono, {"nome": args.nome, "perfil": texto, **pref})
    for v in vagas:
        v["perfil_id"] = perfil["id"]
    # links repetidos dentro da própria planilha: fica a primeira ocorrência (a mais recente)
    unicas = list({v["chave_url"]: v for v in reversed(vagas)}.values())
    if unicas:
        sb.inserir("vagas", unicas, conflito="perfil_id,chave_url")
    print(f"perfil {args.nome} preenchido ({perfil['id']}) para {args.email}; {len(unicas)} vagas importadas")


if __name__ == "__main__":
    main()
