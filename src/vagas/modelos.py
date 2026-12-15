from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime
from urllib.parse import urlsplit, urlunsplit

# Tipos de fonte, usados no resumo do dia.
PORTAL_DIRETO = "Portal direto"
PLATAFORMA = "Plataforma de vagas"


@dataclass
class Vaga:
    """Vaga como veio da fonte, antes do enriquecimento pelo Claude."""

    fonte: str               # ex.: "LinkedIn Vagas", "Gupy", "Greenhouse (Nubank)"
    tipo_fonte: str          # PORTAL_DIRETO ou PLATAFORMA
    titulo: str
    empresa: str
    url: str
    localizacao: str = ""
    modalidade: str = ""     # remote / hybrid / on-site, como a fonte informa
    publicada_em: datetime | None = None
    descricao: str = ""      # texto puro; pode vir vazio (o Claude busca a página)
    extra: dict = field(default_factory=dict)

    @property
    def chave_url(self) -> str:
        return normalizar_url(self.url)

    @property
    def chave_titulo(self) -> str:
        return chave_empresa_titulo(self.empresa, self.titulo)


def _sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))


def chave_empresa_titulo(empresa: str, titulo: str) -> str:
    base = f"{empresa}|{titulo}".lower()
    base = _sem_acento(base)
    return re.sub(r"[^a-z0-9|]+", " ", base).strip()


def normalizar_url(url: str) -> str:
    """Forma canônica do link, para comparar com o que já está na planilha."""
    url = (url or "").strip()
    if not url:
        return ""
    partes = urlsplit(url)
    host = partes.netloc.lower().removeprefix("www.")
    caminho = partes.path.rstrip("/")
    # LinkedIn: /jobs/view/titulo-da-vaga-123456 -> /jobs/view/123456
    if host.endswith("linkedin.com"):
        m = re.search(r"/jobs/view/(?:[^/]*-)?(\d+)", caminho)
        if m:
            return f"linkedin.com/jobs/view/{m.group(1)}"
        host = "linkedin.com"
    # Gupy: /jobs/123?jobBoardSource=... ; o id fica no caminho
    return urlunsplit(("", host, caminho, "", "")).lstrip("/")


def data_iso(texto: str | None) -> datetime | None:
    """ISO 8601 (com ou sem 'Z') -> datetime; None se vazio ou inválido."""
    if not texto:
        return None
    try:
        return datetime.fromisoformat(texto.replace("Z", "+00:00"))
    except ValueError:
        return None


def limpar_html(html: str) -> str:
    """HTML de descrição -> texto legível, sem depender de bibliotecas."""
    import html as html_mod

    if not html:
        return ""
    texto = html_mod.unescape(html)  # Greenhouse manda HTML escapado
    texto = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", texto)
    texto = re.sub(r"(?i)<br\s*/?>|</p>|</li>|</h\d>|</div>", "\n", texto)
    texto = re.sub(r"(?i)<li[^>]*>", "- ", texto)
    texto = re.sub(r"<[^>]+>", " ", texto)
    texto = html_mod.unescape(texto)
    texto = re.sub(r"[ \t\xa0]+", " ", texto)
    texto = re.sub(r" *\n\s*", "\n", texto)
    return texto.strip()
