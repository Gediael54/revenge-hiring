"""Which collected jobs go on (app.robot.selection): the profile's new ones and the triage."""

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

import pytest

from app.modules.collection import JobAd
from app.modules.collection.sources import ats, inhire
from app.robot import selection
from app.robot.gathering import COMPLETED
from app.robot.processing import AiSettings, Policy, Result, job_row
from app.robot.selection import select, triage
from tests.enrichment_samples import search_profile
from tests.robot_samples import ad, profile

NOTHING: tuple[set[str], set[str]] = (set(), set())
FRONT = "Desenvolvedor Front-end"


# ---------------------------------------------------------------- select
def test_filters_removes_repeated_and_sorts_by_date() -> None:
    old, new, undated = ad(company="A", days=5), ad(company="B", days=0), ad(company="C", days=None)
    collected = [
        old,
        ad(company="NoLink", url=""),
        ad("Vendedor", company="D"),  # the title does not pass
        ad(company="Old", days=30),
        ad(company="Stored", url="https://stored.example/1/"),
        ad(company="Título Já"),  # company + title already stored
        new,
        ad(company="B", url="https://other.example/2"),  # twice in the same collection
        undated,
    ]
    known = ({"stored.example/1"}, {"titulo ja|engenheiro de dados"})
    copy = (set(known[0]), set(known[1]))
    assert select(profile(), collected, known, {}) == [new, old, undated]  # no date: at the end
    assert known == copy  # what the database gave is not changed


def test_the_limit_of_the_run_or_of_the_profile() -> None:
    collected = [ad(company=f"E{i}", days=i % 5) for i in range(10)]
    assert len(select(profile(max_jobs=4), collected, NOTHING, {})) == 4
    assert len(select(profile(max_jobs=4), collected, NOTHING, {}, 7)) == 7
    assert len(select(profile(max_jobs=4), collected, NOTHING, {}, 0)) == 10  # 0: no limit
    assert len(select(profile(max_jobs=0), collected, NOTHING, {})) == 10
    assert len(select(profile(max_jobs=0), collected, NOTHING, {}, 2)) == 2


def test_dates_that_only_the_jobs_page_has_are_read_before_sorting(monkeypatch: pytest.MonkeyPatch) -> None:
    read: list[str] = []

    def complete(job: JobAd) -> None:
        read.append(job.title)
        job.published_at = datetime.now(UTC) - timedelta(days=20 if "Velha" in job.title else 0)

    monkeypatch.setattr(inhire, "complete", complete)
    monkeypatch.setattr(ats, "complete_workday", lambda job: read.append(job.title))
    board = ad("Engenheiro de Dados GH", days=2)
    new = ad("Engenheiro de Dados InHire", days=None, source="InHire (Acme)")
    old = ad("Engenheiro de Dados Velha", days=None, source="InHire (Acme)")
    workday = ad("Engenheiro de Dados WD", days=None, source="Workday (Acme)")
    undated = ad("Engenheiro de Dados GH2", days=None)
    chosen = select(profile(), [board, new, old, workday, undated], NOTHING, {})
    assert sorted(read) == sorted([new.title, old.title, workday.title])  # not Greenhouse's
    assert chosen == [new, board, workday, undated]
    assert new.extra[COMPLETED] is True


def test_excluded_companies_never_come() -> None:
    names = ("Unimed Caruaru", "UNIMED  CARUARU", "Unimed Recife")
    collected = [ad(company=name) for name in names]
    chosen = select(profile(), collected, NOTHING, {"empresas_excluir": r"unimed\s*caruaru"})
    assert [job.company for job in chosen] == ["Unimed Recife"]


# ---------------------------------------------------------------- triage
def test_what_the_triage_drops_is_stored_as_not_matching(monkeypatch: pytest.MonkeyPatch) -> None:
    p = profile()
    good, bad = ad(company="Boa"), ad("Vendas", company="Ruim")
    asked: list[int] = []

    def haiku(jobs: Sequence[JobAd], _preferences: object) -> dict[int, tuple[bool, str]]:
        asked.append(len(jobs))
        return {0: (True, ""), 1: (False, "fora da área")}

    monkeypatch.setattr(selection, "triage_jobs", haiku)
    jobs, results = {p.id: [good, bad]}, {p.id: Result(p)}
    triage(jobs, [p], results, Policy())
    assert jobs == {p.id: [good]}
    (dropped,) = results[p.id].ruled_out
    assert dropped.job is bad
    row = job_row(p.id, dropped)
    assert (row["status"], row["motivo"], row["match_rule"]) == ("Não aderente", "fora da área", "")
    assert row["curriculo"] is None and row["sobre_mim"] == ""
    triage({p.id: []}, [p], results, Policy())  # nothing to ask
    assert asked == [2]


@pytest.mark.parametrize("ai", [AiSettings(triage=False), AiSettings(decision=False)])
def test_the_engine_does_the_triage_when_claude_does_not_decide(
    monkeypatch: pytest.MonkeyPatch, ai: AiSettings
) -> None:
    monkeypatch.setattr(selection, "triage_jobs", lambda *_: pytest.fail("Haiku must not be called"))
    p = search_profile()
    front = ad(FRONT, description="Requisitos:\n- React")
    jobs, results = {p.id: [front]}, {p.id: Result(p)}
    triage(jobs, [p], results, Policy(ai))
    assert jobs == {p.id: []}
    (dropped,) = results[p.id].ruled_out
    assert dropped.data["match_rule"] == "unwanted_title" and "não quer (front-end)" in dropped.data["motivo"]
