"""Source health check: for every site in the robot's base, read it the same way the robot does and record
how many jobs came back (or the error). Results show on the "Sites de carreira" screen.

Career pages read by Claude are only checked for "opens and mentions jobs", so the check costs no AI.
"""
from __future__ import annotations

import logging
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from urllib.parse import urlsplit

from .catalogo_sites import PAGINA, sites_da_base
from app.modules.collection.sources import ats, companies, gupy, inhire
from app.modules.collection.sources.http import fetch
from app.modules.collection.sources.job_ad import JobAd

log = logging.getLogger(__name__)

JOB_SIGNS = re.compile(
    r"\b(vagas?|jobs?|careers?|carreiras?|oportunidades?|trabalhe conosco|join us|open positions?|candidat|apply)\b", re.I
)


def _token(url: str, position: int = 0) -> str:
    parts = [p for p in urlsplit(url).path.split("/") if p]
    return parts[position] if len(parts) > position else ""


def _subdomain(url: str) -> str:
    return urlsplit(url).netloc.split(".")[0]


# system shown on the "Sites de carreira" screen -> the robot's source family (python -m vagas --fontes)
SYSTEM_FAMILY = {
    "Greenhouse": "greenhouse", "Lever": "lever", "Ashby": "ashby", "SmartRecruiters": "smartrecruiters",
    "Workable": "workable", "Recruitee": "recruitee", "InHire": "inhire", "Gupy": "gupy", "Workday": "workday",
}


def family_of(site: dict) -> str | None:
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


def list_jobs(site: dict, cfg: dict) -> list[JobAd]:
    """The jobs the robot can read from this site right now. Raises on failure."""
    url, system = site["url"], site["sistema"]
    if system == "Greenhouse":
        return ats.greenhouse([_token(url)])
    if system == "Lever":
        return ats.lever([_token(url)])
    if system == "Ashby":
        return ats.ashby([_token(url)])
    if system == "SmartRecruiters":
        return ats.smartrecruiters([_token(url)])
    if system == "Workable":
        return ats.workable([_token(url)])
    if system == "Recruitee":
        return ats.recruitee([_subdomain(url)])
    if system == "InHire":
        return inhire.collect([_subdomain(url)])
    if system == "Gupy":
        return gupy.collect_companies([_subdomain(url)])
    if system == "Workday":
        match = [w for w in cfg.get("workday", []) if w["host"] in url]
        return ats.workday(match, cfg.get("workday_termos", ["data"])[:1]) if match else []
    if system == "Portal próprio":
        family = family_of(site)
        if family == "eightfold":
            host = urlsplit(url).netloc
            return companies.eightfold([e for e in cfg.get("eightfold", []) if e["host"] == host], ["python"])
        if family == "amazon":
            return companies.amazon(["software"])
        if family == "capgemini":
            return companies.capgemini()
        if family == "ibm":
            return companies.ibm()
        return []
    raise ValueError(f"unknown system {system}")


def count_jobs(site: dict, cfg: dict) -> int:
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


def check_all(cfg: dict, extra_pages: list[dict] | None = None, workers: int = 6) -> list[dict]:
    """[{url, last_checked_at, last_found_count, last_error}] for the base sites plus pages people added."""
    sites = sites_da_base(cfg) + [{**p, "sistema": PAGINA} for p in (extra_pages or [])]
    now = datetime.now(timezone.utc).isoformat()

    def one(site: dict) -> dict:
        try:
            if site["sistema"] == PAGINA:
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


def save(banco, results: list[dict]) -> None:
    """Writes each result onto its row (matched by url)."""
    for r in results:
        resp = banco.http.patch(
            f"{banco.url}/sites_carreira",
            params={"url": f"eq.{r['url']}"},
            json={k: r[k] for k in ("last_checked_at", "last_found_count", "last_error")},
            headers={"Prefer": "return=minimal"},
            timeout=60,
        )
        resp.raise_for_status()
