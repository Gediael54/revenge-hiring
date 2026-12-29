"""The jobs endpoints (BFF): the account's list and one job, with the labels computed from the rule tables,
and the changes the job page saves (status, notes, edited resume)."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.modules.jobs import Labeler
from app.modules.rules import track_options
from app.shared.db import DatabaseError
from tests.fake_postgrest import FakePostgrest
from tests.listing_seed import seeded_listing_rows, seeded_search_words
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
        search_words=seeded_search_words(),
        vagas=[dict(j) for j in JOBS],
        robot_runs=[
            {
                "profile_id": "p1",
                "started_at": "2026-12-20T08:00",
                "new_jobs": 3,
                "ruled_out": 1,
                "failed": 0,
            },
            {
                "profile_id": "p1",
                "started_at": "2026-12-21T08:00",
                "new_jobs": 5,
                "ruled_out": 2,
                "failed": 1,
            },
        ],
    )


def test_the_list_has_each_job_with_its_labels(api: TestClient, db_tables: dict[str, Any]) -> None:
    db_tables["profiles"][0]["active"] = True
    body = api.get("/jobs").json()
    assert body["active"] is True
    assert body["last_run"] == {"started_at": "2026-12-21T08:00", "new_jobs": 5, "ruled_out": 2, "failed": 1}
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
    whole = api.get("/jobs").json()["options"]
    assert whole["track"] == [
        {"value": "Data", "label": "Data", "count": 1},  # only the tracks some job has
        {"value": "Other", "label": "Other", "count": 1},
    ]
    assert whole["benefit"][0] == {"value": "saude", "label": "Plano de saúde", "count": 1}
    options = {facet: [o["value"] for o in found] for facet, found in whole.items()}
    assert options["level"][-2:] == ["Liderança", "Não informado"]
    assert options["work_mode"] == ["Remoto", "Híbrido", "Presencial", "Não informado"]
    assert options["salary_band"][0] == "Até R$ 5 mil" and options["salary_band"][-1] == "Não informado"
    assert options["contract"] == ["CLT", "PJ", "Estágio", "Outro", "Não informado"]
    assert options["stack"] == ["Airflow", "Python", "Spark"]
    assert options["company"] == ["Itaú", "Não informada"]
    assert options["published"] == ["0", "1", "3", "7", "30"]


def test_the_search_box_goes_to_the_full_text_search(api: TestClient, wire: FakePostgrest) -> None:
    body = api.get("/jobs", params={"q": "spark empresa:itaú"}).json()
    assert [j["id"] for j in body["jobs"]] == [7]
    assert body["last_run"]["new_jobs"] == 5
    # no words: nothing for the full-text search, the field filter alone
    assert [j["id"] for j in api.get("/jobs", params={"q": "empresa:itaú"}).json()["jobs"]] == [7]
    assert api.get("/jobs", params={"q": "(" * 5000}).json()["total"] == 2  # cut, never an error


def test_the_search_box_reads_a_sentence(api: TestClient) -> None:
    def ids(q: str) -> list[int]:
        return [j["id"] for j in api.get("/jobs", params={"q": q}).json()["jobs"]]

    assert ids("vagas híbridas de python sem estágio no itaú") == [7]
    assert ids("vagas híbridas") == [7]
    assert ids("sem ser híbrido") == [8]


def test_the_list_goes_past_the_rows_the_database_answers_at_once(
    api: TestClient, db_tables: dict[str, Any]
) -> None:
    job = {**JOBS[1], "titulo": "Data Engineer"}
    db_tables["vagas"][:] = [{**job, "id": n} for n in range(1, 2302)]
    body = api.get("/jobs", params={"limit": 5000}).json()
    assert [j["id"] for j in body["jobs"]] == list(range(2301, 0, -1))  # every one, once, in order
    page = api.get("/jobs").json()
    assert (len(page["jobs"]), page["page_size"], page["total"]) == (50, 50, 2301)
    assert page["status_counts"] == {"Nova": 2301}


def test_the_filters_choose_and_sort_the_jobs(api: TestClient, db_tables: dict[str, Any]) -> None:
    def ids(**params: str | list[str]) -> list[int]:
        return [j["id"] for j in api.get("/jobs", params=params).json()["jobs"]]

    db_tables["vagas"].append({**JOBS[0], "id": 10, "status": "Arquivada", "empresa": "Acme"})
    assert ids(stack=["python", "Spark"], level="Liderança", benefit="saude") == [7]
    assert ids(company="Itaú", company_mode="hide") == [8]
    assert ids(status="Arquivada") == [10]
    assert ids(sort="oldest") == [7, 8]
    assert api.get("/jobs").json()["status_counts"] == {"Nova": 2, "Arquivada": 1}
    assert api.get("/jobs", params={"sort": "random"}).status_code == 422


def test_stored_labels_are_used_while_the_rules_are_the_same(
    api: TestClient, db_tables: dict[str, Any], wire: FakePostgrest
) -> None:
    version = Labeler(db_tables).version
    stored = {**Labeler(db_tables).labels(JOBS[0]), "track": "From the table"}
    db_tables["job_labels"] = [{"job_id": n, "version": version, "labels": stored} for n in (7, 8)]
    body = api.get("/jobs").json()
    assert [j["track"] for j in body["jobs"]] == ["From the table"] * 2
    assert not {"job_labels", "requisitos", "beneficios"} & set(body["jobs"][0])  # only what a card shows
    assert wire.calls.count(("GET", "vagas")) == 5  # one read of each page
    db_tables["job_labels"][0]["version"] = "older"
    assert [j["track"] for j in api.get("/jobs").json()["jobs"]] == ["Other", "Data"]  # computed again


def test_the_rules_are_read_once_for_several_requests(api: TestClient, wire: FakePostgrest) -> None:
    api.get("/jobs")
    api.get("/jobs/7")
    assert wire.calls.count(("GET", "job_label_rules")) == 1


def test_without_a_profile_the_list_says_so(api: TestClient, db_tables: dict[str, Any]) -> None:
    db_tables["profiles"].clear()
    db_tables["robot_runs"].clear()
    r = api.get("/jobs")
    assert r.status_code == 404
    assert r.json()["detail"].startswith("Sua conta ainda não tem perfil.")


def test_one_job_with_its_labels(api: TestClient, db_tables: dict[str, Any]) -> None:
    page = api.get("/jobs/7").json()
    job = page["job"]
    assert page["has_profile"] is True
    db_tables["profiles"].clear()
    assert api.get("/jobs/7").json()["has_profile"] is False
    assert (job["id"], job["track"], job["work_mode"]) == (7, "Data", "Híbrido")
    r = api.get("/jobs/99")
    assert (r.status_code, r.json()) == (404, {"detail": "Vaga não encontrada."})


def test_the_resumes_come_complete_and_without_placeholders(
    api: TestClient, db_tables: dict[str, Any]
) -> None:
    job = db_tables["vagas"][0]
    job["curriculo"] = {
        "nome": "Ana",
        "contatos": [{"texto": "Recife"}],
        "experiencias": [{"cargo": "[Cargo não informado]", "topicos": ["Dev [PREENCHER] Sênior", "[a] b"]}],
        "certificacoes": None,
    }
    job["curriculo_editado"] = None
    got = api.get("/jobs/7").json()["job"]
    assert got["curriculo_editado"] is None
    resume = got["curriculo"]
    assert resume["contatos"] == [{"texto": "Recife", "url": ""}]
    assert resume["experiencias"] == [
        {"cargo": "", "empresa": "", "periodo": "", "local": "", "topicos": ["Dev Sênior", "[a] b"]}
    ]
    assert (resume["resumo"], resume["certificacoes"], resume["idiomas"]) == ("", [], [])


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
    answer = api.patch("/jobs/7", json={"resume": resume}).json()
    saved = db_tables["vagas"][0]["curriculo_editado"]
    assert answer == {"message": "Currículo salvo.", "resume": saved}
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
