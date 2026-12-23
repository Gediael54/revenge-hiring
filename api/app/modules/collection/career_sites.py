"""Career sites people add: is the company already monitored, does the page open, does it list jobs?

The page is opened from our server, so addresses inside a network are refused (SSRF): every address the host
resolves to must be public, on the first request and on each redirect. The page's content never goes back to
the person, only whether it opened and looks like a jobs page."""

from __future__ import annotations

import http.client
import ipaddress
import re
import socket
import unicodedata
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import IO, Any
from urllib.parse import quote, urlsplit, urlunsplit

from app.shared.urls import is_http_url

TIMEOUT_SECONDS = 8
MAX_PAGE_BYTES = 3_000_000
USER_AGENT = "Mozilla/5.0 (compatible; RevengeHiring/1.0)"
NOT_ALLOWED = "esse endereço não é permitido"
DID_NOT_OPEN = "a página não abriu (endereço errado ou fora do ar)"

_COMBINING = re.compile("[\u0300-\u036f]")
_NOT_PLAIN = re.compile(r"[^a-z0-9]+")
_CODE = re.compile(r"<script.*?</script>|<style.*?</style>", re.IGNORECASE | re.DOTALL)
_TAG = re.compile(r"<[^>]+>")

Site = Mapping[str, Any]


def _plain(text: str) -> str:
    bare = _COMBINING.sub("", unicodedata.normalize("NFD", text)).lower()
    return _NOT_PLAIN.sub(" ", bare).strip()


def normalize_url(url: str) -> str:
    """Host and path, without protocol, "www.", query, hash or trailing slash."""
    if not is_http_url(url):
        return url.strip().lower()
    parts = urlsplit(url)
    host = parts.netloc.rpartition("@")[2].lower().removeprefix("www.")
    return (host + parts.path).rstrip("/").lower()


def find_duplicate(sites: Sequence[Site], company: str, url: str) -> Site | None:
    """The site with the same page; else the one of the same company."""
    page, name = normalize_url(url), _plain(company)
    same_page = (s for s in sites if normalize_url(s["url"]) == page)
    same_company = (s for s in sites if name and _plain(s["empresa"]) == name)
    return next(same_page, None) or next(same_company, None)


def looks_like_jobs(html: str, signs: Iterable[str]) -> bool:
    """The visible text has one of the signs (table career_page_signs). A page built by JavaScript may fail
    this even when it is the right one."""
    text = _TAG.sub(" ", _CODE.sub(" ", html))
    return any(re.search(rf"\b(?:{sign})\b", text, re.IGNORECASE | re.ASCII) for sign in signs)


class NotAllowedError(ValueError):
    """The address is not on the public internet."""


def require_public(url: str) -> None:
    """Raises NotAllowedError unless every address of the host is public; OSError when it has none."""
    if not is_http_url(url):
        raise NotAllowedError(url)
    for *_, address in socket.getaddrinfo(urlsplit(url).hostname, None, type=socket.SOCK_STREAM):
        ip = ipaddress.ip_address(str(address[0]).partition("%")[0])
        if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
            ip = ip.ipv4_mapped
        if not ip.is_global:
            raise NotAllowedError(url)


class _CheckedRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(  # noqa: PLR0913, PLR0917 - urllib's signature
        self,
        req: urllib.request.Request,
        fp: IO[bytes],
        code: int,
        msg: str,
        headers: Any,  # noqa: ANN401
        newurl: str,
    ) -> urllib.request.Request | None:
        require_public(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _ascii_url(url: str) -> str:
    """The address as it goes on the wire: accents and spaces of the path and query escaped, no hash."""
    parts = urlsplit(url)
    safe = "/%:@!$&'()*+,;=~-._?"
    return urlunsplit((parts.scheme, parts.netloc, quote(parts.path, safe), quote(parts.query, safe), ""))


def read_page(url: str) -> str:
    require_public(url)
    request = urllib.request.Request(_ascii_url(url), headers={"User-Agent": USER_AGENT})  # noqa: S310  # http(s) only: require_public
    opener = urllib.request.build_opener(_CheckedRedirects)
    with opener.open(request, timeout=TIMEOUT_SECONDS) as response:
        content: bytes = response.read(MAX_PAGE_BYTES)
    return content.decode("utf-8", errors="replace")


@dataclass(frozen=True)
class PageCheck:
    """``problem``: why the page did not open ("" when it did)."""

    problem: str = ""
    lists_jobs: bool = False


def check_page(url: str, signs: Iterable[str], read: Callable[[str], str] = read_page) -> PageCheck:
    try:
        return PageCheck(lists_jobs=looks_like_jobs(read(url), signs))
    except NotAllowedError:
        return PageCheck(problem=NOT_ALLOWED)
    except urllib.error.HTTPError as error:
        return PageCheck(problem=f"a página respondeu com erro {error.code}")
    except (OSError, ValueError, http.client.HTTPException):
        return PageCheck(problem=DID_NOT_OPEN)
