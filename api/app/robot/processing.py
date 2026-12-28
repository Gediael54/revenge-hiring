"""The full analysis of the selected jobs: Claude or the engines, step by step (docs/engines.md)."""

from __future__ import annotations

import logging
import os
from collections.abc import Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field, fields
from typing import Any

from app.modules.collection import PLATFORM, JobAd
from app.modules.enrichment import EnrichedJob, SearchProfile, engines, enrich, write_parts
from app.modules.matching import DEFAULT_THRESHOLD, MatchSettings
from app.shared.claude import ClaudeError

from .store import RobotStore

log = logging.getLogger(__name__)

ABOUT_ME, RESUME = "sobre_mim", "curriculo"  # the texts, as named in enrichment.SCHEMA
MANUAL_SOURCE = "Adicionada manualmente"


@dataclass(frozen=True)
class AiSettings:
    """Where Claude is used (config/fontes.yaml, block "ai"); a missing key keeps Claude."""

    decision: bool = True
    triage: bool = True
    enrichment: bool = True
    about_me: bool = True
    resume: bool = True
    fallback: bool = True

    @classmethod
    def from_config(cls, cfg: Mapping[str, Any]) -> AiSettings:
        names = {f.name for f in fields(cls)}
        return cls(**{k: bool(v) for k, v in (cfg.get("ai") or {}).items() if k in names})

    @property
    def engine_texts(self) -> frozenset[str]:
        """The texts the engines write."""
        return frozenset(k for k, on in ((ABOUT_ME, self.about_me), (RESUME, self.resume)) if not on)


@dataclass(frozen=True)
class Policy:
    """How a run reads and decides jobs."""

    ai: AiSettings = field(default_factory=AiSettings)
    match: MatchSettings = field(default_factory=MatchSettings)


def match_threshold(cfg: Mapping[str, Any]) -> int:
    return int((cfg.get("engines") or {}).get("match_threshold", DEFAULT_THRESHOLD))


def enrich_job(p: SearchProfile, job: JobAd, policy: Policy, manual: bool = False) -> EnrichedJob:
    """One job for one profile, plus the deterministic 'competencias_vaga' (asked skills, have or missing)."""
    e = _read(p, job, policy, manual)
    if not policy.ai.decision:
        # the engine's verdict is final, whoever wrote the fields: it replaces Claude's opinion on the match.
        # A job Claude found closed stays closed.
        d = engines.decide(e.job, p, match=policy.match)
        e.data.update(aderente=d.is_match, motivo=d.reason, match_rule=d.rule, match_score=d.score)
    if e.data.get("competencias_vaga") is None:
        e.data["competencias_vaga"] = engines.job_skills_for(job, p)
    return e


def _read(p: SearchProfile, job: JobAd, policy: Policy, manual: bool) -> EnrichedJob:
    """Profiles the engines cannot read (neither "Meu Perfil" nor its text) always go through Claude."""
    ai = policy.ai
    by_engines = ai.engine_texts
    if ai.enrichment and not by_engines:
        return enrich(job, p.text, p.preferences)
    if p.base is None:
        log.info(
            "[%s] nothing the engines can read in the profile: %s goes fully through Claude", p.label, job.url
        )
        return enrich(job, p.text, p.preferences)
    if ai.enrichment:
        e = enrich(job, p.text, p.preferences, skip=by_engines)
        written = engines.write(job, p, e.data)
        e.data.update({k: written[k] for k in by_engines})
        return e
    e = engines.enrich_without_ai(job, p, match=policy.match)
    by_claude = {ABOUT_ME, RESUME} - by_engines
    if ai.fallback and engines.needs_claude(job, p, e.data):
        by_claude = {ABOUT_ME, RESUME}
    # Claude only writes for jobs that will be shown (or that the person added by hand)
    if by_claude and (manual or is_match(e)):
        try:
            written = write_parts(job, p.text, p.preferences, by_claude, e.data)
            e.data.update({k: written[k] for k in by_claude if written.get(k)})
        except ClaudeError as error:
            log.warning(
                "[%s] Claude failed writing %s for %s; keeping the engines' version: %s",
                p.label,
                ", ".join(sorted(by_claude)),
                job.url,
                error,
            )
    return e


def is_match(e: EnrichedJob) -> bool:
    return bool(e.data["aderente"] and e.data["vaga_aberta"])


def job_row(profile_id: str, e: EnrichedJob, manual: bool = False) -> dict[str, Any]:
    """The job as the table vagas stores it. manual: a job the person added comes in as Nova, with a resume,
    even when it does not match."""
    d, job = e.data, e.job
    match = is_match(e)
    complete = match or manual
    return {
        "perfil_id": profile_id,
        "chave_url": job.url_key,
        "chave_titulo": job.title_key,
        "url": job.url,
        "titulo": d["titulo"] or job.title,
        "empresa": d["empresa"] or job.company,
        "tipo": d["tipo"],
        "localizacao": d["localizacao"],
        "senioridade": d["senioridade"],
        "atividades": d["atividades"],
        "requisitos": d["requisitos"],
        "beneficios": d["beneficios"],
        "salario": d["salario"],
        "plano_saude": d["plano_saude"],
        "contrato": d["contrato"],
        "frente": d["frente"],
        "origem": job.source,
        "tipo_fonte": job.source_type,
        "idioma": d["idioma"],
        "aderente": match,
        "motivo": d["motivo"],
        # the engine rule that decided and its score (empty / null when Claude decided)
        "match_rule": d.get("match_rule", ""),
        "match_score": d.get("match_score"),
        "sobre_mim": d[ABOUT_ME] if complete else "",
        "curriculo": d[RESUME] if complete else None,
        # [{"nome": str, "tem": bool}]: skills the job asks and whether the profile has each (jsonb column)
        "competencias_vaga": d.get("competencias_vaga"),
        "status": "Nova" if complete else "Não aderente",
    }


@dataclass
class Result:
    """What a run gave a profile."""

    profile: SearchProfile
    accepted: list[EnrichedJob] = field(default_factory=list)
    ruled_out: list[EnrichedJob] = field(default_factory=list)
    failed: int = 0


def process(
    pairs: Sequence[tuple[SearchProfile, JobAd]], results: Mapping[str, Result], policy: Policy
) -> None:
    """The selected jobs, some at a time (CLAUDE_PARALLEL), into each profile's result, in the order given."""
    with ThreadPoolExecutor(max_workers=int(os.environ.get("CLAUDE_PARALLEL", "3"))) as pool:
        futures = {pool.submit(enrich_job, p, job, policy): (p, job) for p, job in pairs}
        for future in as_completed(futures):
            p, job = futures[future]
            result = results[p.id]
            try:
                e = future.result()
            except ClaudeError as error:
                result.failed += 1
                log.warning("[%s] Claude failed on %s: %s", p.label, job.url, error)
                continue
            if is_match(e):
                result.accepted.append(e)
            else:
                result.ruled_out.append(e)
                # the reason stays in the database: it can tell what the person declared; run logs are public
                log.info("[%s] ruled out: %s | %s", p.label, job.company, job.title)
    # the calls end out of order: back to the newest first
    order = {id(job): i for i, (_, job) in enumerate(pairs)}
    for result in results.values():
        result.accepted.sort(key=lambda e: order[id(e.job)])


def _requested_job(request: Mapping[str, Any]) -> JobAd:
    notes = request["observacoes"] and f"Observações: {request['observacoes']}"
    return JobAd(
        source=MANUAL_SOURCE,
        source_type=PLATFORM,
        title=request["titulo"],
        company=request["empresa"],
        url=request["url"] or f"manual:{request['id']}",
        description="\n".join(x for x in (request["descricao"], notes) if x),
    )


def process_requests(store: RobotStore, profiles: Mapping[str, SearchProfile], policy: Policy) -> int:
    """The jobs added by hand on the site, each stored as Nova; returns how many."""
    done = 0
    for request in store.pending_requests():
        profile = profiles.get(request["perfil_id"])
        if profile is None:
            store.finish_request(request["id"], error="perfil inativo ou sem Meu Perfil preenchido")
            continue
        try:
            e = enrich_job(profile, _requested_job(request), policy, manual=True)
            job_id = store.upsert_job(job_row(profile.id, e, manual=True))
            store.finish_request(request["id"], job_id=job_id)
            done += 1
        except Exception as error:  # a request with a problem does not stop the others
            log.exception("request %s failed", request["id"])
            store.finish_request(request["id"], error=str(error))
    log.info("%d requests processed", done)
    return done
