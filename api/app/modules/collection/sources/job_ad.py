"""A job as it came from the source, before any reading of it."""

from __future__ import annotations

import html as html_lib
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from urllib.parse import urlsplit, urlunsplit

# kinds of source, as stored (vagas.tipo_fonte) and shown in the day's summary
DIRECT = "Portal direto"
PLATFORM = "Plataforma de vagas"


@dataclass
class JobAd:
    source: str  # "LinkedIn Vagas", "Gupy", "Greenhouse (Nubank)"
    source_type: str  # DIRECT or PLATFORM
    title: str
    company: str
    url: str
    location: str = ""
    work_mode: str = ""  # remote / hybrid / on-site, as the source writes it
    published_at: datetime | None = None
    description: str = ""  # plain text; may come empty (read later from the job's page)
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def url_key(self) -> str:
        return normalize_url(self.url)

    @property
    def title_key(self) -> str:
        return company_title_key(self.company, self.title)


def company_title_key(company: str, title: str) -> str:
    text = unicodedata.normalize("NFKD", f"{company}|{title}".lower())
    plain = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9|]+", " ", plain).strip()


def normalize_url(url: str | None) -> str:
    """The canonical form of a link, compared with the jobs already stored."""
    url = (url or "").strip()
    if not url:
        return ""
    parts = urlsplit(url)
    host = parts.netloc.lower().removeprefix("www.")
    path = parts.path.rstrip("/")
    # LinkedIn: /jobs/view/title-of-the-job-123456 -> /jobs/view/123456
    if host.endswith("linkedin.com"):
        m = re.search(r"/jobs/view/(?:[^/]*-)?(\d+)", path)
        if m:
            return f"linkedin.com/jobs/view/{m.group(1)}"
        host = "linkedin.com"
    # Gupy: /jobs/123?jobBoardSource=...; the id is in the path
    return urlunsplit(("", host, path, "", "")).lstrip("/")


def iso_date(text: str | None) -> datetime | None:
    """ISO 8601 (with or without "Z"); None when empty or invalid."""
    if not text:
        return None
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def clean_html(html: str | None) -> str:
    """A description's HTML as readable text."""
    if not html:
        return ""
    text = html_lib.unescape(html)  # Greenhouse sends escaped HTML
    text = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", text)
    text = re.sub(r"(?i)<br\s*/?>|</p>|</li>|</h\d>|</div>", "\n", text)
    text = re.sub(r"(?i)<li[^>]*>", "- ", text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html_lib.unescape(text)
    text = re.sub(r"[ \t\xa0]+", " ", text)
    text = re.sub(r" *\n\s*", "\n", text)
    return text.strip()
