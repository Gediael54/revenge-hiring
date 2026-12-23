"""Web addresses people type."""

from __future__ import annotations

from urllib.parse import urlsplit

NOT_HTTP = "O link precisa começar com http:// ou https://."


def is_http_url(text: str) -> bool:
    """An http(s) address with a host."""
    try:
        parts = urlsplit(text)
        return parts.scheme in ("http", "https") and bool(parts.hostname)
    except ValueError:  # "http://[x"
        return False
