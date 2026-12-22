"""The jobs endpoints (BFF): the account's list and one job, with the labels computed from the rule tables,
and the changes the job page saves (status, notes, edited resume)."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.modules.rules import track_options
from app.shared.db import DatabaseError
from tests.fake_postgrest import FakePostgrest
from tests.listing_seed import seeded_listing_rows
from tests.rules_samples import track_rows
from tests.test_profiles_routes import tables

JOBS = [
    {
        "id": 7,
        "perfil_id": "p1",
        "titulo": "Data Engineer Sênior",
        "requisitos": "Python, Spark e Airflow",
        "empresa": " Itaú ",
        "tipo": "Remoto ou híbrido",
        "senioridade": "Sênior (Tech Lead)",
        "salario": "R$ 15.000 a R$ 18.000",
        "contrato": "CLT ou PJ",
        "beneficios": "VR, Gympass",
        "plano_saude": "Sim",
        "origem": "Gupy (Itaú Unibanco)",
        "coletada_em": "2026-12-20",
        "status": "Nova",
        "aderente": True,
    },
    {
        "id": 8,
        "perfil_id": "p1",
        "titulo": "Analista de Marketing",
        "requisitos": "",
        "empresa": "",
        "coletada_em": "2026-12-20",
        "status": "Nova",
        "aderente": False,
    },
    {"id": 9, "perfil_id": "other", "titulo": "Data Engineer", "coletada_em": "2026-12-21", "status": "Nova"},
]


@pytest.fixture
def db_tables() -> dict[str, list[dict[str, Any]]]:
    return tables(
        **{name: [dict(r) for r in rows] for name, rows in track_rows().items()},
        **seeded_listing_rows(),
        vagas=[dict(j) for j in JOBS],
        execucoes=[
            {"perfil_id": "p1", "iniciada_em": "2026-12-20T08:00", "novas": 3, "descartadas": 1, "falhas": 0},
            {"perfil_id": "p1", "iniciada_em": "2026-12-21T08:00", "novas": 5, "descartadas": 2, "falhas": 1},
        ],
    )


def test_the_list_has_each_job_with_its_labels(api: TestClient, db_tables: dict[str, Any]) -> None:
    db_tables["perfis"][0]["ativo"] = True
    body = api.get("/jobs").json()
    assert body["active"] is True
    assert body["last_run"] == {"iniciada_em": "2026-12-21T08:00", "novas": 5, "descartadas": 2, "falhas": 1}
    assert [j["id"] for j in body["jobs"]] == [8, 7]  # this profile's, newest first (then the highest id)
    job = body["jobs"][1]
    assert {k: job[k] for k in ("track", "stack", "levels", "work_mode", "salary_band", "contracts")} == {
        "track": "Data",
        "stack": ["Python", "Spark", "Airflow"],
        "levels": ["Sênior", "Liderança"],
        "work_mode": "Híbrido",
        "salary_band": "R$ 15 a 20 mil",
        "contracts": ["CLT", "PJ"],
    }
    assert job["benefits"] == ["saude", "alimentacao", "academia"]
    assert job["benefit_labels"] == ["Plano de saúde", "VR / VA", "Gympass / Wellhub"]
    assert (job["company"], job["platform"]) == ("Itaú", "Gupy")
    other = body["jobs"][0]
    assert (other["track"], other["company"], other["levels"]) == (
        "Other",
        "Não informada",
        ["Não informado"],
    )


def test_the_filters_options_come_from_the_tables(api: TestClient) -> None:
    options = api.get("/jobs").json()["options"]
    assert options["track"] == ["Full", "Front", "Data", "AI", "BI", "Back", "Other"]
    assert options["level"][-2:] == ["Liderança", "Não informado"]
    assert options["work_mode"] == ["Remoto", "Híbrido", "Presencial", "Não informado"]
    assert options["salary_band"][0] == "Até R$ 5 mil" and options["salary_band"][-1] == "Não informado"
    assert options["contract"] == ["CLT", "PJ", "Estágio", "Outro", "Não informado"]
    assert options["benefit"][0] == {"value": "saude", "label": "Plano de saúde"}


def test_the_search_box_goes_to_the_full_text_search(api: TestClient, wire: FakePostgrest) -> None:
    body = api.get("/jobs", params={"q": "spark empresa:itaú"}).json()
    assert [j["id"] for j in body["jobs"]] == [7]
    assert body["last_run"]["novas"] == 5
    assert api.get("/jobs", params={"q": "empresa:itaú"}).json()["jobs"][0]["id"] == 8  # no words: no search


def test_the_list_goes_past_the_rows_the_database_answers_at_once(
    api: TestClient, db_tables: dict[str, Any]
) -> None:
    job = {**JOBS[1], "titulo": "Data Engineer"}
    db_tables["vagas"][:] = [{**job, "id": n} for n in range(1, 2302)]
    ids = [j["id"] for j in api.get("/jobs").json()["jobs"]]
    assert ids == list(range(2301, 0, -1))  # every one, once, in order


def test_without_a_profile_the_list_says_so(api: TestClient, db_tables: dict[str, Any]) -> None:
    db_tables["perfis"].clear()
    db_tables["execucoes"].clear()
    r = api.get("/jobs")
    assert r.status_code == 404
    assert r.json()["detail"].startswith("Sua conta ainda não tem perfil.")


def test_one_job_with_its_labels(api: TestClient) -> None:
    job = api.get("/jobs/7").json()["job"]
    assert (job["id"], job["track"], job["work_mode"]) == (7, "Data", "Híbrido")
    r = api.get("/jobs/99")
    assert (r.status_code, r.json()) == (404, {"detail": "Vaga não encontrada."})


def test_track_options_without_a_fallback() -> None:
    tracks: list[dict[str, Any]] = [
        {"id": "a", "label": "A", "is_fallback": False},
        {"id": "b", "label": "B"},
    ]
    assert track_options(tracks, [{"track_id": "b", "position": 1}]) == ["B", "A"]


def test_the_status_is_saved_when_the_database_accepts_it(api: TestClient, db_tables: dict[str, Any]) -> None:
    r = api.patch("/jobs/7", json={"status": "Candidatei"})
    assert (r.status_code, r.json()) == (200, {"message": "Status atualizado."})
    assert db_tables["vagas"][0]["status"] == "Candidatei"
    r = api.patch("/jobs/7", json={"status": "Contratado"})  # not in vagas_status_check
    assert (r.status_code, r.json()) == (422, {"detail": "Status inválido."})
    assert db_tables["vagas"][0]["status"] == "Candidatei"


def test_the_notes_are_cut_at_the_limit_the_table_keeps(api: TestClient, db_tables: dict[str, Any]) -> None:
    limit = next(s for s in db_tables["job_list_settings"] if s["key"] == "max_notes_chars")
    assert limit["value"] == "5000"
    limit["value"] = "5"
    assert api.patch("/jobs/7", json={"notes": "ligar amanhã"}).json() == {"message": "Notas salvas."}
    assert db_tables["vagas"][0]["notas"] == "ligar"


def test_the_edited_resume_is_saved_complete_without_empty_items(
    api: TestClient, db_tables: dict[str, Any]
) -> None:
    resume = {"nome": "Ana", "contatos": [{"texto": "ana@x"}, {"texto": " "}], "certificacoes": ["AWS", ""]}
    assert api.patch("/jobs/7", json={"resume": resume}).json() == {"message": "Currículo salvo."}
    saved = db_tables["vagas"][0]["curriculo_editado"]
    assert (saved["nome"], saved["contatos"], saved["certificacoes"]) == (
        "Ana",
        [{"texto": "ana@x", "url": ""}],
        ["AWS"],
    )
    assert saved["experiencias"] == []
    # null: back to the robot's resume
    assert api.patch("/jobs/7", json={"resume": None}).json() == {"message": "Currículo original restaurado."}
    assert db_tables["vagas"][0]["curriculo_editado"] is None


def test_a_change_needs_a_field_and_a_job_this_person_sees(api: TestClient) -> None:
    r = api.patch("/jobs/7", json={})
    assert (r.status_code, r.json()) == (422, {"detail": "Nada para salvar."})
    r = api.patch("/jobs/99", json={"status": "Nova"})  # missing, or another person's (RLS changes nothing)
    assert (r.status_code, r.json()) == (404, {"detail": "Vaga não encontrada."})


def test_other_database_errors_are_not_taken_for_an_invalid_status(
    api: TestClient, wire: FakePostgrest
) -> None:
    wire.down = True
    with pytest.raises(DatabaseError) as error:
        api.patch("/jobs/7", json={"status": "Nova"})
    assert error.value.code is None
