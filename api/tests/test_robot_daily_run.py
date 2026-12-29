"""The daily run (python -m app.robot) from the arguments to the summary, with sources, Claude and database
replaced."""

import json
import runpy
import sys
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
import yaml

from app.modules.collection import PLATFORM, JobAd, daily, health
from app.modules.enrichment import EnrichedJob, SearchProfile, translations
from app.modules.jobs import Labeler
from app.modules.resumes import pdf
from app.robot import daily_run, processing, selection
from app.robot.daily_run import main, refresh_job_labels
from app.robot.gathering import WITHOUT_CLAUDE, Report
from app.robot.processing import Result
from app.robot.report import profile_summary
from app.shared.claude import ClaudeError
from tests.engine_samples import EN_JOB, PT_JOB, structured_profile
from tests.robot_samples import CATALOG, FILTER, FakeStore, ad, fields, label_rules, profile, request
from tests.test_enrichment_translations import ENGLISH, TEXT_PROFILE, translator

__all__ = ["translator"]  # a fixture

ENGINES = {"decision": False, "triage": False, "enrichment": False, "about_me": False, "resume": False}
ANA = {"id": "p1", "nome": "Ana", "perfil": "texto"}


# ---------------------------------------------------------------- the summary
def test_the_summary_without_jobs() -> None:
    r = Result(profile(), ruled_out=[EnrichedJob(ad(), {})] * 2, failed=1)
    assert profile_summary(r, "15/12/2026") == (
        "## p1 — 15/12/2026\n\nNenhuma vaga nova aderente (2 descartadas, 1 com erro).\n"
    )


def test_the_summary_counts_and_lists_the_jobs() -> None:
    def gupy(name: str, **values: Any) -> EnrichedJob:  # noqa: ANN401
        job = ad(url=f"https://{name}/1", source="Gupy", source_type=PLATFORM)
        return EnrichedJob(job, fields(titulo=f"Eng {name}", empresa=f"E{name}", **values))

    direct = EnrichedJob(ad(url="https://c/3", source="Lever (c)"), fields(titulo="Eng C", empresa="EC"))
    accepted = [gupy("A", frente="Backend", salario="R$ 10k"), gupy("B"), direct]
    r = Result(profile(), accepted, ruled_out=[EnrichedJob(ad(), {})], failed=2)
    summary = profile_summary(r, "15/12/2026")
    lines = summary.splitlines()
    assert lines[0] == "## p1 — 15/12/2026: 3 vagas novas"
    assert "**Por tipo de fonte:** Plataforma de vagas: 2, Portal direto: 1" in lines
    assert "**Por fonte:** Gupy (2), Lever (c) (1)" in lines
    assert "**Por frente:** Engenharia de Dados: 2, Backend: 1" in lines
    assert "| EA | [Eng A](https://A/1) | Pleno | Backend | R$ 10k | Sim | CLT | Gupy |" in lines
    assert sum(line.startswith("| E") and "](" in line for line in lines) == 3
    assert lines[-1] == "_1 vagas lidas pelo Claude e descartadas por não serem aderentes; 2 com erro._"
    assert summary.endswith("\n")


# ---------------------------------------------------------------- the run
@dataclass
class World:
    """A minimal configuration, a profile in a file, and what the replaced parts received."""

    folder: Path
    store: FakeStore = field(default_factory=FakeStore)
    jobs: list[JobAd] = field(default_factory=list)
    report: Report = field(default_factory=dict)
    collections: list[tuple[dict[str, Any], set[str] | None, Sequence[SearchProfile]]] = field(
        default_factory=list
    )
    pdfs: list[tuple[dict[str, Any], str, Path]] = field(default_factory=list)

    @property
    def output(self) -> Path:
        return self.folder / "saida"

    @property
    def config(self) -> Path:
        return self.folder / "fontes.yaml"

    def configure(self, **values: object) -> None:
        cfg = yaml.safe_load(self.config.read_text(encoding="utf-8")) if self.config.exists() else {}
        self.config.write_text(yaml.safe_dump({**cfg, **values}, allow_unicode=True), encoding="utf-8")

    def write(self, name: str, text: str) -> str:
        (self.folder / name).write_text(text, encoding="utf-8")
        return str(self.folder / name)

    def run(self, *args: str) -> int:
        return main(["--config", str(self.config), "--output", str(self.output), *args])


@pytest.fixture
def world(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> World:
    # as outside GitHub Actions unless a test says otherwise (CI sets GITHUB_ACTIONS=true for every test)
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    w = World(tmp_path)
    w.configure(
        filtro=FILTER,
        preferencias={"cargos": "Eng. de Dados", "modalidades": []},
        max_vagas_por_execucao=10,
        paginas_carreira=[{"empresa": "Cfg", "url": "https://cfg/carreiras"}],
    )
    w.jobs = [
        ad(company="Boa", url="https://boa/1", days=0),
        ad(company="Fraca", url="https://fraca/1", days=1),
        ad(company="Erro", url="https://erro/1", days=2),
        ad("Vendedor", company="Fora", url="https://fora/1"),
    ]

    def collect(
        cfg: dict[str, Any], sources: set[str] | None, profiles: Sequence[SearchProfile], report: Report
    ) -> list[JobAd]:
        w.collections.append((cfg, sources, profiles))
        report.update(w.report)
        return w.jobs

    def enrich(job: JobAd, *_args: object) -> EnrichedJob:
        if job.company == "Erro":
            raise ClaudeError("down")
        match = job.company == "Boa"
        return EnrichedJob(job, fields(match, titulo=f"Eng {job.company}", empresa=job.company))

    monkeypatch.setattr(daily_run, "RobotStore", lambda: w.store)
    monkeypatch.setattr(daily_run, "collect", collect)
    monkeypatch.setattr(processing, "enrich", enrich)
    monkeypatch.setattr(selection, "triage_jobs", lambda jobs, _: {i: (True, "") for i in range(len(jobs))})
    monkeypatch.setattr(pdf, "write_pdf", lambda *args: w.pdfs.append(args))
    return w


def test_collect_only_lists_without_claude(
    world: World, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(processing, "enrich", lambda *_: pytest.fail("Claude must not be called"))
    world.configure(areas_padrao=["ia_agentes_llm"], linkedin={"termos": ["python"]})
    assert world.run("--collect-only") == 0
    ((cfg, sources, profiles),) = world.collections
    assert sources and sources == set(WITHOUT_CLAUDE) and not {"web", "carreiras"} & sources
    assert [p.id for p in profiles] == ["local"] and profiles[0].text == ""
    # the default areas add the catalog's terms to the searches; the catalog is read once per run
    assert cfg["linkedin"]["termos"] == ["python", *CATALOG.search_terms(["ia_agentes_llm"])]
    assert world.store.catalog_reads == 1
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 3  # "Vendedor" does not pass the filter
    assert lines[0].startswith("local      | Greenhouse (Acme)") and lines[0].endswith("| https://boa/1")
    assert not (world.output / "resumo.md").exists()


def test_collect_only_with_sources_and_a_limit(world: World, capsys: pytest.CaptureFixture[str]) -> None:
    assert world.run("--collect-only", "--sources", "gupy,lever", "--max", "1") == 0
    assert world.collections[0][1] == {"gupy", "lever"}
    assert len(capsys.readouterr().out.splitlines()) == 1


def test_an_unknown_source_is_refused(world: World, capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as e:
        world.run("--collect-only", "--sources", "gupy,orkut")
    assert e.value.code == 2 and "unknown source: orkut" in capsys.readouterr().err
    assert world.collections == []


def test_a_dry_run_needs_a_profile(world: World) -> None:
    assert world.run("--dry-run") == 2
    assert world.collections == []


def test_a_dry_run_writes_files_and_nothing_to_the_database(
    world: World, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    step = world.write("step_summary.md", "before\n")
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", step)
    assert world.run("--dry-run", "--profile", world.write("perfil.md", "Sou engenheira de dados.")) == 0
    ((_, sources, profiles),) = world.collections
    assert sources is None and profiles[0].text == "Sou engenheira de dados."
    folder = world.output / "local"
    rows = json.loads((folder / "linhas.json").read_text(encoding="utf-8"))
    assert [(r["empresa"], r["status"]) for r in rows] == [("Boa", "Nova"), ("Fraca", "Não aderente")]
    assert all(r["perfil_id"] == "local" for r in rows)
    ((resume, language, path),) = world.pdfs  # only the match gets a resume
    assert resume == {"nome": "Ana"} and language == "pt" and path.parent == folder / "curriculos"
    assert path.name.startswith("Curriculo_Boa_Eng_Boa_") and path.suffix == ".pdf"
    summary = (world.output / "resumo.md").read_text(encoding="utf-8")
    assert summary.startswith("## local — ") and ": 1 vagas novas" in summary
    assert "_1 vagas lidas pelo Claude e descartadas por não serem aderentes; 1 com erro._" in summary
    assert Path(step).read_text(encoding="utf-8") == "before\n" + summary
    assert summary in capsys.readouterr().out
    assert world.store.batches == [] and world.store.runs == [] and world.store.label_batches == []


def test_a_dry_run_with_a_structured_profile_and_only_the_engines(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(processing, "enrich", lambda *_: pytest.fail("Claude must not be called"))
    monkeypatch.setattr(selection, "triage_jobs", lambda *_: pytest.fail("Haiku must not be called"))
    preferences = {"cargos": "Engenheiro de Dados", "modalidades": ["Remoto"], "salario_minimo": 3000}
    world.configure(ai=ENGINES, preferencias=preferences)
    world.jobs = [ad("Engenheiro(a) de Dados Pleno", description=PT_JOB)]
    structured = json.dumps(structured_profile(), ensure_ascii=False)
    assert world.run("--dry-run", "--profile", world.write("perfil.json", structured)) == 0
    (row,) = json.loads((world.output / "local" / "linhas.json").read_text(encoding="utf-8"))
    assert row["status"] == "Nova" and row["salario"] == "R$ 9.000 a R$ 12.000 por mês"
    assert [resume["nome"] for resume, _, _ in world.pdfs] == ["Maria Exemplo"]


def test_without_an_active_profile_the_run_stops(world: World) -> None:
    world.store = FakeStore(profiles=[{**ANA, "perfil": "   "}])
    assert world.run() == 2
    assert world.collections == []


def test_requests_only(world: World) -> None:
    world.store = FakeStore(profiles=[ANA], requests=[request(1)])
    world.store.versions = {101: None}  # the job just added
    assert world.run("--requests-only") == 0
    assert world.store.finished == [(1, 101, "")] and world.collections == []
    assert [r["job_id"] for r in world.store.label_batches[0]] == [101]


def test_a_complete_run(
    world: World, caplog: pytest.LogCaptureFixture, capsys: pytest.CaptureFixture[str]
) -> None:
    caplog.set_level("INFO")
    pages = [
        {"empresa": "Cfg", "url": "https://cfg/carreiras"},
        {"empresa": "Nova", "url": "https://nova/carreiras"},
    ]
    world.store = FakeStore(
        profiles=[{**ANA, "termos_busca": ["dbt"]}, {"id": "p2", "nome": "Bia", "perfil": ""}],
        known={"p1": ({"fraca/1"}, set())},  # "Fraca" is already stored
        pages=pages,
    )
    world.configure(limpeza={"arquivar_nova_apos_dias": 5})
    assert world.run() == 0
    ((cfg, sources, profiles),) = world.collections
    assert [p.id for p in profiles] == ["p1"] and sources is None  # nothing written in p2's "Meu Perfil"
    assert cfg["paginas_carreira"] == pages  # the configured one is not repeated
    assert cfg["termos_portais"] == ["dbt"]
    (rows,) = world.store.batches
    assert [r["empresa"] for r in rows] == ["Boa"]
    ((profile_id, counts, summary),) = world.store.runs
    # "Erro" was published 2 days ago: outside the 1-day window of a source with no history
    assert (profile_id, counts) == ("p1", (1, 0, 0)) and summary.startswith("## p1 — ")
    assert world.store.archived == [(5, 90)] and len(world.store.synced) == 1
    assert world.pdfs == []  # with the database the site makes the PDF
    assert (world.output / "p1" / "linhas.json").exists()
    # the logs and the summary of a run are public: profiles by code, never by name
    assert "active profiles: p1" in caplog.text
    assert "Ana" not in caplog.text and "Ana" not in capsys.readouterr().out


def test_what_is_only_convenient_does_not_fail_the_run(
    world: World, caplog: pytest.LogCaptureFixture
) -> None:
    world.store = FakeStore(profiles=[ANA])
    world.store.broken = {"sync_sites", "record_source_runs", "archive_old", "label_rules"}
    assert world.run() == 0
    assert len(world.store.batches) == 1
    for message in (
        "could not synchronize the base of sites",
        "could not record the collection",
        "could not archive the old jobs",
        "could not store the job labels",
    ):
        assert message in caplog.text


def test_the_window_the_alerts_and_the_sample_check(
    world: World, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    for job in world.jobs:
        job.extra[daily.SOURCE] = "greenhouse"
    undated = ad("Engenheiro de Dados IBM", company="IBM", url="https://ibm/1", days=None)
    undated.extra[daily.SOURCE] = "ibm"
    world.jobs.append(undated)
    world.report = {
        "greenhouse": daily.SourceResult("greenhouse", 4),
        "ibm": daily.SourceResult("ibm", 1),
        "eightfold": daily.SourceResult("eightfold", 0),
        "lever": daily.SourceResult("lever", error="HTTP 500"),
    }
    world.configure(greenhouse=["acme"], lever=["lev"], empresas_excluir="unimed caruaru")
    store = world.store = FakeStore(profiles=[ANA])
    three_days_ago = (datetime.now(UTC) - timedelta(days=3)).isoformat()  # two days were missed
    store.history = [
        {"source": source, "run_started_at": three_days_ago, "found": found}
        for source, found in (("greenhouse", 9), ("ibm", 2), ("eightfold", 12))
    ]
    store.settings = [
        {"key": "sample_jobs_per_site", "value": 3},
        {"key": "sample_min_coverage_pct", "value": 90},
    ]
    read: list[str] = []

    def list_jobs(site: dict[str, str], _cfg: object) -> list[JobAd]:
        read.append(site["url"])
        return [
            ad(company="Boa", url="https://boa/1"),
            ad(company="Sumiu", url="https://sumiu/1"),
            ad(company="Unimed Caruaru", url="https://unimed/1"),
            ad("Vendedor", company="Fora", url="https://fora/2"),
        ]

    monkeypatch.setattr(health, "list_jobs", list_jobs)
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    assert world.run() == 0

    (rows,) = store.batches
    # Greenhouse's window reaches back to its last good run; IBM's undated job is new and its source is known
    assert sorted(r["empresa"] for r in rows) == ["Boa", "Fraca", "IBM"]
    assert store.sightings == [{"chave_url": "ibm/1", "source": "ibm", "backlog": False}]
    runs = {r["source"]: r for r in store.source_runs}
    assert runs["eightfold"]["alert"].startswith("eightfold: 0 vagas sem erro (em ")
    assert runs["lever"]["error"] == "HTTP 500" and runs["greenhouse"]["alert"] is None
    assert sorted(read) == ["https://job-boards.greenhouse.io/acme", "https://jobs.lever.co/lev"]
    sample, _ = sorted(store.sample_checks, key=lambda r: str(r["site_url"]))
    # Unimed Caruaru is never searched
    assert sample["sampled"] == 2 and sample["missing"] == ["https://sumiu/1"]
    assert store.site_status == [[]]  # no career page in this run's report
    out = capsys.readouterr().out
    assert "::warning title=Coleta de vagas::lever: falhou (HTTP 500)" in out
    assert "::warning title=Coleta de vagas::eightfold: 0 vagas sem erro" in out
    # % is escaped for GitHub
    assert "Conferência por amostra em Acme: 1 de 2 vagas chegaram (50%25)" in out
    summary = (world.output / "resumo.md").read_text(encoding="utf-8")
    assert "### Alertas da coleta" in summary and "- eightfold: 0 vagas sem erro" in summary


def test_the_profile_is_translated_before_the_requests(
    world: World, translator: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(processing, "write_parts", lambda *_: pytest.fail("Claude must not write"))
    world.configure(ai=ENGINES)
    store = world.store = FakeStore(
        profiles=[{**ANA, "perfil": TEXT_PROFILE}],
        requests=[request(1, title="Senior AI Engineer", description=EN_JOB)],
    )
    store.translations = {"p1": {"en": {"Dados": "Data"}}}
    assert world.run("--requests-only") == 0
    assert len(store.saved_translations) == len(ENGLISH) - 1 and len(translator["asked"]) == 1
    assert store.upserted[0]["sobre_mim"].startswith("I am a data engineer")
    assert translations.ATTEMPTS == 2


# ---------------------------------------------------------------- the job list's labels
def test_only_missing_and_outdated_labels_are_stored(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(daily_run, "LABELS_BATCH", 2)
    current = Labeler(label_rules()).version
    store = FakeStore()
    store.versions = {1: current, 2: None, 3: "older", 4: None}
    assert refresh_job_labels(store) == 3
    assert [[r["job_id"] for r in rows] for rows in store.label_batches] == [[2, 3], [4]]
    row = store.label_batches[0][0]
    assert row["version"] == current and row["labels"]["stack"] == ["Python"]


def test_as_a_command(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "argv", ["robot", "--help"])
    with pytest.raises(SystemExit) as e:
        runpy.run_module("app.robot", run_name="__main__")
    assert e.value.code == 0
