"""LinkedIn without a login, through the public pages (jobs-guest) it serves to visitors.

No account and no cookie: the person's own account is never at risk. LinkedIn limits visitors (HTTP 429), so
there are pauses between requests. Posts of the feed (linkedin.com/posts) need a login: Claude's web search
covers them."""

from __future__ import annotations

import logging
import random
import re
import time
from collections.abc import Mapping
from html import unescape
from typing import Any
from urllib.parse import urlencode

from .http import fetch
from .job_ad import PLATFORM, JobAd, clean_html, iso_date

log = logging.getLogger(__name__)

SEARCH = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
DETAIL = "https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{id}"
PAGE = 25
BRAZIL = 106057199


def _text(block: str, css_class: str) -> str:
    m = re.search(rf'class="[^"]*\b{re.escape(css_class)}\b[^"]*"[^>]*>(.*?)</', block, re.S)
    return unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip() if m else ""


def read_cards(html: str) -> list[JobAd]:
    jobs = []
    for block in html.split('data-entity-urn="urn:li:jobPosting:')[1:]:
        found = re.match(r"\d+", block)
        if not found:
            continue
        job_id = found.group(0)
        day = re.search(r'datetime="(\d{4}-\d{2}-\d{2})"', block)
        jobs.append(
            JobAd(
                source="LinkedIn Vagas",
                source_type=PLATFORM,
                title=_text(block, "base-search-card__title"),
                company=_text(block, "base-search-card__subtitle"),
                url=f"https://www.linkedin.com/jobs/view/{job_id}",
                location=_text(block, "job-search-card__location"),
                published_at=iso_date(day.group(1)) if day else None,
                extra={"linkedin_id": job_id},
            )
        )
    return jobs


def read_detail(html: str) -> tuple[str, dict[str, str]]:
    """The description, and the criteria LinkedIn lists beside it ({"Nível de experiência": "Pleno"})."""
    m = re.search(r'class="show-more-less-html__markup[^"]*"[^>]*>(.*?)</div>', html, re.S)
    criteria = re.findall(
        r'description__job-criteria-subheader">\s*(.*?)\s*</h3>'
        r".*?description__job-criteria-text[^>]*>\s*(.*?)\s*</span>",
        html,
        re.S,
    )
    return clean_html(m.group(1)) if m else "", {unescape(name): unescape(value) for name, value in criteria}


def _pause(cfg: Mapping[str, Any]) -> None:
    shortest, longest = cfg.get("pausa_segundos", [2, 5])
    time.sleep(random.uniform(shortest, longest))  # noqa: S311 - a pause, not a secret


def collect(cfg: Mapping[str, Any]) -> list[JobAd]:
    seen: dict[str, JobAd] = {}
    for term in cfg.get("termos", []):
        for page in range(cfg.get("paginas_por_termo", 1)):
            params = {
                "keywords": term,
                "geoId": cfg.get("geo_id", BRAZIL),
                "f_TPR": f"r{cfg.get('periodo_segundos', 86400)}",
                "start": page * PAGE,
            }
            if cfg.get("so_remoto"):
                params["f_WT"] = 2
            r = fetch("GET", f"{SEARCH}?{urlencode(params)}")
            _pause(cfg)
            if r is None or not r.text.strip():
                break
            cards = read_cards(r.text)
            for job in cards:
                if cfg.get("so_remoto"):
                    job.work_mode = "Remoto"
                seen.setdefault(job.extra["linkedin_id"], job)
            if len(cards) < PAGE:
                break
    log.info("LinkedIn: %d jobs in the cards", len(seen))
    return list(seen.values())


def complete(job: JobAd, cfg: Mapping[str, Any]) -> None:
    """Reads the whole description; only for the jobs that passed the filter."""
    r = fetch("GET", DETAIL.format(id=job.extra["linkedin_id"]))
    _pause(cfg)
    if r is None:
        return
    job.description, criteria = read_detail(r.text)
    if criteria:
        job.extra["criterios"] = criteria
