"""Reading the sources: every job they have now, before any profile is looked at."""

from __future__ import annotations

import logging
from collections.abc import Callable, Collection, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any

from app.modules.collection import JobAd, daily
from app.modules.collection.sources import ats, companies, gupy, inhire, linkedin, solides, web_search
from app.modules.enrichment import SearchProfile

Config = dict[str, Any]
Report = dict[str, daily.SourceResult]

log = logging.getLogger(__name__)

SOURCES = (
    "linkedin",
    "gupy",
    "solides",
    "greenhouse",
    "lever",
    "ashby",
    "smartrecruiters",
    "workday",
    "inhire",
    "workable",
    "recruitee",
    "eightfold",
    "amazon",
    "capgemini",
    "ibm",
    "carreiras",
    "web",
)
CAREER_PAGES = "carreiras"
WITHOUT_CLAUDE = frozenset(SOURCES) - {CAREER_PAGES, "web"}

COMPLETED = "_completed"  # key in JobAd.extra: its detail page was already read


def _readers(
    cfg: Config, profiles: Sequence[SearchProfile], page_errors: dict[str, str]
) -> dict[str, Callable[[], list[JobAd]]]:
    portal_terms = cfg.get("termos_portais", ["python"])
    gupy_cfg = cfg.get("gupy", {})
    return {
        "linkedin": lambda: linkedin.collect(cfg.get("linkedin", {})),
        "gupy": lambda: gupy.collect(gupy_cfg) + gupy.collect_companies(gupy_cfg.get("empresas", [])),
        "greenhouse": lambda: ats.greenhouse(cfg.get("greenhouse", [])),
        "lever": lambda: ats.lever(cfg.get("lever", [])),
        "ashby": lambda: ats.ashby(cfg.get("ashby", [])),
        "smartrecruiters": lambda: ats.smartrecruiters(cfg.get("smartrecruiters", [])),
        "inhire": lambda: inhire.collect(cfg.get("inhire", [])),
        "solides": lambda: solides.collect(cfg.get("solides", {})),
        "workable": lambda: ats.workable(cfg.get("workable", [])),
        "recruitee": lambda: ats.recruitee(cfg.get("recruitee", [])),
        "workday": lambda: ats.workday(cfg.get("workday", []), cfg.get("workday_termos", ["data"])),
        "eightfold": lambda: companies.eightfold(cfg.get("eightfold", []), portal_terms),
        "amazon": lambda: companies.amazon(portal_terms) if cfg.get("amazon") else [],
        "capgemini": lambda: companies.capgemini() if cfg.get("capgemini") else [],
        "ibm": lambda: companies.ibm() if cfg.get("ibm") else [],
        CAREER_PAGES: lambda: web_search.career_pages(cfg.get("paginas_carreira", []), errors=page_errors),
        # one web search per profile: each looks for different roles
        "web": lambda: [
            job for p in profiles for job in web_search.open_search(cfg.get("busca_web", {}), p.preferences)
        ],
    }


def collect(
    cfg: Config,
    sources: Collection[str] | None,
    profiles: Sequence[SearchProfile],
    report: Report | None = None,
) -> list[JobAd]:
    """Reads the chosen sources (None: all) in parallel. Each job is tagged with its source (daily.SOURCE);
    `report` receives one result per configured source and per career page: how many jobs, or the error."""
    page_errors: dict[str, str] = {}
    readers = _readers(cfg, profiles, page_errors)
    chosen = {name: read for name, read in readers.items() if not sources or name in sources}
    jobs: list[JobAd] = []
    if not chosen:
        return jobs
    results: Report = {}
    with ThreadPoolExecutor(max_workers=len(chosen)) as pool:
        futures = {pool.submit(read): name for name, read in chosen.items()}
        for future in as_completed(futures):
            name = futures[future]
            try:
                found = future.result()
            except Exception as e:  # one source down does not stop the others
                log.exception("source %s failed", name)
                results[name] = daily.SourceResult(name, error=str(e)[:300] or type(e).__name__)
                continue
            for job in found:
                job.extra[daily.SOURCE] = name
            results[name] = daily.SourceResult(name, found=len(found))
            jobs += found
    if report is not None:
        report.update({k: r for k, r in results.items() if daily.configured(cfg, k, len(profiles))})
        family = report.get(CAREER_PAGES)
        if family:
            # each page is alerted on its own; the family row only keeps the total (and a crash of it all)
            family.alert_on_zero = False
            if not family.error:
                read_from_pages = [job for job in jobs if daily.source_of(job) == CAREER_PAGES]
                report.update(
                    daily.page_results(cfg.get("paginas_carreira", []), read_from_pages, page_errors)
                )
    return jobs


def _complete(job: JobAd, cfg: Config) -> None:
    try:
        if job.source.startswith("LinkedIn") and not job.description:
            linkedin.complete(job, cfg.get("linkedin", {}))
        elif job.source.startswith("SmartRecruiters"):
            ats.complete_smartrecruiters(job)
        elif job.source.startswith("Workday"):
            ats.complete_workday(job)
        elif job.source.startswith("InHire"):
            inhire.complete(job)
        elif "eightfold" in job.extra:
            companies.complete_eightfold(job)
    except Exception:
        log.exception("could not read the description of %s", job.url)


def complete_descriptions(jobs: Sequence[JobAd], cfg: Config) -> None:
    """Reads the jobs' own pages. LinkedIn goes one by one (its pauses avoid a block), the rest together."""
    pending = [job for job in jobs if not job.extra.get(COMPLETED)]
    for job in pending:
        job.extra[COMPLETED] = True
    queue = [job for job in pending if job.source.startswith("LinkedIn")]
    others = [job for job in pending if not job.source.startswith("LinkedIn")]
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(lambda job: _complete(job, cfg), others))
    for job in queue:
        _complete(job, cfg)
