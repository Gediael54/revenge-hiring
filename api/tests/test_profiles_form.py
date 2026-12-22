""" "Meu perfil": reading the form (limits, lists, sections) and its endpoints."""

from __future__ import annotations

import json
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.modules.profiles.base import empty
from app.modules.profiles.form import MAX_SECTIONS, FormError, ProfileForm, read_form, read_sections
from tests.conftest import USER_ID
from tests.fake_postgrest import FakePostgrest

SECTIONS = {
    **empty(),
    "contatos": {**empty()["contatos"], "nome": "Ana"},
    "skills": [{"categoria": "Dados", "itens": "SQL"}],
}
TEXT = "Contatos | Nome | Ana\nSkills | Dados | SQL"
FORM: dict[str, Any] = {
    "name": " Ana ",
    "active": True,
    "roles": "Backend",
    "unwanted": "BI",
    "work_modes": ["Remoto", "Marte"],
    "cities": "Recife, Caruaru\r\nRecife",
    "affirmative_groups": ["women", "", "women"],
    "min_salary": "3000",
    "benefits": "plano",
    "search_terms": "python\ngo\n\npython",
    "include_words": "",
    "exclude_words": "vendas",
    "max_jobs_per_day": "999",
    "sections": json.dumps(SECTIONS),
}


def test_reads_every_field() -> None:
    assert read_form(ProfileForm(**FORM)) == {
        "nome": "Ana",
        "ativo": True,
        "perfil": TEXT,
        "perfil_estruturado": SECTIONS,
        "cargos": "Backend",
        "nao_quero": "BI",
        "modalidades": ["Remoto"],
        "cidades_aceitas": ["Recife", "Caruaru"],
        "grupos_afirmativos": ["women"],
        "salario_minimo": 3000,
        "beneficios_desejados": "plano",
        "termos_busca": ["python", "go"],
        "palavras_incluir": [],
        "palavras_excluir": ["vendas"],
        "max_vagas_dia": 200,
    }


@pytest.mark.parametrize(
    ("typed", "saved"), [("", 0), ("abc", 0), ("-5", 0), (" 12,5", 12), ("2000000", 1_000_000)]
)
def test_the_salary_stays_within_limits(typed: str, saved: int) -> None:
    assert read_form(ProfileForm(**{**FORM, "min_salary": typed}))["salario_minimo"] == saved


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"name": " "}, "Dê um nome ao perfil (até 80 caracteres)."),
        ({"name": "x" * 81}, "Dê um nome ao perfil (até 80 caracteres)."),
        ({"work_modes": ["Marte"]}, "Escolha pelo menos uma modalidade."),
        ({"sections": ""}, "Não foi possível ler o Meu Perfil"),
        ({"sections": "{quebrado"}, "Não foi possível ler o Meu Perfil"),
        ({"sections": "[1,2]"}, "Não foi possível ler o Meu Perfil"),
        ({"sections": "x" * (MAX_SECTIONS + 1)}, "ficou grande demais"),
    ],
)
def test_a_wrong_form_says_what_is_wrong(change: dict[str, Any], message: str) -> None:
    with pytest.raises(FormError) as e:
        read_form(ProfileForm(**{**FORM, **change}))
    assert message in str(e.value)


def test_sections_come_out_complete() -> None:
    assert read_sections('{"resumo":"Oi","extra":1}') == {**empty(), "resumo": "Oi"}


# ------------------------------------------------------------------ endpoints
@pytest.fixture
def db_tables() -> dict[str, list[dict[str, Any]]]:
    return {
        "perfis": [
            {"id": "p0", "dono": "someone-else", "nome": "Bia", "perfil": "", "perfil_estruturado": None},
            {"id": "p1", "dono": USER_ID, "nome": "Ana", "perfil": "Resumo | Oi", "perfil_estruturado": None},
        ],
        "affirmative_groups": [
            {"id": "disability", "label": "PcD", "position": 30, "pattern": "x"},
            {"id": "women", "label": "Mulheres", "position": 10, "pattern": "x"},
        ],
    }


def test_opens_the_form_with_an_old_profile_read_into_sections(api: TestClient) -> None:
    answer = api.get("/profiles/me").json()
    assert (answer["profile"]["id"], answer["profile"]["nome"]) == ("p1", "Ana")
    assert answer["profile"]["perfil_estruturado"] == {**empty(), "resumo": "Oi"}
    assert answer["work_modes"] == ["Remoto", "Híbrido", "Presencial"]
    assert answer["affirmative_groups"] == [
        {"id": "women", "label": "Mulheres"},
        {"id": "disability", "label": "PcD"},
    ]


def test_saves_only_the_persons_own_profile(api: TestClient, db_tables: dict[str, Any]) -> None:
    r = api.put("/profiles/me", json=FORM)
    assert (r.status_code, r.json()) == (200, {"message": "Perfil salvo."})
    other, mine = db_tables["perfis"]
    assert (mine["nome"], mine["perfil"], mine["perfil_estruturado"]) == ("Ana", TEXT, SECTIONS)
    assert other["nome"] == "Bia" and other["perfil"] == ""


def test_a_wrong_form_saves_nothing(api: TestClient, wire: FakePostgrest) -> None:
    r = api.put("/profiles/me", json={**FORM, "work_modes": []})
    assert (r.status_code, r.json()["detail"]) == (422, "Escolha pelo menos uma modalidade.")
    assert wire.calls == []


def test_an_account_without_a_profile(api: TestClient, db_tables: dict[str, Any]) -> None:
    db_tables["perfis"].pop()
    for r in (api.get("/profiles/me"), api.put("/profiles/me", json=FORM)):
        assert (r.status_code, r.json()["detail"]) == (404, "Perfil não encontrado.")


def test_shows_the_text_of_sections_not_saved_yet(api: TestClient, wire: FakePostgrest) -> None:
    assert api.post("/profiles/text", json={"sections": json.dumps(SECTIONS)}).json() == {"text": TEXT}
    assert api.post("/profiles/text", json={"sections": "nope"}).status_code == 422
    assert wire.calls == []


def test_the_form_asks_for_a_signed_in_person(client: TestClient) -> None:
    assert client.get("/profiles/me").status_code == 401
    assert client.post("/profiles/text", json={"sections": "{}"}).status_code == 401
