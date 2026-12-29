"""The resume as a PDF that an ATS reads: one column, selectable text, no table and no image. Only the robot
writes it (reportlab comes with the ``collection`` extra), so the package does not import this file."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping, Sequence
from html import escape
from pathlib import Path
from typing import Any

from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    ListFlowable,
    ListItem,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
)

TITLES = {
    "pt": {
        "resumo": "Resumo Profissional",
        "competencias": "Competências Técnicas",
        "experiencias": "Experiência Profissional",
        "projetos": "Projetos de Destaque",
        "formacao": "Formação Acadêmica",
        "certificacoes": "Certificações",
        "idiomas": "Idiomas",
    },
    "en": {
        "resumo": "Professional Summary",
        "competencias": "Technical Skills",
        "experiencias": "Professional Experience",
        "projetos": "Selected Projects",
        "formacao": "Education",
        "certificacoes": "Certifications",
        "idiomas": "Languages",
    },
}

COLOR = HexColor("#1F3A5F")
FONT, BOLD = "Helvetica", "Helvetica-Bold"

_styles = {
    "nome": ParagraphStyle(
        "nome", fontName=BOLD, fontSize=20, leading=24, alignment=TA_CENTER, textColor=COLOR
    ),
    "subtitulo": ParagraphStyle(
        "subtitulo", fontName=FONT, fontSize=12, leading=15, alignment=TA_CENTER, spaceAfter=2
    ),
    "contatos": ParagraphStyle("contatos", fontName=FONT, fontSize=9.5, leading=13, alignment=TA_CENTER),
    "secao": ParagraphStyle(
        "secao", fontName=BOLD, fontSize=12, leading=15, textColor=COLOR, spaceBefore=9, spaceAfter=2
    ),
    "corpo": ParagraphStyle("corpo", fontName=FONT, fontSize=10.5, leading=14),
    "cargo": ParagraphStyle("cargo", fontName=BOLD, fontSize=10.5, leading=14, spaceBefore=5),
    "detalhe": ParagraphStyle(
        "detalhe", fontName="Helvetica-Oblique", fontSize=9.5, leading=12.5, spaceAfter=1
    ),
}


def _p(text: str, style: str) -> Paragraph:
    return Paragraph(escape(text or ""), _styles[style])


def _section(title: str) -> list[Any]:
    return [
        Paragraph(escape(title.upper()), _styles["secao"]),
        HRFlowable(width="100%", thickness=0.6, color=COLOR, spaceAfter=3),
    ]


def _bullets(items: Sequence[str]) -> ListFlowable:
    return ListFlowable(
        [ListItem(_p(t, "corpo"), leftIndent=10) for t in items if t],
        bulletType="bullet",
        bulletFontSize=9,
        leftIndent=10,
    )


def file_name(company: str, role: str, day: str) -> str:
    def clean(t: str) -> str:
        t = "".join(c for c in unicodedata.normalize("NFKD", t) if not unicodedata.combining(c))
        return re.sub(r"[^A-Za-z0-9]+", "_", t).strip("_")[:50]

    return f"Curriculo_{clean(company)}_{clean(role)}_{day}.pdf"


def _experience(e: Mapping[str, Any]) -> list[Any]:
    header = [
        _p(f"{e['cargo']} — {e['empresa']}", "cargo"),
        _p(" | ".join(x for x in (e.get("periodo"), e.get("local")) if x), "detalhe"),
    ]
    topics = e.get("topicos", [])
    # the header never stays alone at the end of a page
    parts = [KeepTogether([*header, _bullets(topics[:1])] if topics else header)]
    return [*parts, _bullets(topics[1:])] if len(topics) > 1 else parts


def write_pdf(cv: Mapping[str, Any], language: str, target: Path) -> Path:
    """`cv`: the resume as the engines and Claude give it (enrichment's SCHEMA)."""
    t = TITLES.get(language, TITLES["pt"])
    parts: list[Any] = [_p(cv.get("nome", ""), "nome"), _p(cv.get("subtitulo", ""), "subtitulo")]

    contacts = []
    for c in cv.get("contatos", []):
        text = escape(c.get("texto", ""))
        url = c.get("url")
        contacts.append(f'<link href="{escape(url)}" color="#1F3A5F">{text}</link>' if url else text)
    parts.append(Paragraph("  |  ".join(contacts), _styles["contatos"]))

    parts += [*_section(t["resumo"]), _p(cv.get("resumo", ""), "corpo")]

    if cv.get("competencias"):
        parts += _section(t["competencias"])
        for c in cv["competencias"]:
            parts.append(
                Paragraph(f"<b>{escape(c['categoria'])}:</b> {escape(c['itens'])}", _styles["corpo"])
            )

    if cv.get("experiencias"):
        parts += _section(t["experiencias"])
        for e in cv["experiencias"]:
            parts += _experience(e)

    if cv.get("projetos"):
        parts += _section(t["projetos"])
        for pj in cv["projetos"]:
            parts.append(
                Paragraph(f"<b>{escape(pj['nome'])}:</b> {escape(pj['descricao'])}", _styles["corpo"])
            )

    if cv.get("formacao"):
        block = _section(t["formacao"])
        for f in cv["formacao"]:
            line = f"<b>{escape(f['curso'])}</b> — {escape(f['instituicao'])}"
            if f.get("periodo"):
                line += f" ({escape(f['periodo'])})"
            block.append(Paragraph(line, _styles["corpo"]))
        parts.append(KeepTogether(block))

    for key in ("certificacoes", "idiomas"):
        if cv.get(key):
            parts.append(KeepTogether([*_section(t[key]), _bullets(cv[key])]))

    target.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(target),
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        title=f"{cv.get('nome', '')} - {cv.get('subtitulo', '')}",
        author=cv.get("nome", ""),
    )
    doc.build([*parts, Spacer(1, 1)])
    return target
