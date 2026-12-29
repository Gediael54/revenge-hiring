"""Career portals of big companies that answer public JSON. Each one was checked with curl on 2026-12-15."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

from .http import SourceDownError, fetch, get_json, require_json
from .job_ad import DIRECT, JobAd, clean_html, iso_date

log = logging.getLogger(__name__)

EIGHTFOLD_WORK_MODES = {
    "remote_local": "Remoto",
    "remote": "Remoto",
    "hybrid": "Híbrido",
    "onsite": "Presencial",
}
CAPGEMINI_PAGE = 50
CAPGEMINI_MAX_PAGES = 5


def eightfold(sites: list[dict[str, Any]], terms: list[str]) -> list[JobAd]:
    """Eightfold PCSX (Mercado Livre, Microsoft). site = {empresa, host, dominio}."""
    jobs: dict[str, JobAd] = {}
    for s in sites:
        for term in terms:
            data = get_json(
                f"https://{s['host']}/api/pcsx/search",
                params={"domain": s["dominio"], "query": term, "location": "Brazil", "start": 0},
            )
            for p in ((data or {}).get("data") or {}).get("positions") or []:
                url = f"https://{s['host']}/careers/job/{p['id']}"
                posted = p.get("postedTs")
                jobs.setdefault(
                    url,
                    JobAd(
                        source=f"Portal {s['empresa']}",
                        source_type=DIRECT,
                        title=p.get("name", ""),
                        company=s["empresa"],
                        url=url,
                        location="; ".join(p.get("locations") or []),
                        work_mode=EIGHTFOLD_WORK_MODES.get(p.get("workLocationOption") or "", ""),
                        published_at=datetime.fromtimestamp(int(posted), UTC) if posted else None,
                        extra={"eightfold": (s["host"], s["dominio"], p["id"])},
                    ),
                )
    log.info("Eightfold: %d jobs", len(jobs))
    return list(jobs.values())


def complete_eightfold(job: JobAd) -> None:
    host, domain, position = job.extra["eightfold"]
    data = get_json(
        f"https://{host}/api/pcsx/position_details", params={"position_id": position, "domain": domain}
    )
    job.description = clean_html(((data or {}).get("data") or {}).get("jobDescription", ""))


def _amazon_day(text: str) -> datetime | None:
    try:
        return datetime.strptime(text, "%B %d, %Y")
    except ValueError:
        return None


def amazon(terms: list[str]) -> list[JobAd]:
    sections = {
        "description": "Descrição",
        "basic_qualifications": "Requisitos",
        "preferred_qualifications": "Desejável",
    }
    jobs: dict[str, JobAd] = {}
    for term in terms:
        data = get_json(
            "https://www.amazon.jobs/en/search.json",
            params={
                "normalized_country_code[]": "BRA",
                "result_limit": 50,
                "offset": 0,
                "base_query": term,
            },
        )
        for j in (data or {}).get("jobs", []):
            url = "https://www.amazon.jobs" + j.get("job_path", "")
            text = "\n".join(f"{t}:\n{clean_html(j[c])}" for c, t in sections.items() if j.get(c))
            jobs.setdefault(
                url,
                JobAd(
                    source="Portal Amazon",
                    source_type=DIRECT,
                    title=j.get("title", ""),
                    company="Amazon",
                    url=url,
                    location=j.get("normalized_location", ""),
                    published_at=_amazon_day(j.get("posted_date", "")),
                    description=text,
                ),
            )
    log.info("Amazon: %d jobs", len(jobs))
    return list(jobs.values())


def capgemini() -> list[JobAd]:
    jobs: list[JobAd] = []
    for page in range(1, CAPGEMINI_MAX_PAGES + 1):
        # the API the public page calls (https://www.capgemini.com/br-pt/jobs/); the old one answers 403
        # (2026-12-28)
        data = (require_json if page == 1 else get_json)(
            "https://cg-jobstream-api.azurewebsites.net/api/job-search",
            attempts=2,
            params={"country_code": "br-pt", "size": CAPGEMINI_PAGE, "page": page},
        )
        batch = (data or {}).get("data") or []
        jobs.extend(
            JobAd(
                source="Portal Capgemini",
                source_type=DIRECT,
                title=j.get("title", ""),
                company="Capgemini",
                url=j.get("apply_job_url", ""),
                location=j.get("location", ""),
                published_at=iso_date(j.get("indexed_at")),
                description=j.get("description_stripped") or clean_html(j.get("description", "")),
            )
            for j in batch
        )
        if len(batch) < CAPGEMINI_PAGE:
            break
    log.info("Capgemini: %d jobs", len(jobs))
    return jobs


def ibm() -> list[JobAd]:
    body = {
        "appId": "careers",
        "scopes": ["careers2"],
        "query": {"bool": {"must": []}},
        "post_filter": {"term": {"field_keyword_05": "Brazil"}},
        "size": 100,
        "from": 0,
        "lang": "zz",
        "sm": {"query": "", "lang": "zz"},
        "_source": ["_id", "title", "url", "field_keyword_19", "description"],
    }
    r = fetch("POST", "https://www-api.ibm.com/search/api/v2", json=body)
    if r is None:
        raise SourceDownError("sem resposta de www-api.ibm.com")
    found = [h.get("_source", {}) for h in (r.json().get("hits") or {}).get("hits", [])]
    jobs = [
        JobAd(
            source="Portal IBM",
            source_type=DIRECT,
            title=j.get("title", ""),
            company="IBM",
            url=j.get("url", ""),
            location=j.get("field_keyword_19", ""),
            description=clean_html(j.get("description", "")),
        )
        for j in found
    ]
    log.info("IBM: %d jobs", len(jobs))
    return jobs
