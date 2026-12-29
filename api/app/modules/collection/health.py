"""Source health check: for every site in the robot's base, read it the same way the robot does and record
how many jobs came back (or the error). Results show on the "Sites de carreira" screen.

Career pages read by Claude are only checked for "opens and mentions jobs", so the check costs no AI.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlsplit

from .base_sites import PAGE, base_sites
from .sources import ats, companies, gupy, inhire
from .sources.http import fetch
from .sources.job_ad import JobAd

Site = Mapping[str, Any]
Config = Mapping[str, Any]

log = logging.getLogger(__name__)

JOB_SIGNS = re.compile(
    r"\b(vagas?|jobs?|careers?|carreiras?|oportunidades?|trabalhe conosco|join us|open positions?|candidat"
    r"|apply)\b",
    re.I,
)


def _token(url: str, position: int = 0) -> str:
    parts = [p for p in urlsplit(url).path.split("/") if p]
    return parts[position] if len(parts) > position else ""


def _subdomain(url: str) -> str:
    return urlsplit(url).netloc.split(".")[0]


# system shown on the "Sites de carreira" screen -> the robot's source family (python -m app.robot --sources)
SYSTEM_FAMILY = {
    "Greenhouse": "greenhouse",
    "Lever": "lever",
    "Ashby": "ashby",
    "SmartRecruiters": "smartrecruiters",
    "Workable": "workable",
    "Recruitee": "recruitee",
    "InHire": "inhire",
    "Gupy": "gupy",
    "Workday": "workday",
}


def family_of(site: Site) -> str | None:
    """The source family that collects this site in the daily run; None for pages read by Claude."""
    system = site["sistema"]
    if system in SYSTEM_FAMILY:
        return SYSTEM_FAMILY[system]
    if system != "Portal próprio":
        return None
    host = urlsplit(site["url"]).netloc
    if "eightfold" in host or "careers.microsoft" in host:
        return "eightfold"
    return next((name for name in ("amazon", "capgemini", "ibm") if name in host), None)


def _portal_jobs(site: Site, cfg: Config) -> list[JobAd]:
    """A company's own portal, through the family that collects it."""
    host = urlsplit(site["url"]).netloc
    readers: dict[str | None, Callable[[], list[JobAd]]] = {
        "eightfold": lambda: companies.eightfold(
            [e for e in cfg.get("eightfold", []) if e["host"] == host], ["python"]
        ),
        "amazon": lambda: companies.amazon(["software"]),
        "capgemini": companies.capgemini,
        "ibm": companies.ibm,
    }
    read = readers.get(family_of(site))
    return read() if read else []


def _workday_jobs(site: Site, cfg: Config) -> list[JobAd]:
    match = [w for w in cfg.get("workday", []) if w["host"] in site["url"]]
    return ats.workday(match, cfg.get("workday_termos", ["data"])[:1]) if match else []


def list_jobs(site: Site, cfg: Config) -> list[JobAd]:
    """The jobs the robot can read from this site right now. Raises on failure."""
    url, system = site["url"], site["sistema"]
    readers: dict[str, Callable[[], list[JobAd]]] = {
        "Greenhouse": lambda: ats.greenhouse([_token(url)]),
        "Lever": lambda: ats.lever([_token(url)]),
        "Ashby": lambda: ats.ashby([_token(url)]),
        "SmartRecruiters": lambda: ats.smartrecruiters([_token(url)]),
        "Workable": lambda: ats.workable([_token(url)]),
        "Recruitee": lambda: ats.recruitee([_subdomain(url)]),
        "InHire": lambda: inhire.collect([_subdomain(url)]),
        "Gupy": lambda: gupy.collect_companies([_subdomain(url)]),
        "Workday": lambda: _workday_jobs(site, cfg),
        "Portal próprio": lambda: _portal_jobs(site, cfg),
    }
    if system not in readers:
        raise ValueError(f"unknown system {system}")
    return readers[system]()


def count_jobs(site: Site, cfg: Config) -> int:
    """Number of jobs the robot can read from this site right now. Raises on failure."""
    return len(list_jobs(site, cfg))


def check_page(url: str) -> tuple[int | None, str | None]:
    """Career page read by Claude: (None, None) when it opens and mentions jobs, else (None, reason)."""
    r = fetch("GET", url, attempts=2, first_wait=2)
    if r is None:
        return None, "a página não abriu"
    if not JOB_SIGNS.search(re.sub(r"<[^>]+>", " ", r.text)):
        return None, "a página abriu, mas não mostra sinais de vagas"
    return None, None


def check_all(
    cfg: Config, extra_pages: Sequence[Site] | None = None, workers: int = 6
) -> list[dict[str, Any]]:
    """[{url, last_checked_at, last_found_count, last_error}] for the base sites plus pages people added."""
    sites: list[Site] = [*base_sites(cfg), *({**p, "sistema": PAGE} for p in (extra_pages or []))]
    now = datetime.now(UTC).isoformat()

    def one(site: Site) -> dict[str, Any]:
        found: int | None
        error: str | None
        try:
            if site["sistema"] == PAGE:
                found, error = check_page(site["url"])
            else:
                found = count_jobs(site, cfg)
                error = None if found else "nenhuma vaga retornada pela fonte"
        except Exception as e:  # one broken source must not stop the others
            found, error = None, str(e)[:300]
        return {"url": site["url"], "last_checked_at": now, "last_found_count": found, "last_error": error}

    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(one, sites))
    log.info("%d sites checked, %d with errors", len(results), sum(1 for r in results if r["last_error"]))
    return results
