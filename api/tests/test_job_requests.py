"""Jobs added by hand: what is saved, the messages, and starting the robot."""

from __future__ import annotations

import io
import json
import urllib.error
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import HttpUrl, SecretStr

from app.modules.jobs.robot import get_robot, start_robot
from app.shared.db import DatabaseError
from app.shared.settings import Settings
from tests.conftest import SUPABASE_URL
from tests.fake_postgrest import FakePostgrest
from tests.test_profiles_routes import tables


@pytest.fixture
def db_tables() -> dict[str, list[dict[str, Any]]]:
    return tables(
        job_requests=[
            {"id": 1, "title": "Old", "status": "Processado", "created_at": "2026-12-20"},
            {"id": 2, "title": "New", "status": "Pendente", "created_at": "2026-12-21"},
        ]
    )


def test_the_requests_newest_first(api: TestClient, db_tables: dict[str, Any]) -> None:
    body = api.get("/job-requests").json()
    assert body["has_profile"] is True
    assert [r["title"] for r in body["requests"]] == ["New", "Old"]
    db_tables["profiles"].clear()
    assert api.get("/job-requests").json()["has_profile"] is False


def test_a_link_is_saved_trimmed_for_the_accounts_profile(api: TestClient, db_tables: dict[str, Any]) -> None:
    r = api.post("/job-requests", json={"url": " https://x.com/v ", "title": " Dados ", "notes": "post"})
    assert (r.status_code, r.json()["message"]) == (
        200,
        "Vaga enviada. O robô gera o currículo e o Sobre Mim na próxima execução.",
    )
    assert db_tables["job_requests"][-1] == {
        "profile_id": "p1",
        "url": "https://x.com/v",
        "title": "Dados",
        "company": "",
        "description": "",
        "notes": "post",
    }


def test_a_long_description_needs_no_link(api: TestClient, db_tables: dict[str, Any]) -> None:
    assert api.post("/job-requests", json={"description": "d" * 50}).status_code == 200
    r = api.post("/job-requests", json={"description": "d" * 49 + "  "})
    assert r.status_code == 422
    assert r.json()["detail"].startswith("Cole o link da vaga ou a descrição completa")
    assert len(db_tables["job_requests"]) == 3


@pytest.mark.parametrize("url", ["javascript:alert(1)", "ftp://a.com", "nada", "http://", "http://[x"])
def test_the_link_must_be_http(api: TestClient, url: str) -> None:
    r = api.post("/job-requests", json={"url": url})
    assert (r.status_code, r.json()["detail"]) == (422, "O link precisa começar com http:// ou https://.")


def test_without_a_profile_nothing_is_saved(api: TestClient, db_tables: dict[str, Any]) -> None:
    db_tables["profiles"].clear()
    r = api.post("/job-requests", json={"url": "https://x.com/v"})
    assert (r.status_code, r.json()["detail"]) == (404, "Sua conta ainda não tem perfil.")


def test_other_database_errors_are_not_taken_for_a_short_text(
    api: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("tests.fake_postgrest._refused", lambda *_: "42501")
    with pytest.raises(DatabaseError):
        api.post("/job-requests", json={"url": "https://x.com/v"})


def test_only_a_pending_request_can_be_cancelled(
    api: TestClient, wire: FakePostgrest, db_tables: dict[str, Any]
) -> None:
    assert api.delete("/job-requests/2").json() == {"message": "Pedido cancelado."}
    r = api.delete("/job-requests/1")
    assert (r.status_code, r.json()["detail"]) == (404, "Pedido não encontrado ou já processado.")
    assert [r["id"] for r in db_tables["job_requests"]] == [1]


# ------------------------------------------------------------------ starting the robot
class Accepted(io.BytesIO):
    status = 204


WITH_ROBOT = Settings(
    supabase_url=HttpUrl(SUPABASE_URL), robot_github_token=SecretStr("gh"), robot_repository="owner/repo"
)


def test_the_robot_starts_when_the_job_is_sent(api: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    api.app.dependency_overrides[get_robot] = lambda: get_robot(WITH_ROBOT)  # type: ignore[attr-defined]
    seen: list[Any] = []

    def accept(request: Any, timeout: float) -> Accepted:  # noqa: ANN401 - urllib's Request
        seen.append(request)
        return Accepted()

    monkeypatch.setattr("urllib.request.urlopen", accept)
    r = api.post("/job-requests", json={"url": "https://x.com/v"})
    assert r.json()["message"].startswith("Vaga enviada. O robô já começou")
    assert seen[0].full_url == "https://api.github.com/repos/owner/repo/actions/workflows/robo.yml/dispatches"
    assert json.loads(seen[0].data) == {"ref": "main", "inputs": {"so_pedidos": "true"}}
    assert seen[0].headers["Authorization"] == "Bearer gh"


def test_a_refusal_leaves_the_job_for_the_next_run(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(request: Any, timeout: float) -> Accepted:  # noqa: ANN401 - urllib's Request
        raise urllib.error.HTTPError(request.full_url, 403, "no", {}, io.BytesIO())  # type: ignore[arg-type]

    monkeypatch.setattr("urllib.request.urlopen", refuse)
    assert start_robot(WITH_ROBOT) is False
