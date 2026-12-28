"""Which of the collected jobs go on, for each profile: the new ones, then the ones the triage keeps."""

from __future__ import annotations

import logging
import re
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime

from app.modules.collection import JobAd, daily, health
from app.modules.collection.base_sites import base_sites
from app.modules.enrichment import EnrichedJob, SearchProfile, engines, triage_jobs
from app.modules.jobs import work_mode_of
from app.modules.matching import MatchDecision

from .gathering import Config, Report, complete_descriptions
from .processing import Policy, Result
from .store import KnownKeys

log = logging.getLogger(__name__)

# sources that only give the date on the job's own page
DATE_IN_DETAIL = ("InHire", "Workday")


def _excluded(cfg: Config) -> Callable[[JobAd], bool]:
    """Companies never searched (`empresas_excluir`, a pattern)."""
    if not cfg.get("empresas_excluir"):
        return lambda job: False
    pattern = re.compile(cfg["empresas_excluir"], re.IGNORECASE)
    return lambda job: bool(pattern.search(job.company))


def select(  # noqa: PLR0913, PLR0917 - the profile, the jobs, what is stored, and the run's limits
    profile: SearchProfile,
    collected: Sequence[JobAd],
    known: KnownKeys,
    cfg: Config,
    limit: int | None = None,
    window: daily.Window | None = None,
) -> list[JobAd]:
    """The profile's new jobs: they pass its filter and are not stored yet; the newest first, up to the limit
    (None: the profile's; 0: no limit).

    window: the run's collection window (docs/plan.md step 12); without it (runs without the database) the
    profile filter's dias_max decides and jobs without a date pass."""
    recent = window.allows if window else profile.job_filter.is_recent
    excluded = _excluded(cfg)
    links, titles = set(known[0]), set(known[1])
    new = []
    for job in collected:
        if not job.url or not profile.job_filter.accepts(job) or (job.published_at and not recent(job)):
            continue
        if excluded(job) or job.url_key in links or job.title_key in titles:
            continue
        links.add(job.url_key)
        titles.add(job.title_key)
        new.append(job)
    # read those dates before sorting, or the jobs would fall to the end of the line
    undated = [job for job in new if job.published_at is None and job.source.startswith(DATE_IN_DETAIL)]
    complete_descriptions(undated, cfg)
    new = [job for job in new if recent(job)]
    new.sort(key=lambda job: job.published_at.timestamp() if job.published_at else 0, reverse=True)
    top = limit if limit is not None else profile.max_jobs
    if top <= 0:
        log.info("[%s] %d new jobs passed the filter; processing all", profile.label, len(new))
        return new
    log.info("[%s] %d new jobs passed the filter; processing up to %d", profile.label, len(new), top)
    return new[:top]


def ruled_out(job: JobAd, decision: MatchDecision) -> EnrichedJob:
    """A job the triage dropped: only what is needed to store it as "Não aderente" (no resume)."""
    return EnrichedJob(
        job,
        {
            "aderente": False,
            "vaga_aberta": True,
            "motivo": decision.reason or "descartada na triagem",
            "idioma": "pt",
            "frente": "",
            "salario": "",
            "plano_saude": "Não informado",
            "contrato": "",
            "titulo": job.title,
            "empresa": job.company,
            "tipo": work_mode_of(job.work_mode),
            "localizacao": job.location,
            "senioridade": "",
            "atividades": "",
            "requisitos": "",
            "beneficios": "",
            "sobre_mim": "",
            "curriculo": None,
            "match_rule": decision.rule,
            "match_score": decision.score,
        },
    )


def _verdicts(profile: SearchProfile, jobs: Sequence[JobAd], policy: Policy) -> list[MatchDecision]:
    if policy.ai.decision and policy.ai.triage:
        answers = triage_jobs(jobs, profile.preferences)
        return [MatchDecision(answers[i][0], None, "", answers[i][1]) for i in range(len(jobs))]
    return [engines.decide(job, profile, match=policy.match) for job in jobs]


def triage(
    selection: dict[str, list[JobAd]],
    profiles: Sequence[SearchProfile],
    results: Mapping[str, Result],
    policy: Policy,
) -> None:
    """A cheap look (Haiku, in batches, or the engine's rules) before the full analysis: what falls here is
    stored as "Não aderente", and its description is never requested from the source."""
    for p in profiles:
        jobs = selection[p.id]
        if not jobs:
            continue
        kept = []
        for job, decision in zip(jobs, _verdicts(p, jobs, policy), strict=True):
            if decision.is_match:
                kept.append(job)
            else:
                results[p.id].ruled_out.append(ruled_out(job, decision))
        log.info("[%s] triage: %d of %d go on to the full analysis", p.label, len(kept), len(jobs))
        selection[p.id] = kept


def check_sample(  # noqa: PLR0913, PLR0917 - what was searched, what arrived, and the day's settings
    cfg: Config,
    profiles: Sequence[SearchProfile],
    collected: Sequence[JobAd],
    known: Mapping[str, KnownKeys],
    report: Report,
    settings: daily.Settings,
    now: datetime,
) -> list[daily.SampleResult]:
    """Sample check (#21): the day's sites of the sources read in this run, read again on their own. A sampled
    job that some profile would search for must have arrived: collected now or stored for a profile."""
    families = {daily.family_of_key(k) for k in report}
    sites = [s for s in base_sites(cfg) if health.family_of(s) in families]
    links = {job.url_key for job in collected}.union(*(k[0] for k in known.values()))
    titles = {job.title_key for job in collected}.union(*(k[1] for k in known.values()))
    excluded = _excluded(cfg)

    def eligible(job: JobAd) -> bool:
        return not excluded(job) and any(p.job_filter.accepts(job) for p in profiles)

    return daily.sample_check(
        sites, lambda site: health.list_jobs(site, cfg), (links, titles), eligible, settings, now.date()
    )
