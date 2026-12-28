"""The analysis of the selected jobs (app.robot.processing): Claude or the engines per step, the row stored
and the jobs added by hand."""

import threading
from collections.abc import Collection
from dataclasses import replace
from typing import Any

import pytest

from app.modules.collection import DIRECT, PLATFORM, JobAd
from app.modules.enrichment import SCHEMA, EnrichedJob
from app.modules.matching import DEFAULT_THRESHOLD
from app.robot import processing
from app.robot.processing import (
    AiSettings,
    Policy,
    Result,
    enrich_job,
    job_row,
    match_threshold,
    process,
    process_requests,
)
from app.shared.claude import ClaudeError
from tests.engine_samples import EN_JOB, PT_JOB
from tests.enrichment_samples import search_profile
from tests.robot_samples import FakeStore, ad, fields, profile, request
from tests.test_enrichment_translations import ENGLISH, TEXT_PROFILE

Calls = dict[str, list[tuple[Any, ...]]]

TITLE = "Engenheiro(a) de Dados Pleno"
FRONT = "Desenvolvedor Front-end"
BOTH = frozenset({"sobre_mim", "curriculo"})
ENGINES = AiSettings(decision=False, triage=False, enrichment=False, about_me=False, resume=False)
NO_CLAUDE = AiSettings(triage=False, enrichment=False, about_me=False, resume=False, fallback=False)


def policy(**ai: bool) -> Policy:
    return Policy(AiSettings(**ai))


def data_job(title: str = TITLE, text: str = PT_JOB, url: str = "https://acme.example/1") -> JobAd:
    return ad(title, url=url, description=text)


def front_job() -> JobAd:
    return data_job(FRONT, "Requisitos:\n- React", "https://acme.example/2")


def claude_fields() -> dict[str, Any]:
    known = fields(titulo="Eng IA", empresa="Acme", requisitos="Python, Airflow", curriculo={"nome": "IA"})
    written = {k: "da IA" for k in ("salario", "sobre_mim")}
    return {k: v for k, v in {**known, **written}.items() if k in SCHEMA["properties"]}


@pytest.fixture
def claude(monkeypatch: pytest.MonkeyPatch) -> Calls:
    """Stands in for both ways of asking Claude, noting every call."""
    calls: Calls = {"enrich": [], "write_parts": []}

    def enrich(job: JobAd, _text: str, _pref: object, skip: Collection[str] = frozenset()) -> EnrichedJob:
        calls["enrich"].append((job.title, frozenset(skip)))
        return EnrichedJob(job, {k: v for k, v in claude_fields().items() if k not in skip})

    def write_parts(
        _job: JobAd, _text: str, _pref: object, parts: Collection[str], known: dict[str, Any]
    ) -> dict[str, Any]:
        calls["write_parts"].append((known["titulo"], frozenset(parts)))
        return {k: {"nome": "IA"} if k == "curriculo" else "Sobre mim da IA" for k in parts}

    monkeypatch.setattr(processing, "enrich", enrich)
    monkeypatch.setattr(processing, "write_parts", write_parts)
    return calls


# ---------------------------------------------------------------- settings
def test_settings_and_threshold_defaults() -> None:
    assert AiSettings.from_config({}) == AiSettings()
    cfg = {"ai": {"enrichment": False, "resume": 0, "unknown": False}}
    assert AiSettings.from_config(cfg) == AiSettings(enrichment=False, resume=False)
    assert match_threshold({}) == DEFAULT_THRESHOLD
    assert match_threshold({"engines": {"match_threshold": "40"}}) == 40


# ---------------------------------------------------------------- who does each step
def test_everything_by_claude_is_one_call(claude: Calls) -> None:
    e = enrich_job(search_profile(), data_job(), Policy())
    assert claude == {"enrich": [(TITLE, frozenset())], "write_parts": []}
    assert e.data["sobre_mim"] == "da IA"
    assert e.data["competencias_vaga"][0] == {"nome": "Python", "tem": True}
    assert job_row("p1", e)["competencias_vaga"] is e.data["competencias_vaga"]


def test_the_asked_skills_of_a_text_only_profile(claude: Calls) -> None:
    e = enrich_job(search_profile(structured=None, text="Sei Airflow"), data_job(), Policy())
    assert {"nome": "Airflow", "tem": True} in e.data["competencias_vaga"]
    assert {"nome": "Python", "tem": False} in e.data["competencias_vaga"]
    assert len(claude["enrich"]) == 1


def test_everything_by_the_engines_never_calls_claude(claude: Calls) -> None:
    e = enrich_job(search_profile(), data_job(), Policy(NO_CLAUDE))
    assert claude == {"enrich": [], "write_parts": []}
    assert e.data["curriculo"]["nome"] == "Maria Exemplo"
    assert e.data["sobre_mim"].startswith("Sou engenheira de dados")


def test_with_decision_off_the_engine_replaces_claudes_verdict(monkeypatch: pytest.MonkeyPatch) -> None:
    liked = {"aderente": True, "vaga_aberta": True, "motivo": "Claude gostou"}
    monkeypatch.setattr(processing, "enrich", lambda job, *_: EnrichedJob(job, dict(liked)))
    e = enrich_job(search_profile(), front_job(), policy(decision=False))
    assert e.data["aderente"] is False and e.data["match_rule"] == "unwanted_title"
    assert e.data["motivo"].startswith("Nota") and isinstance(e.data["match_score"], int)
    assert enrich_job(search_profile(), front_job(), Policy()).data["motivo"] == "Claude gostou"


def test_fields_by_the_engines_and_only_about_me_by_claude(claude: Calls) -> None:
    e = enrich_job(search_profile(), data_job(), policy(enrichment=False, resume=False))
    assert claude == {"enrich": [], "write_parts": [(TITLE, frozenset({"sobre_mim"}))]}
    assert e.data["sobre_mim"] == "Sobre mim da IA" and e.data["curriculo"]["nome"] == "Maria Exemplo"
    assert e.data["salario"] == "R$ 9.000 a R$ 12.000 por mês"


def test_claude_writes_only_for_jobs_that_will_be_shown(claude: Calls) -> None:
    e = enrich_job(search_profile(), front_job(), policy(enrichment=False))
    assert claude["write_parts"] == [] and e.data["aderente"] is False
    enrich_job(search_profile(), front_job(), policy(enrichment=False), manual=True)
    assert claude["write_parts"] == [(FRONT, BOTH)]


@pytest.mark.usefixtures("claude")
def test_when_claude_fails_the_engines_text_stays(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def broken(*_args: object) -> dict[str, Any]:
        raise ClaudeError("down")

    monkeypatch.setattr(processing, "write_parts", broken)
    e = enrich_job(search_profile(), data_job(), policy(enrichment=False))
    assert e.data["sobre_mim"].startswith("Sou engenheira de dados")
    assert "keeping the engines' version" in caplog.text
    assert "[p1]" in caplog.text and "Maria" not in caplog.text  # run logs are public


@pytest.mark.parametrize(
    ("ai", "skipped"),
    [
        ({"about_me": False, "resume": False}, BOTH),
        ({"resume": False}, {"curriculo"}),
        ({"about_me": False}, {"sobre_mim"}),
    ],
)
def test_fields_by_claude_and_texts_by_the_engines(
    claude: Calls, ai: dict[str, bool], skipped: frozenset[str]
) -> None:
    e = enrich_job(search_profile(), data_job(), policy(**ai))
    assert claude["enrich"] == [(TITLE, frozenset(skipped))] and e.data["salario"] == "da IA"
    resume, about_me = e.data["curriculo"]["nome"], e.data["sobre_mim"]
    assert resume == ("Maria Exemplo" if "curriculo" in skipped else "IA")
    assert about_me.startswith("Sou engenheira de dados" if "sobre_mim" in skipped else "da IA")


def test_a_profile_the_engines_cannot_read_goes_to_claude(
    claude: Calls, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level("INFO")
    e = enrich_job(search_profile(structured=None), data_job(), Policy(NO_CLAUDE))
    assert claude["enrich"] == [(TITLE, frozenset())] and e.data["sobre_mim"] == "da IA"
    assert "nothing the engines can read" in caplog.text


def test_a_text_only_profile_is_read_by_rules(claude: Calls) -> None:
    p = search_profile(structured=None, text=TEXT_PROFILE)
    e = enrich_job(p, data_job(), Policy(ENGINES))
    assert claude == {"enrich": [], "write_parts": []}
    assert e.data["curriculo"]["nome"] == "Ana Exemplo" and "competencias_vaga" in e.data
    assert e.data["sobre_mim"].startswith(
        "Sou engenheira de dados, com Python e Airflow. Na empresa Acme Dados, reduzi a carga"
    )
    assert p.structured is None  # the match decision still reads the text


def test_claude_writes_what_the_engines_cannot(claude: Calls) -> None:
    english = data_job("Senior AI Engineer", EN_JOB)
    short = data_job("Engenheiro de Dados", "Vaga de dados com Python e Airflow.")
    for job in (english, short):
        assert enrich_job(search_profile(), job, Policy(ENGINES)).data["sobre_mim"] == "Sobre mim da IA"
    assert [parts for _, parts in claude["write_parts"]] == [BOTH, BOTH]
    enrich_job(search_profile(), english, Policy(replace(ENGINES, fallback=False)))
    enrich_job(search_profile(), data_job(), Policy(ENGINES))  # the profile's language, a whole description
    assert len(claude["write_parts"]) == 2 and claude["enrich"] == []


def test_a_translated_profile_answers_the_other_language_without_claude(claude: Calls) -> None:
    english = data_job("Senior AI Engineer", EN_JOB)
    p = search_profile(structured=None, text=TEXT_PROFILE)
    p.translations = {"en": dict(ENGLISH)}
    d = enrich_job(p, english, Policy(ENGINES), manual=True).data
    assert claude == {"enrich": [], "write_parts": []}
    assert d["sobre_mim"].startswith("I am a data engineer, with Python and Airflow. At Acme")
    assert d["curriculo"]["experiencias"][0]["cargo"] == "Data engineer"
    p.translations = {}  # a line is missing
    enrich_job(p, english, Policy(ENGINES), manual=True)
    assert len(claude["write_parts"]) == 1


# ---------------------------------------------------------------- the row
def test_the_row_of_a_match() -> None:
    job = ad("Data Engineer", url="https://www.Acme.example/j/1/", source="Lever (acme)")
    row = job_row("p1", EnrichedJob(job, fields(titulo="Engenheiro de Dados")))
    assert row["perfil_id"] == "p1"
    assert row["chave_url"] == "acme.example/j/1" and row["chave_titulo"] == "acme|data engineer"
    assert row["titulo"] == "Engenheiro de Dados"  # what was read goes first
    assert row["empresa"] == "Acme"  # nothing read: the source's
    assert row["origem"] == "Lever (acme)" and row["tipo_fonte"] == DIRECT
    assert row["aderente"] is True and row["status"] == "Nova"
    assert row["match_rule"] == "" and row["match_score"] is None and row["competencias_vaga"] is None
    same = set(fields()) - {"aderente", "vaga_aberta", "titulo", "empresa"}
    assert all(row[c] == fields()[c] for c in same)


@pytest.mark.parametrize(("match", "is_open"), [(False, True), (True, False)])
def test_a_job_that_does_not_match_or_closed_has_no_resume(match: bool, is_open: bool) -> None:
    row = job_row("p1", EnrichedJob(ad(), fields(match, is_open)))
    assert row["aderente"] is False and row["status"] == "Não aderente"
    assert row["sobre_mim"] == "" and row["curriculo"] is None


def test_a_job_added_by_hand_comes_in_even_if_it_does_not_match() -> None:
    row = job_row("p1", EnrichedJob(ad(), fields(match=False)), manual=True)
    assert row["aderente"] is False  # the badge stays true
    assert row["status"] == "Nova" and row["curriculo"] == {"nome": "Ana"} and row["sobre_mim"]


# ---------------------------------------------------------------- process
def test_process_separates_the_jobs_and_keeps_their_order(monkeypatch: pytest.MonkeyPatch) -> None:
    p1, p2 = profile("p1", "Ana"), profile("p2", "Bia")
    v1, v2, v3, v4, v5 = (ad(f"Engenheiro {i}", url=f"https://x/{i}") for i in range(1, 6))
    last_started = threading.Event()
    received = []

    def enrich(job: JobAd, text: str, preferences: dict[str, Any]) -> EnrichedJob:
        received.append((job.title, text, preferences["cargos"]))
        if job is v1:  # the first one ends last
            assert last_started.wait(5)
        if job is v2:
            raise ClaudeError("time is up")
        if job is v5:
            last_started.set()
        return EnrichedJob(job, fields(is_open=job is not v3))

    monkeypatch.setattr(processing, "enrich", enrich)
    monkeypatch.setenv("CLAUDE_PARALLEL", "5")
    results = {"p1": Result(p1), "p2": Result(p2)}
    process([(p1, v1), (p1, v2), (p1, v3), (p1, v4), (p2, v5)], results, Policy())
    r1, r2 = results["p1"], results["p2"]
    assert [e.job for e in r1.accepted] == [v1, v4]  # the order given, not the order they ended
    assert [e.job for e in r1.ruled_out] == [v3] and r1.failed == 1
    assert [e.job for e in r2.accepted] == [v5] and r2.failed == 0
    assert ("Engenheiro 5", "perfil de Bia", "Eng. de Dados") in received
    empty = Result(p1)
    process([], {"p1": empty}, Policy())
    assert empty.accepted == [] and empty.failed == 0


def test_process_with_the_engines(claude: Calls) -> None:
    p, good, bad = search_profile(), data_job(), front_job()
    results = {"p1": Result(p)}
    process([(p, good), (p, bad)], results, Policy(NO_CLAUDE))
    assert [e.job for e in results["p1"].accepted] == [good]
    assert [e.job for e in results["p1"].ruled_out] == [bad]
    assert claude == {"enrich": [], "write_parts": []}


# ---------------------------------------------------------------- jobs added by hand
def test_requests_are_stored_as_new_and_a_broken_one_does_not_stop_the_others(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[JobAd] = []

    def enrich(job: JobAd, *_args: object) -> EnrichedJob:
        seen.append(job)
        if job.title == "Quebra":
            raise RuntimeError("claude fora do ar")
        return EnrichedJob(job, fields(match=False))

    monkeypatch.setattr(processing, "enrich", enrich)
    store = FakeStore(
        requests=[
            request(1, url="https://acme.example/j/1", observacoes="indicação do João"),
            request(2, profile_id="inactive"),
            request(3, titulo="Quebra"),
            request(4, descricao=None),
        ]
    )
    assert process_requests(store, {"p1": profile()}, Policy()) == 2
    assert store.finished == [
        (1, 101, ""),
        (2, None, "perfil inativo ou sem Meu Perfil preenchido"),
        (3, None, "claude fora do ar"),
        (4, 102, ""),
    ]
    first, _, last = seen
    assert first.source == "Adicionada manualmente" and first.source_type == PLATFORM
    assert first.url == "https://acme.example/j/1"
    assert first.description == "Vaga boa\nObservações: indicação do João"
    assert last.url == "manual:4" and last.description == ""
    assert [row["status"] for row in store.upserted] == ["Nova", "Nova"]
    # normalize_url("manual:4") drops the prefix: the key is the request's id (unique, so it does not collide)
    assert store.upserted[1]["chave_url"] == "4" and store.upserted[1]["url"] == "manual:4"
    assert process_requests(FakeStore(), {}, Policy()) == 0


def test_requests_follow_the_switches(claude: Calls) -> None:
    store = FakeStore(requests=[request(1, titulo=FRONT, descricao="Requisitos:\n- React")])
    assert process_requests(store, {"p1": search_profile()}, Policy(NO_CLAUDE)) == 1
    (row,) = store.upserted
    assert row["status"] == "Nova" and row["curriculo"]["nome"] == "Maria Exemplo"
    assert claude == {"enrich": [], "write_parts": []}
