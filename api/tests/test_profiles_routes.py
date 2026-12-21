"""The profile endpoints (BFF): what the site posts, what is saved as the user, and the messages."""

from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.shared.auth import get_jwks
from app.shared.db import get_database
from app.shared.jwks import JwksCache
from app.shared.settings import Settings, get_settings
from tests.conftest import CATALOG_ROWS, USER_ID, TokenFactory
from tests.fake_postgrest import FakePostgrest, fake_database, seeded_question_rows

STORY = "Reduzi o fechamento de 12 h para 11 min automatizando a conciliação com Python e Airflow."
RESUME = "\n".join(
    [
        "Ana Lima",
        "Resumo",
        "Engenheira de dados.",
        "Experiência",
        "Acme | Engenheira de Dados | 2022 - atual",
        "- Migrei 40 pipelines para Airflow, reduzindo falhas em 60%.",
        "Formação",
        "Sistemas de Informação - UFPE",
    ]
)
HEADING = "Acme — Engenheira de Dados (2022 \u2013 atual)"


def tables(**extra: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    base: dict[str, list[dict[str, Any]]] = {
        **json.loads(CATALOG_ROWS.read_text(encoding="utf-8")),
        "perfis": [
            {
                "id": "p1",
                "dono": USER_ID,
                "nome": "Ana",
                "perfil": "",
                "perfil_estruturado": None,
                "cargos": "",
                "modalidades": [],
                "salario_minimo": 0,
                "cidades_aceitas": [],
            }
        ],
        "interview_questions": seeded_question_rows(),
        "entradas_perfil": [],
        "vagas": [
            {
                "id": 7,
                "titulo": "Data Engineer",
                "requisitos": "Python, Spark e Airflow",
                "atividades": "",
                "idioma": "pt",
                "aderente": True,
                "status": "Nova",
                "coletada_em": "2026-12-20",
            }
        ],
    }
    return {**base, **extra}


@pytest.fixture
def db_tables() -> dict[str, list[dict[str, Any]]]:
    return tables()


@pytest.fixture
def wire(db_tables: dict[str, list[dict[str, Any]]]) -> FakePostgrest:
    return fake_database(db_tables)[1]


@pytest.fixture
def api(
    settings: Settings, jwks: JwksCache, wire: FakePostgrest, make_token: TokenFactory
) -> Iterator[TestClient]:
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_jwks] = lambda: jwks
    database = fake_database(wire.tables)[0]
    database._transport = wire  # the same wire, so the test sees every call
    app.dependency_overrides[get_database] = lambda: database
    with TestClient(app, headers={"Authorization": f"Bearer {make_token()}"}) as client:
        yield client


def profile(db_tables: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    row: dict[str, Any] = db_tables["perfis"][0]
    return row


def test_loose_text_becomes_stories_and_is_kept(api: TestClient, db_tables: dict[str, Any]) -> None:
    r = api.post("/profiles/raw-text", json={"text": f"{HEADING}\n{STORY}"})
    assert r.status_code == 200
    report = r.json()["report"]
    assert [h["experiencia"] for h in report["historias"]] == ["Acme — Engenheira de Dados"]
    assert "preenchidos" not in report
    saved = profile(db_tables)
    assert saved["perfil_estruturado"]["experiencias"][0]["empresa"] == "Acme"
    assert "Experiência | Empresa: Acme" in saved["perfil"]
    (entry,) = db_tables["entradas_perfil"]
    assert entry["perfil_id"] == "p1" and entry["relatorio"] == report and entry["texto"].startswith("Acme")


def test_a_whole_resume_goes_through_the_document_reader(api: TestClient, db_tables: dict[str, Any]) -> None:
    report = api.post("/profiles/raw-text", json={"text": RESUME}).json()["report"]
    assert "1 formação" in report["preenchidos"]
    assert profile(db_tables)["perfil_estruturado"]["formacao"][0]["curso"] == "Sistemas de Informação - UFPE"


def test_the_text_goes_to_the_chosen_experience(api: TestClient, db_tables: dict[str, Any]) -> None:
    new = {"target": "nova", "new_company": "Beta", "new_role": "Analista", "new_period": "2020 - 2021"}
    api.post("/profiles/raw-text", json={"text": STORY, **new})
    api.post(
        "/profiles/raw-text",
        json={"text": "Automatizei o faturamento com SQL em 2 semanas.", "target": "exp:0"},
    )
    (beta,) = profile(db_tables)["perfil_estruturado"]["experiencias"]
    assert (beta["empresa"], beta["periodo"], len(beta["conquistas"])) == ("Beta", "2020 - 2021", 2)


def test_an_answer_mark_is_never_read_as_a_resume(api: TestClient) -> None:
    report = api.post("/profiles/raw-text", json={"answer": "[#exp:Acme periodo] ", "text": RESUME}).json()[
        "report"
    ]
    assert "preenchidos" not in report


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ({"text": "  "}, "Escreva ou cole algum texto."),
        ({"answer": "[#h1 metrica] ", "text": ""}, "Escreva ou cole algum texto."),
        ({"text": "x" * 20001}, "Texto grande demais: mande em partes de até 20 mil caracteres."),
    ],
)
def test_raw_text_messages(api: TestClient, body: dict[str, str], message: str) -> None:
    r = api.post("/profiles/raw-text", json=body)
    assert (r.status_code, r.json()) == (422, {"detail": message})


def test_without_a_profile_nothing_is_read(api: TestClient, db_tables: dict[str, Any]) -> None:
    db_tables["perfis"].clear()
    r = api.post("/profiles/raw-text", json={"text": STORY})
    assert (r.status_code, r.json()) == (404, {"detail": "Perfil não encontrado."})
    assert api.get("/profiles/interview", params={"scope": "base"}).status_code == 404


def test_the_interview_of_minha_base_and_of_a_job(api: TestClient) -> None:
    base = api.get("/profiles/interview", params={"scope": "base"}).json()
    assert base["questions"][0]["kind"] == "roles"
    assert {m["kind"] for m in base["map"]} >= {"roles", "job_technology", "accepted_cities"}
    assert any(q["kind"] == "job_technology" and q["term"] == "Spark" for q in base["questions"])
    job = api.get("/profiles/interview", params={"scope": "job:7"}).json()
    assert job["map"] is None
    assert [q["target"] for q in job["questions"]] == ["Python", "Spark", "Airflow"]


@pytest.mark.parametrize("scope", ["job:99", "nothing", "job:x"])
def test_an_unknown_scope_is_404(api: TestClient, scope: str) -> None:
    r = api.get("/profiles/interview", params={"scope": scope})
    assert (r.status_code, r.json()) == (404, {"detail": "Perfil ou vaga não encontrado."})


def question(api: TestClient, kind: str) -> str:
    found = next(
        q
        for q in api.get("/profiles/interview", params={"scope": "base"}).json()["questions"]
        if q["kind"] == kind
    )
    return json.dumps(found)


def test_an_answer_is_saved_with_its_question(api: TestClient, db_tables: dict[str, Any]) -> None:
    r = api.post(
        "/profiles/interview/answers",
        json={"question": question(api, "salary"), "text": "R$ 9.500", "scope": "base"},
    )
    body = r.json()
    assert body["summary"] == "Salário mínimo: R$ 9.500"
    assert body["answer"] == "R$ 9.500" and body["question"].startswith("Qual")
    assert all(q["kind"] != "salary" for q in body["questions"]) and body["map"]
    assert profile(db_tables)["salario_minimo"] == 9500
    assert db_tables["entradas_perfil"][0]["relatorio"]["key"] == "salary:"


def test_a_negative_answer_changes_nothing_and_is_not_asked_again(
    api: TestClient, db_tables: dict[str, Any]
) -> None:
    wire_calls_before = len(db_tables["entradas_perfil"])
    r = api.post(
        "/profiles/interview/answers", json={"question": question(api, "salary"), "text": "não tenho"}
    )
    assert r.json()["summary"] == "Anotado: essa pergunta não volta."
    assert r.json()["questions"] is None
    assert profile(db_tables)["salario_minimo"] == 0
    assert len(db_tables["entradas_perfil"]) == wire_calls_before + 1
    assert all(
        q["kind"] != "salary"
        for q in api.get("/profiles/interview", params={"scope": "base"}).json()["questions"]
    )


def test_an_answer_about_a_story_goes_through_the_organizer(
    api: TestClient, db_tables: dict[str, Any]
) -> None:
    api.post("/profiles/raw-text", json={"text": f"{HEADING}\n{STORY}"})
    r = api.post(
        "/profiles/interview/answers",
        json={"question": question(api, "story_context"), "text": "Era tudo manual."},
    )
    assert r.json()["summary"] == "1 história completada"
    story = profile(db_tables)["perfil_estruturado"]["experiencias"][0]["conquistas"][0]
    assert story["contexto"] == "Era tudo manual."


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ({"question": "{", "text": "x"}, "Pergunta inválida: recarregue a página."),
        (
            {"question": json.dumps({"kind": "salary", "key": "salary:", "text": "?"}), "text": " "},
            "Escreva a sua resposta.",
        ),
        (
            {"question": json.dumps({"kind": "salary", "key": "salary:", "text": "?"}), "text": "x" * 20001},
            "Resposta grande demais: mande em partes de até 20 mil caracteres.",
        ),
    ],
)
def test_answer_messages(api: TestClient, body: dict[str, str], message: str) -> None:
    r = api.post("/profiles/interview/answers", json=body)
    assert (r.status_code, r.json()) == (422, {"detail": message})


def test_the_database_runs_as_the_signed_in_user(api: TestClient, wire: FakePostgrest) -> None:
    api.get("/profiles/interview", params={"scope": "job:7"})
    assert ("GET", "perfis") in wire.calls
    assert (
        api.get("/profiles/interview", params={"scope": "base"}, headers={"Authorization": ""}).status_code
        == 401
    )
