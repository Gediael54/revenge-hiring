"""The quick filter of a profile. The patterns of the real config are checked by the robot's tests."""

from datetime import UTC, datetime, timedelta

from app.modules.collection.job_filter import JobFilter
from tests.source_fakes import job_ad

CFG = {"incluir": "(dados)", "excluir": "(estagio)", "localizacao_ok": "(brazil)", "dias_max": 3}


def test_title_and_place() -> None:
    f = JobFilter(CFG)
    assert f.accepts(job_ad(title="Engenheiro de DADOS"))
    assert not f.accepts(job_ad(title="Vendedor"))
    assert not f.accepts(job_ad(title="Estagio em dados"))
    assert not f.accepts(job_ad(location="Berlin"))
    assert f.accepts(job_ad(location="Berlin", source="LinkedIn Vagas"))  # it only brings jobs in Brazil
    assert f.accepts(job_ad(location="Berlin", extra={"via_web": True}))


def test_only_a_work_mode_the_source_informs_refuses_the_job() -> None:
    f = JobFilter(CFG, ["Remoto"])
    assert [f.accepts(job_ad(work_mode=m)) for m in ("Home Office", "hybrid", "", "flexível")] == [
        True,
        False,
        True,
        True,
    ]


def test_recent() -> None:
    f = JobFilter(CFG)
    now = datetime.now(UTC)
    assert f.is_recent(job_ad())  # no date: it passes
    assert f.is_recent(job_ad(published_at=now.replace(tzinfo=None) - timedelta(days=1)))  # no zone: UTC
    assert not f.is_recent(job_ad(published_at=now - timedelta(days=4)))
