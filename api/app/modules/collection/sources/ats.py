"""Recruiting systems with a public API: Greenhouse, Lever, Ashby, SmartRecruiters, Workday, Workable,
Recruitee. All of them are DIRECT: the job comes from the company's own system."""

from __future__ import annotations

import logging
from collections.abc import Iterable
from datetime import UTC, datetime
from typing import Any

from .http import fetch, get_json
from .job_ad import DIRECT, JobAd, clean_html, iso_date

log = logging.getLogger(__name__)


def _join(parts: Iterable[str | None], separator: str = ", ") -> str:
    return separator.join(p for p in parts if p)


def _mode(remote: object, hybrid: object = False) -> str:
    return "Remote" if remote else ("Hybrid" if hybrid else "")


def greenhouse(boards: list[str]) -> list[JobAd]:
    jobs = []
    for board in boards:
        data = get_json(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true")
        if not data:
            continue
        company = board
        for j in data.get("jobs", []):
            company = j.get("company_name") or company
            jobs.append(
                JobAd(
                    source=f"Greenhouse ({company})",
                    source_type=DIRECT,
                    title=j.get("title", ""),
                    company=company,
                    url=j.get("absolute_url", ""),
                    location=(j.get("location") or {}).get("name", ""),
                    published_at=iso_date(j.get("first_published") or j.get("updated_at")),
                    description=clean_html(j.get("content", "")),
                )
            )
    log.info("Greenhouse: %d jobs", len(jobs))
    return jobs


def lever(companies: list[str]) -> list[JobAd]:
    jobs = []
    for name in companies:
        data = get_json(f"https://api.lever.co/v0/postings/{name}?mode=json")
        if not isinstance(data, list):
            continue
        for j in data:
            where = j.get("categories") or {}
            lists = "\n".join(
                f"{part.get('text')}:\n{clean_html(part.get('content', ''))}" for part in j.get("lists", [])
            )
            created = j.get("createdAt")
            jobs.append(
                JobAd(
                    source=f"Lever ({name})",
                    source_type=DIRECT,
                    title=j.get("text", ""),
                    company=name,
                    url=j.get("hostedUrl", ""),
                    location=", ".join(where.get("allLocations") or [where.get("location", "")]),
                    work_mode=j.get("workplaceType", ""),
                    published_at=datetime.fromtimestamp(created / 1000, UTC) if created else None,
                    description=_join((j.get("descriptionPlain"), lists, j.get("additionalPlain")), "\n"),
                )
            )
    log.info("Lever: %d jobs", len(jobs))
    return jobs


def ashby(organizations: list[str]) -> list[JobAd]:
    jobs = []
    for org in organizations:
        data = get_json(f"https://api.ashbyhq.com/posting-api/job-board/{org}?includeCompensation=true")
        if not data:
            continue
        for j in data.get("jobs", []):
            if j.get("isListed") is False:
                continue
            places = [j.get("location", "")] + [
                s.get("location", "") for s in j.get("secondaryLocations", [])
            ]
            jobs.append(
                JobAd(
                    source=f"Ashby ({org})",
                    source_type=DIRECT,
                    title=j.get("title", ""),
                    company=org,
                    url=j.get("jobUrl", ""),
                    location=_join(places),
                    work_mode=j.get("workplaceType", "") or _mode(j.get("isRemote")),
                    published_at=iso_date(j.get("publishedAt")),
                    description=j.get("descriptionPlain", ""),
                    extra={"remuneracao": (j.get("compensation") or {}).get("compensationTierSummary")},
                )
            )
    log.info("Ashby: %d jobs", len(jobs))
    return jobs


def smartrecruiters(companies: list[str]) -> list[JobAd]:
    jobs = []
    for company in companies:
        postings = f"https://api.smartrecruiters.com/v1/companies/{company}/postings"
        data = get_json(f"{postings}?country=br&limit=100")
        if not data:
            continue
        for j in data.get("content", []):
            place = j.get("location") or {}
            jobs.append(
                JobAd(
                    source=f"SmartRecruiters ({company})",
                    source_type=DIRECT,
                    title=j.get("name", ""),
                    company=(j.get("company") or {}).get("name", company),
                    url=f"https://jobs.smartrecruiters.com/{company}/{j.get('id')}",
                    location=_join((place.get("city"), place.get("region"), "Brasil")),
                    work_mode=_mode(place.get("remote"), place.get("hybrid")),
                    published_at=iso_date(j.get("releasedDate")),
                    extra={"detail": f"{postings}/{j.get('id')}"},
                )
            )
    log.info("SmartRecruiters: %d jobs", len(jobs))
    return jobs


def complete_smartrecruiters(job: JobAd) -> None:
    data = get_json(job.extra["detail"])
    if not data:
        return
    sections = (data.get("jobAd") or {}).get("sections") or {}
    job.description = "\n".join(
        f"{s.get('title', '')}\n{clean_html(s.get('text', ''))}"
        for s in sections.values()
        if isinstance(s, dict)
    )


def workday(sites: list[dict[str, Any]], terms: list[str]) -> list[JobAd]:
    jobs: dict[str, JobAd] = {}
    for s in sites:
        base = f"https://{s['host']}/wday/cxs/{s['tenant']}/{s['site']}"
        # some sites (PwC) find nothing with "<term> Brazil": they have their own searches in the config
        searches = s.get("buscas") or [f"{t} Brazil" for t in terms]
        for search in searches:
            body = {"appliedFacets": {}, "limit": 20, "offset": 0, "searchText": search}
            r = fetch("POST", f"{base}/jobs", json=body)
            if r is None:
                continue
            for j in r.json().get("jobPostings", []):
                path = j.get("externalPath", "")
                url = f"https://{s['host']}/{s['site']}{path}"
                jobs.setdefault(
                    url,
                    JobAd(
                        source=f"Workday ({s['empresa']})",
                        source_type=DIRECT,
                        title=j.get("title", ""),
                        company=s["empresa"],
                        url=url,
                        location=j.get("locationsText", ""),
                        extra={"detail": f"{base}{path}", "posted": j.get("postedOn")},
                    ),
                )
    log.info("Workday: %d jobs", len(jobs))
    return list(jobs.values())


def complete_workday(job: JobAd) -> None:
    info = (get_json(job.extra["detail"]) or {}).get("jobPostingInfo") or {}
    job.description = clean_html(info.get("jobDescription", ""))
    job.location = info.get("location", job.location)
    job.published_at = iso_date(info.get("startDate")) or job.published_at


def workable(accounts: list[str]) -> list[JobAd]:
    """The public widget's endpoint (what companies put on their sites).

    Do not use the search /api/v3/accounts/<x>/jobs in bulk: Workable blocks the IP for 24 hours."""
    jobs = []
    for account in accounts:
        data = get_json(f"https://apply.workable.com/api/v1/widget/accounts/{account}?details=true")
        if not data:
            continue
        company = data.get("name") or account
        for j in data.get("jobs", []):
            places = j.get("locations") or [{"country": j.get("country"), "city": j.get("city")}]
            jobs.append(
                JobAd(
                    source=f"Workable ({company})",
                    source_type=DIRECT,
                    title=j.get("title", ""),
                    company=company,
                    url=j.get("url") or j.get("shortlink", ""),
                    location="; ".join(_join((p.get("city"), p.get("country"))) for p in places),
                    work_mode=_mode(str(j.get("telecommuting")).lower() == "true"),
                    published_at=iso_date(j.get("published_on")),
                    description=clean_html(j.get("description", "")),
                )
            )
    log.info("Workable: %d jobs", len(jobs))
    return jobs


def recruitee(companies: list[str]) -> list[JobAd]:
    jobs = []
    for name in companies:
        data = get_json(f"https://{name}.recruitee.com/api/offers/")
        if not data:
            continue
        for j in data.get("offers", []):
            company = j.get("company_name") or name
            jobs.append(
                JobAd(
                    source=f"Recruitee ({company})",
                    source_type=DIRECT,
                    title=j.get("title", ""),
                    company=company,
                    url=j.get("careers_url", ""),
                    location=_join((j.get("city"), j.get("country"))),
                    work_mode=_mode(j.get("remote"), j.get("hybrid")),
                    published_at=iso_date(j.get("published_at")),
                    description=clean_html(
                        (j.get("description") or "") + "\n" + (j.get("requirements") or "")
                    ),
                )
            )
    log.info("Recruitee: %d jobs", len(jobs))
    return jobs
