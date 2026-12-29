"""Gupy: the portal's public search (portal.gupy.io) and each company's page carry the jobs in the page's
__NEXT_DATA__. The old API portal.api.gupy.io/api/v1/jobs was turned off (it answers 404)."""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Mapping
from typing import Any
from urllib.parse import quote

from .http import fetch
from .job_ad import PLATFORM, JobAd, clean_html, iso_date

log = logging.getLogger(__name__)

SEARCH = "https://portal.gupy.io/job-search/term={term}"
BOARD = "https://{slug}.gupy.io/"
WORK_MODES = {"remote": "Remoto", "hybrid": "Híbrido", "on-site": "Presencial"}


def _page_props(html: str) -> dict[str, Any]:
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    props: dict[str, Any] = json.loads(m.group(1)).get("props", {}).get("pageProps", {}) if m else {}
    return props


def _work_mode(place: Mapping[str, Any]) -> str:
    mode: str = place.get("workplaceType", "")
    return WORK_MODES.get(mode, mode)


def read_page(html: str) -> list[JobAd]:
    return [
        JobAd(
            source="Gupy",
            source_type=PLATFORM,
            title=j.get("name", ""),
            company=(j.get("careerPageName") or "").removeprefix("Carreiras ").strip(),
            url=(j.get("jobUrl") or "").split("?")[0],
            location=", ".join(p for p in (j.get("city"), j.get("state")) if p) or "Brasil",
            work_mode=_work_mode(j),
            published_at=iso_date(j.get("publishedDate")),
            description=clean_html(j.get("description", "")),
            extra={"prazo": j.get("applicationDeadline")},
        )
        for j in _page_props(html).get("initialJobList", {}).get("data", [])
    ]


def collect(cfg: Mapping[str, Any]) -> list[JobAd]:
    seen: dict[str, JobAd] = {}
    for term in cfg.get("termos", []):
        r = fetch("GET", SEARCH.format(term=quote(term)))
        for job in read_page(r.text) if r is not None else []:
            seen.setdefault(job.url, job)
    log.info("Gupy: %d jobs", len(seen))
    return list(seen.values())


def read_board(html: str, slug: str) -> list[JobAd]:
    """A company's career page (<slug>.gupy.io): the whole list, without description or date."""
    props = _page_props(html)
    company = (props.get("careerPage") or {}).get("name") or slug
    jobs = []
    for j in props.get("jobs") or []:
        if j.get("type") == "vacancy_type_talent_pool":
            continue
        place = j.get("workplace") or {}
        address = place.get("address") or {}
        jobs.append(
            JobAd(
                source=f"Gupy ({company})",
                source_type=PLATFORM,
                title=j.get("title", ""),
                company=company,
                url=f"https://{slug}.gupy.io/jobs/{j['id']}",
                location=", ".join(p for p in (address.get("city"), address.get("stateShortName")) if p)
                or "Brasil",
                work_mode=_work_mode(place),
            )
        )
    return jobs


def collect_companies(slugs: list[str]) -> list[JobAd]:
    jobs = []
    for slug in slugs:
        r = fetch("GET", BOARD.format(slug=slug))
        if r is not None:
            jobs += read_board(r.text, slug)
    log.info("Gupy (companies): %d jobs", len(jobs))
    return jobs
