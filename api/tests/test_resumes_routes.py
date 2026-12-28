"""The resume endpoint (BFF): built from the stories, cleaned and saved as the job's edited resume."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.modules.profiles import source_lines
from app.modules.resumes import complete, drop_empty
from tests.test_profiles_routes import HEADING, STORY, profile, tables


@pytest.fixture
def db_tables() -> dict[str, list[dict[str, Any]]]:
    return tables()


def test_the_resume_is_built_from_the_stories_and_saved(api: TestClient, db_tables: dict[str, Any]) -> None:
    api.post("/profiles/raw-text", json={"text": f"{HEADING}\n{STORY}"})
    r = api.post("/resumes/from-stories", json={"job_id": 7})
    resume = r.json()["resume"]
    assert resume["subtitulo"] == "Engenharia de Dados | Python · Airflow"
    assert resume["experiencias"][0]["topicos"][0].startswith("Reduzi o fechamento")
    assert db_tables["vagas"][0]["curriculo_editado"] == resume


def test_without_stories_or_job_nothing_is_built(api: TestClient, db_tables: dict[str, Any]) -> None:
    r = api.post("/resumes/from-stories", json={"job_id": 7})
    assert (r.status_code, r.json()["detail"]) == (
        422,
        "Sua base ainda não tem histórias: responda a entrevista na Minha base.",
    )
    r = api.post("/resumes/from-stories", json={"job_id": 99})
    assert (r.status_code, r.json()["detail"]) == (404, "Vaga ou perfil não encontrado.")
    assert "curriculo_editado" not in db_tables["vagas"][0]
    assert profile(db_tables)["perfil_estruturado"] is None


def test_a_resume_is_completed_and_its_empty_items_dropped() -> None:
    full = complete(
        {"contatos": [{"texto": "a@b.c"}, {}], "experiencias": [{"cargo": "Dev", "topicos": ["", "x"]}, {}]}
    )
    assert full["contatos"] == [{"texto": "a@b.c", "url": ""}, {"texto": "", "url": ""}]
    assert full["nome"] == "" and full["projetos"] == [] and full["experiencias"][1]["cargo"] == ""
    clean = drop_empty(
        {
            **full,
            "projetos": [{"nome": "", "descricao": "x"}],
            "formacao": [{"curso": " ", "instituicao": "", "periodo": ""}],
        }
        | {"competencias": [{"categoria": "", "itens": ""}], "certificacoes": [" "], "idiomas": ["Inglês"]}
    )
    assert clean["contatos"] == [{"texto": "a@b.c", "url": ""}]
    assert [e["topicos"] for e in clean["experiencias"]] == [["x"]]
    assert (clean["projetos"], clean["formacao"], clean["competencias"]) == ([], [], [])
    assert (clean["certificacoes"], clean["idiomas"]) == ([], ["Inglês"])


def test_a_job_in_english_gets_the_translated_lines(api: TestClient, db_tables: dict[str, Any]) -> None:
    api.post("/profiles/raw-text", json={"text": f"{HEADING}\n{STORY}"})
    db_tables["vagas"][0]["idioma"] = "en"
    db_tables["profile_translations"] = []

    def first_line() -> str:
        resume = api.post("/resumes/from-stories", json={"job_id": 7}).json()["resume"]
        line: str = resume["experiencias"][0]["topicos"][0]
        return line

    assert first_line().startswith("Reduzi o fechamento")  # no translation yet: as the person wrote it
    lines = source_lines(profile(db_tables)["perfil_estruturado"])
    db_tables["profile_translations"] = [
        {"perfil_id": "p1", "language": "en", "source": s, "text": f"EN {s}"} for s in lines
    ] + [{"perfil_id": "p1", "language": "pt", "source": s, "text": "x"} for s in lines]
    assert first_line().startswith("EN Reduzi o fechamento")
