"""HTTP for the sources: one session that looks like a browser, retries and pauses."""

from __future__ import annotations

import logging
import random
import time
from typing import Any
from urllib.parse import urlsplit

import requests

log = logging.getLogger(__name__)

BROWSER = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
FIRST_ERROR = 400
RETRY = (429, 500, 502, 503, 504)

_session = requests.Session()
_session.headers.update({"User-Agent": BROWSER, "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8"})


class SourceDownError(RuntimeError):
    """A source did not answer: reported as an error of the source, not as "0 jobs"."""


def fetch(
    method: str,
    url: str,
    *,
    attempts: int = 4,
    first_wait: float = 3.0,
    **options: Any,  # noqa: ANN401 - requests' own options
) -> requests.Response | None:
    """A request, tried again on 429 and 5xx. None when it did not work."""
    options.setdefault("timeout", 30)
    for n in range(attempts):
        response = None
        try:
            response = _session.request(method, url, **options)
        except requests.RequestException as e:
            log.warning("failed on %s: %s", url, e)
        # a Response with an error status is falsy: compare with None
        if response is not None and response.status_code < FIRST_ERROR:
            return response
        if response is not None and response.status_code not in RETRY:
            log.info("HTTP %s on %s", response.status_code, url)
            return None
        if n == attempts - 1:
            break  # the last one: no point in waiting before giving up
        wait = first_wait * (2**n) + random.uniform(0, 2)  # noqa: S311 - a pause, not a secret
        status = response.status_code if response is not None else "error"
        log.info("HTTP %s on %s, trying again in %.0fs", status, url, wait)
        time.sleep(wait)
    return None


def get_json(url: str, **options: Any) -> Any:  # noqa: ANN401 - whatever the site answers
    response = fetch("GET", url, **options)
    return response.json() if response is not None else None


def require_json(url: str, **options: Any) -> Any:  # noqa: ANN401 - as get_json
    """get_json for a source that is one single API: no answer raises SourceDownError."""
    data = get_json(url, **options)
    if data is None:
        raise SourceDownError(f"sem resposta de {urlsplit(url).netloc}")
    return data
