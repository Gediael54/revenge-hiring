"""Google Sheets e Drive com a SUA conta (OAuth + refresh token).

Conta de serviço não serve aqui: ela não tem cota no "Meu Drive" e o upload do PDF
para a sua pasta falha com "Service Accounts do not have storage quota".
"""
from __future__ import annotations

import logging
import os
import re
from pathlib import Path

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

from .modelos import chave_empresa_titulo, normalizar_url

log = logging.getLogger(__name__)

ESCOPOS = ["https://www.googleapis.com/auth/spreadsheets", "https://www.googleapis.com/auth/drive"]

# Ordem padrão das colunas, usada se o cabeçalho não for encontrado.
COLUNAS = [
    "Data da Coleta", "Título da Vaga", "Empresa", "Tipo da Vaga", "Localização", "Nível de Senioridade",
    "Atividades (O que será realizado)", "Requisitos / Desejado", "Benefícios", "Origem da Vaga",
    "Link da Vaga", "Currículo PDF (Link)", "Status", "Resumo para Candidatura (Sobre Mim)",
]


def credenciais() -> Credentials:
    c = Credentials(
        token=None,
        refresh_token=os.environ["GOOGLE_REFRESH_TOKEN"],
        client_id=os.environ["GOOGLE_CLIENT_ID"],
        client_secret=os.environ["GOOGLE_CLIENT_SECRET"],
        token_uri="https://oauth2.googleapis.com/token",
        scopes=ESCOPOS,
    )
    return c


def _sem_acento(t: str) -> str:
    import unicodedata

    return "".join(ch for ch in unicodedata.normalize("NFKD", t) if not unicodedata.combining(ch)).lower()


def _achar_coluna(cabecalho: list[str], nome: str) -> int | None:
    """Casa pelo começo do nome, sem acento: 'Atividades' acha 'Atividades (O que será realizado)'."""
    alvo = _sem_acento(nome.split("(")[0].split("/")[0].strip())
    for i, h in enumerate(cabecalho):
        if _sem_acento(h).startswith(alvo):
            return i
    return None


class Planilha:
    def __init__(self, planilha_id: str, aba_vagas: str = "Vagas", aba_perfil: str = "Meu Perfil"):
        self.id = planilha_id
        self.aba_vagas = aba_vagas
        self.aba_perfil = aba_perfil
        self.api = build("sheets", "v4", credentials=credenciais(), cache_discovery=False).spreadsheets()
        meta = self.api.get(spreadsheetId=self.id, fields="sheets.properties(sheetId,title)").execute()
        abas = {s["properties"]["title"]: s["properties"]["sheetId"] for s in meta["sheets"]}
        self.sheet_id = abas[aba_vagas]
        cab = self.api.values().get(spreadsheetId=self.id, range=f"'{aba_vagas}'!1:1").execute().get("values", [[]])[0]
        self.cabecalho = cab or COLUNAS
        self.indices = {}
        for nome in COLUNAS:
            i = _achar_coluna(self.cabecalho, nome)
            self.indices[nome] = i if i is not None else COLUNAS.index(nome)

    def perfil(self) -> str:
        linhas = self.api.values().get(spreadsheetId=self.id, range=f"'{self.aba_perfil}'!A1:Z300").execute().get("values", [])
        return "\n".join(" | ".join(c for c in l if c) for l in linhas if any(l))

    def ja_cadastradas(self) -> tuple[set[str], set[str]]:
        """Links (normalizados) e chaves empresa|título que já estão na aba Vagas.

        Lê o hyperlink da célula, porque o texto visível costuma ser só "Acessar Vaga".
        """
        col_link = self.indices["Link da Vaga"]
        col_emp, col_tit = self.indices["Empresa"], self.indices["Título da Vaga"]
        resp = self.api.get(
            spreadsheetId=self.id,
            ranges=[f"'{self.aba_vagas}'!A2:Z"],
            fields="sheets.data.rowData.values(formattedValue,hyperlink,textFormatRuns.format.link.uri)",
        ).execute()
        links, chaves = set(), set()
        for linha in resp["sheets"][0]["data"][0].get("rowData", []):
            cel = linha.get("values", [])

            def valor(i):
                return cel[i].get("formattedValue", "") if i < len(cel) else ""

            if col_link < len(cel):
                c = cel[col_link]
                candidatos = [c.get("hyperlink"), c.get("formattedValue")]
                candidatos += [r.get("format", {}).get("link", {}).get("uri") for r in c.get("textFormatRuns", [])]
                for u in candidatos:
                    for achado in re.findall(r"https?://\S+", u or ""):
                        links.add(normalizar_url(achado))
            if valor(col_emp) and valor(col_tit):
                chaves.add(chave_empresa_titulo(valor(col_emp), valor(col_tit)))
        return links, chaves

    def inserir_no_topo(self, linhas: list[dict]) -> None:
        """Insere as linhas logo abaixo do cabeçalho. Cada linha: {coluna: texto} ou {coluna: (texto, url)}."""
        if not linhas:
            return
        largura = max(len(self.cabecalho), max(self.indices.values()) + 1)
        rows = []
        for linha in linhas:
            celulas = [{"userEnteredValue": {"stringValue": ""}} for _ in range(largura)]
            for nome, valor in linha.items():
                i = self.indices[nome]
                if isinstance(valor, tuple):
                    texto, url = valor
                    celulas[i] = {
                        "userEnteredValue": {"stringValue": texto},
                        "textFormatRuns": [{"startIndex": 0, "format": {"link": {"uri": url}}}],
                    }
                else:
                    celulas[i] = {"userEnteredValue": {"stringValue": str(valor)}}
            rows.append({"values": celulas})
        self.api.batchUpdate(
            spreadsheetId=self.id,
            body={
                "requests": [
                    {
                        # inheritFromBefore=False: as linhas novas herdam formato e validação da antiga linha 2
                        "insertDimension": {
                            "range": {"sheetId": self.sheet_id, "dimension": "ROWS", "startIndex": 1, "endIndex": 1 + len(rows)},
                            "inheritFromBefore": False,
                        }
                    },
                    {
                        "updateCells": {
                            "start": {"sheetId": self.sheet_id, "rowIndex": 1, "columnIndex": 0},
                            "rows": rows,
                            "fields": "userEnteredValue,textFormatRuns",
                        }
                    },
                ]
            },
        ).execute()
        log.info("%d linhas inseridas no topo da aba %s", len(rows), self.aba_vagas)


class Drive:
    def __init__(self, pasta_id: str):
        self.pasta_id = pasta_id
        self.api = build("drive", "v3", credentials=credenciais(), cache_discovery=False).files()

    def enviar_pdf(self, caminho: Path) -> str:
        meta = {"name": caminho.name, "parents": [self.pasta_id], "mimeType": "application/pdf"}
        midia = MediaFileUpload(str(caminho), mimetype="application/pdf", resumable=False)
        arq = self.api.create(body=meta, media_body=midia, fields="id,webViewLink", supportsAllDrives=True).execute()
        return arq["webViewLink"]
