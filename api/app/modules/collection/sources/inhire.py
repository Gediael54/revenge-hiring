"""InHire: each company has <company>.inhire.app; the public API knows the company by the X-Tenant header."""

from __future__ import annotations

import logging

from .http import get_json
from .job_ad import DIRECT, JobAd, clean_html, iso_date

log = logging.getLogger(__name__)

API = "https://api.inhire.app/job-posts/public/pages"
WORK_MODES = {"Remote": "Remoto", "Hybrid": "Híbrido", "OnSite": "Presencial", "On-site": "Presencial"}


def collect(tenants: list[str]) -> list[JobAd]:
    jobs = []
    for tenant in tenants:
        data = get_json(API, headers={"X-Tenant": tenant})
        if not data:
            continue
        company = data.get("tenantName") or tenant
        for j in data.get("jobsPage") or []:
            if j.get("status") != "published":
                continue
            mode = j.get("workplaceType", "")
            jobs.append(
                JobAd(
                    source=f"InHire ({company})",
                    source_type=DIRECT,
                    title=j.get("displayName", ""),
                    company=company,
                    url=f"https://{tenant}.inhire.app/vagas/{j['jobId']}",
                    location=j.get("location", ""),
                    work_mode=WORK_MODES.get(mode, mode),
                    extra={"inhire": (tenant, j["jobId"])},
                )
            )
    log.info("InHire: %d jobs", len(jobs))
    return jobs


def complete(job: JobAd) -> None:
    tenant, job_id = job.extra["inhire"]
    d = get_json(f"{API}/{job_id}", headers={"X-Tenant": tenant})
    if not d:
        return
    job.description = clean_html(d.get("description", ""))
    job.published_at = iso_date(d.get("lastPublishedAt") or d.get("publishedAt"))
    if d.get("contractType"):
        job.extra["contrato"] = ", ".join(d["contractType"])
