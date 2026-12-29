"""The daily search for every active profile.

python -m app.robot                                      # complete: profiles and jobs in Supabase
python -m app.robot --dry-run --profile perfil.md        # writes nothing to the database: files in ./saida
python -m app.robot --collect-only                       # lists what the sources bring, without Claude
"""

from __future__ import annotations

import argparse
import json
import logging
import os
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import yaml

from app.modules.collection import JobAd, daily
from app.modules.collection.base_sites import base_sites
from app.modules.collection.search_terms import with_area_terms, with_terms
from app.modules.enrichment import EnrichedJob, SearchProfile, engines, translations
from app.modules.jobs import Labeler
from app.modules.matching import MatchSettings
from app.modules.resumes import pdf
from app.modules.rules import Catalog
from app.shared.claude import USAGE

from .gathering import SOURCES, WITHOUT_CLAUDE, Config, Report, collect, complete_descriptions
from .processing import AiSettings, Policy, Result, job_row, match_threshold, process, process_requests
from .report import profile_summary, usage_summary
from .selection import check_sample, select, triage
from .store import KnownKeys, RobotStore

log = logging.getLogger("robot")

ROOT = Path(__file__).resolve().parents[3]
CONFIG = ROOT / "config" / "fontes.yaml"
LABELS_BATCH = 200


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(prog="robot")
    ap.add_argument("--config", default=str(CONFIG))
    ap.add_argument(
        "--dry-run", action="store_true", help="write nothing to the database (only read the catalog)"
    )
    ap.add_argument("--profile", help="file with the profile (required with --dry-run)")
    ap.add_argument("--collect-only", action="store_true", help="only collect and filter, without Claude")
    ap.add_argument("--sources", help="comma separated: " + ",".join(SOURCES))
    ap.add_argument("--max", type=int, help="most new jobs per profile in this run (0 = no limit)")
    ap.add_argument("--requests-only", action="store_true", help="only the jobs added by hand on the site")
    ap.add_argument("--output", default="saida")
    args = ap.parse_args(argv)
    args.sources = set(args.sources.split(",")) if args.sources else None
    unknown = (args.sources or set()) - set(SOURCES)
    if unknown:
        ap.error(f"unknown source: {', '.join(sorted(unknown))}. Valid: {', '.join(SOURCES)}")
    return args


@dataclass
class Run:
    """One run: what it reads, how it decides and who it is for. `store` is None when nothing is written."""

    cfg: Config
    policy: Policy
    catalog: Catalog
    now: datetime
    output: Path
    profiles: list[SearchProfile]
    known: dict[str, KnownKeys]
    store: RobotStore | None = None

    @property
    def started_at(self) -> str:
        return self.now.isoformat()


@dataclass
class Collected:
    """What the sources gave, and how reliable it was (app.modules.collection.daily)."""

    jobs: list[JobAd]
    report: Report
    settings: daily.Settings = field(default_factory=daily.Settings)
    window: daily.Window | None = None
    history: list[dict[str, Any]] = field(default_factory=list)
    sample: list[daily.SampleResult] = field(default_factory=list)


# ---------------------------------------------------------------- who the run is for
def local_profile(path: str | None, cfg: Config) -> SearchProfile:
    """The profile of a run without the database: a text, or a .json with the structured "Meu Perfil"
    (same shape as perfis.perfil_estruturado)."""
    text = Path(path).read_text(encoding="utf-8") if path else ""
    structured = json.loads(text) if path and path.endswith(".json") else None
    return SearchProfile.from_config(text, cfg, structured)


def stored_profiles(store: RobotStore, cfg: Config, ai: AiSettings, catalog: Catalog) -> list[SearchProfile]:
    """The active profiles with something written in "Meu Perfil"."""
    rows = [SearchProfile.from_row(row, cfg["filtro"]) for row in store.active_profiles()]
    profiles = [p for p in rows if p.text.strip()]
    if not profiles:
        return profiles
    log.info("active profiles: %s", ", ".join(p.label for p in profiles))
    if ai.fallback and ai.engine_texts:  # the engines write: in both languages
        stored = store.profile_translations()
        for p in profiles:
            p.translations = stored.get(p.id, {})
        translations.refresh(store, profiles, catalog)
    return profiles


def with_career_pages(store: RobotStore, cfg: Config) -> Config:
    """The configuration plus the career pages people added on the site, where the robot's base is shown."""
    try:
        store.sync_sites(base_sites(cfg))
    except Exception:  # the list on the screen is informative: failing here must not stop the search
        log.exception("could not synchronize the base of sites")
    pages = cfg.get("paginas_carreira", [])
    urls = {s["url"] for s in pages}
    return {**cfg, "paginas_carreira": pages + [s for s in store.career_pages() if s["url"] not in urls]}


# ---------------------------------------------------------------- the steps
def gather(run: Run, sources: set[str] | None) -> Collected:
    terms = [t for p in run.profiles for t in p.search_terms]
    report: Report = {}
    # the areas of areas_padrao add the catalog's search terms to the searches
    jobs = collect(with_terms(with_area_terms(run.cfg, run.catalog), terms), sources, run.profiles, report)
    log.info("%d jobs collected", len(jobs))
    if run.store is None:
        return Collected(jobs, report)
    settings = daily.Settings.from_rows(run.store.collection_settings())
    read = set(report) | {daily.source_of(job) for job in jobs}
    window, history = daily.daily_window(run.store, jobs, read, run.now, settings)
    sample = check_sample(run.cfg, run.profiles, jobs, run.known, report, settings, run.now)
    return Collected(jobs, report, settings, window, history, sample)


def analyse(run: Run, selection: dict[str, list[JobAd]]) -> dict[str, Result]:
    results = {p.id: Result(p) for p in run.profiles}
    # before reading the descriptions: what is ruled out costs no request to LinkedIn and the portals
    triage(selection, run.profiles, results, run.policy)
    complete_descriptions([job for jobs in selection.values() for job in jobs], run.cfg)
    process([(p, job) for p in run.profiles for job in selection[p.id]], results, run.policy)
    log.info(
        "Claude: %d calls, %d input tokens, %d output tokens", USAGE["calls"], USAGE["input"], USAGE["output"]
    )
    return results


def _write_resumes(accepted: Sequence[EnrichedJob], folder: Path) -> None:
    day = date.today().strftime("%Y-%m-%d")
    for e in accepted:
        name = pdf.file_name(e.data["empresa"] or e.job.company, e.data["titulo"] or e.job.title, day)
        pdf.write_pdf(e.data["curriculo"], e.data["idioma"], folder / "curriculos" / name)


def store_result(run: Run, r: Result) -> str:
    """Files for the person running it; rows in the database or, without it, the resumes as PDF."""
    rows = [job_row(r.profile.id, e) for e in r.accepted + r.ruled_out]
    summary = profile_summary(r, date.today().strftime("%d/%m/%Y"))
    folder = run.output / r.profile.label
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "linhas.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    if run.store:
        run.store.insert_jobs(rows)
        counts = (len(r.accepted), len(r.ruled_out), r.failed)
        run.store.record_run(r.profile.id, run.started_at, counts, summary)
    else:
        _write_resumes(r.accepted, folder)
    return summary


def collection_alerts(run: Run, collected: Collected) -> list[str]:
    """The lines about sources that failed or came back empty; also recorded, for the next run's window."""
    report, settings = collected.report, collected.settings
    alerts = daily.source_alerts(report, collected.history, settings)
    if run.store:
        try:
            run.store.record_source_runs(daily.run_rows(run.started_at, report, alerts))
            run.store.record_sample_checks([r.row(run.started_at) for r in collected.sample])
            pages = run.cfg.get("paginas_carreira", [])
            run.store.record_site_status(daily.page_status_rows(pages, report, alerts, run.started_at))
        except Exception:  # the jobs are already stored: bookkeeping must not fail the run
            log.exception("could not record the collection")
    failed = [f"{r.label}: falhou ({r.error})" for _, r in sorted(report.items()) if r.error]
    return failed + list(alerts.values()) + daily.sample_alerts(collected.sample, settings)


def archive_old_jobs(store: RobotStore, cfg: Config) -> None:
    limits = cfg.get("limpeza", {})
    try:
        store.archive_old(
            limits.get("arquivar_nova_apos_dias", 21), limits.get("apagar_nao_aderente_apos_dias", 90)
        )
    except Exception:  # a convenience: it does not fail the run
        log.exception("could not archive the old jobs")


def refresh_job_labels(store: RobotStore) -> int:
    """Stores the labels the job list filters by (table job_labels) for the jobs without them and the ones
    labelled by older rules. The API computes what is missing, so a failure only makes the list slower."""
    try:
        labeler = Labeler(store.label_rules())
        stale = [job for job, version in store.label_versions().items() if version != labeler.version]
        for i in range(0, len(stale), LABELS_BATCH):
            store.save_job_labels(
                [
                    {"job_id": job["id"], "version": labeler.version, "labels": labeler.labels(job)}
                    for job in store.jobs_to_label(stale[i : i + LABELS_BATCH])
                ]
            )
    except Exception:
        log.exception("could not store the job labels")
        return 0
    log.info("labels stored for %d jobs", len(stale))
    return len(stale)


def publish(summary: str, output: Path) -> None:
    (output / "resumo.md").write_text(summary, encoding="utf-8")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as f:
            f.write(summary)
    print(summary)


# ---------------------------------------------------------------- the run
def _open_run(args: argparse.Namespace, cfg: Config) -> Run | None:
    """None when there is no profile to work for."""
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    # the engines' catalog is data in the database (catalog_* and technology_* tables), read once per run; the
    # runs that write nothing read it too
    store = RobotStore()
    catalog = engines.use_catalog(store)
    ai, match = AiSettings.from_config(cfg), MatchSettings(threshold=match_threshold(cfg))
    now = datetime.now(UTC)
    if args.dry_run or args.collect_only:
        profile = local_profile(args.profile, cfg)
        if not profile.text and not args.collect_only:
            log.error("empty profile: pass --profile")
            return None
        return Run(cfg, Policy(ai, match), catalog, now, output, [profile], {profile.id: (set(), set())})
    # the track and eligibility rules come from the database (editable without a deploy), once per run
    match = replace(match, tracks=store.track_rules(), eligibility=store.eligibility())
    profiles = stored_profiles(store, cfg, ai, catalog)
    if not profiles:
        log.error('no active profile with "Meu Perfil" filled in')
        return None
    return Run(cfg, Policy(ai, match), catalog, now, output, profiles, {}, store)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    run = _open_run(args, yaml.safe_load(Path(args.config).read_text(encoding="utf-8")))
    if run is None:
        return 2
    if run.store:
        process_requests(run.store, {p.id: p for p in run.profiles}, run.policy)
        if args.requests_only:
            refresh_job_labels(run.store)
            return 0
        run.known = {p.id: run.store.known_keys(p.id) for p in run.profiles}
        run.cfg = with_career_pages(run.store, run.cfg)

    collected = gather(run, args.sources or (set(WITHOUT_CLAUDE) if args.collect_only else None))
    selection = {
        p.id: select(p, collected.jobs, run.known[p.id], run.cfg, args.max, collected.window)
        for p in run.profiles
    }
    if args.collect_only:
        for p in run.profiles:
            for job in selection[p.id]:
                columns = f"{p.label:10.10} | {job.source:30.30} | {job.company:25.25} | {job.title:60.60}"
                print(f"{columns} | {job.url}")
        return 0

    results = analyse(run, selection)
    summaries = [store_result(run, results[p.id]) for p in run.profiles]
    alerts = collection_alerts(run, collected)
    if os.environ.get("GITHUB_ACTIONS") == "true":
        for line in alerts:
            print(daily.annotation(line))
    if run.store:
        archive_old_jobs(run.store, run.cfg)
        refresh_job_labels(run.store)
    publish("\n".join([*summaries, daily.alerts_markdown(alerts), usage_summary()]), run.output)
    return 0
