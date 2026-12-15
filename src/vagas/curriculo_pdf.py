"""Currículo em PDF, coluna única, compatível com ATS (texto selecionável, sem tabelas nem imagens)."""
from __future__ import annotations

import re
import unicodedata
from html import escape
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import HRFlowable, KeepTogether, ListFlowable, ListItem, Paragraph, SimpleDocTemplate, Spacer

TITULOS = {
    "pt": {"resumo": "Resumo Profissional", "competencias": "Competências Técnicas", "experiencias": "Experiência Profissional",
           "projetos": "Projetos de Destaque", "formacao": "Formação Acadêmica", "certificacoes": "Certificações", "idiomas": "Idiomas"},
    "en": {"resumo": "Professional Summary", "competencias": "Technical Skills", "experiencias": "Professional Experience",
           "projetos": "Selected Projects", "formacao": "Education", "certificacoes": "Certifications", "idiomas": "Languages"},
}

COR = HexColor("#1F3A5F")
FONTE, FONTE_NEGRITO = "Helvetica", "Helvetica-Bold"

_estilos = {
    "nome": ParagraphStyle("nome", fontName=FONTE_NEGRITO, fontSize=20, leading=24, alignment=TA_CENTER, textColor=COR),
    "subtitulo": ParagraphStyle("subtitulo", fontName=FONTE, fontSize=12, leading=15, alignment=TA_CENTER, spaceAfter=2),
    "contatos": ParagraphStyle("contatos", fontName=FONTE, fontSize=9.5, leading=13, alignment=TA_CENTER),
    "secao": ParagraphStyle("secao", fontName=FONTE_NEGRITO, fontSize=12, leading=15, textColor=COR, spaceBefore=9, spaceAfter=2),
    "corpo": ParagraphStyle("corpo", fontName=FONTE, fontSize=10.5, leading=14),
    "cargo": ParagraphStyle("cargo", fontName=FONTE_NEGRITO, fontSize=10.5, leading=14, spaceBefore=5),
    "detalhe": ParagraphStyle("detalhe", fontName="Helvetica-Oblique", fontSize=9.5, leading=12.5, spaceAfter=1),
}


def _p(texto: str, estilo: str) -> Paragraph:
    return Paragraph(escape(texto or ""), _estilos[estilo])


def _secao(titulo: str) -> list:
    return [Paragraph(escape(titulo.upper()), _estilos["secao"]), HRFlowable(width="100%", thickness=0.6, color=COR, spaceAfter=3)]


def _topicos(itens: list[str]) -> ListFlowable:
    return ListFlowable(
        [ListItem(_p(t, "corpo"), leftIndent=10) for t in itens if t],
        bulletType="bullet", bulletFontSize=9, leftIndent=10,
    )


def nome_arquivo(empresa: str, cargo: str, data: str) -> str:
    def limpo(t: str) -> str:
        t = "".join(c for c in unicodedata.normalize("NFKD", t) if not unicodedata.combining(c))
        return re.sub(r"[^A-Za-z0-9]+", "_", t).strip("_")[:50]

    return f"Curriculo_{limpo(empresa)}_{limpo(cargo)}_{data}.pdf"


def gerar(cv: dict, idioma: str, destino: Path) -> Path:
    t = TITULOS.get(idioma, TITULOS["pt"])
    partes: list = [_p(cv.get("nome", ""), "nome"), _p(cv.get("subtitulo", ""), "subtitulo")]

    contatos = []
    for c in cv.get("contatos", []):
        texto = escape(c.get("texto", ""))
        url = c.get("url")
        contatos.append(f'<link href="{escape(url)}" color="#1F3A5F">{texto}</link>' if url else texto)
    partes.append(Paragraph("  |  ".join(contatos), _estilos["contatos"]))

    partes += _secao(t["resumo"]) + [_p(cv.get("resumo", ""), "corpo")]

    if cv.get("competencias"):
        partes += _secao(t["competencias"])
        for c in cv["competencias"]:
            partes.append(Paragraph(f"<b>{escape(c['categoria'])}:</b> {escape(c['itens'])}", _estilos["corpo"]))

    if cv.get("experiencias"):
        partes += _secao(t["experiencias"])
        for e in cv["experiencias"]:
            cabecalho = [
                _p(f"{e['cargo']} — {e['empresa']}", "cargo"),
                _p(" | ".join(x for x in (e.get("periodo"), e.get("local")) if x), "detalhe"),
            ]
            topicos = e.get("topicos", [])
            # o cabeçalho nunca fica sozinho no fim da página
            partes.append(KeepTogether(cabecalho + ([_topicos(topicos[:1])] if topicos else [])))
            if len(topicos) > 1:
                partes.append(_topicos(topicos[1:]))

    if cv.get("projetos"):
        partes += _secao(t["projetos"])
        for pj in cv["projetos"]:
            partes.append(Paragraph(f"<b>{escape(pj['nome'])}:</b> {escape(pj['descricao'])}", _estilos["corpo"]))

    if cv.get("formacao"):
        bloco = _secao(t["formacao"])
        for f in cv["formacao"]:
            linha = f"<b>{escape(f['curso'])}</b> — {escape(f['instituicao'])}"
            if f.get("periodo"):
                linha += f" ({escape(f['periodo'])})"
            bloco.append(Paragraph(linha, _estilos["corpo"]))
        partes.append(KeepTogether(bloco))

    for chave in ("certificacoes", "idiomas"):
        if cv.get(chave):
            partes.append(KeepTogether(_secao(t[chave]) + [_topicos(cv[chave])]))

    destino.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(destino), pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=14 * mm, bottomMargin=14 * mm,
        title=f"{cv.get('nome', '')} - {cv.get('subtitulo', '')}", author=cv.get("nome", ""),
    )
    doc.build(partes + [Spacer(1, 1)])
    return destino
