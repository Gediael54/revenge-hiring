from __future__ import annotations

import logging
import random
import time
from urllib.parse import urlsplit

import requests

log = logging.getLogger(__name__)

NAVEGADOR = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0 Safari/537.36"
)

_sessao = requests.Session()
_sessao.headers.update({"User-Agent": NAVEGADOR, "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8"})


def pedir(metodo: str, url: str, *, tentativas: int = 4, espera_base: float = 3.0, **kw) -> requests.Response | None:
    """Requisição com nova tentativa em 429/5xx. Devolve None se não der."""
    kw.setdefault("timeout", 30)
    for n in range(tentativas):
        try:
            r = _sessao.request(metodo, url, **kw)
        except requests.RequestException as e:
            log.warning("falha em %s: %s", url, e)
            r = None
        if r is not None and r.status_code < 400:
            return r
        if r is not None and r.status_code not in (429, 500, 502, 503, 504):
            log.info("HTTP %s em %s", r.status_code, url)
            return None
        if n == tentativas - 1:
            break  # última tentativa: não espera à toa antes de desistir
        espera = espera_base * (2**n) + random.uniform(0, 2)
        # Response com status >= 400 é "falso" em if: comparar com None, não usar o valor como booleano
        status = r.status_code if r is not None else "erro"
        log.info("HTTP %s em %s, nova tentativa em %.0fs", status, url, espera)
        time.sleep(espera)
    return None


def get_json(url: str, **kw):
    r = pedir("GET", url, **kw)
    return r.json() if r is not None else None


class SourceDown(RuntimeError):
    """A source did not answer: reported as an error of the source, not as "0 jobs"."""


def require_json(url: str, **kw):
    """get_json for a source that is one single API: no answer raises SourceDown."""
    data = get_json(url, **kw)
    if data is None:
        raise SourceDown(f"sem resposta de {urlsplit(url).netloc}")
    return data
