"""Database access as the user (app.shared.db): what goes over the wire, and how failures come back."""

from __future__ import annotations

import io
import json
import urllib.error
from collections.abc import Mapping
from typing import Any

import pytest
from fastapi import HTTPException
from pydantic import HttpUrl, SecretStr

from app.shared import db as db_module
from app.shared.auth import AuthenticatedUser
from app.shared.db import Database, DatabaseError, get_database, urllib_transport
from app.shared.settings import Settings
from tests.conftest import SECRET, SUPABASE_URL


class Wire:
    """A transport that records each call and answers what it was given."""

    def __init__(self, status: int = 200, body: bytes = b"[]") -> None:
        self.status, self.body = status, body
        self.calls: list[tuple[str, str, dict[str, str], Any]] = []

    def __call__(
        self, method: str, url: str, headers: Mapping[str, str], body: bytes | None
    ) -> tuple[int, bytes]:
        self.calls.append((method, url, dict(headers), json.loads(body) if body else None))
        return self.status, self.body


def test_select_sends_the_public_key_and_the_users_token() -> None:
    wire = Wire(body=b'[{"id": 1}]')
    rows = Database(SUPABASE_URL + "/", "anon", "user-token", wire).select(
        "profiles", {"select": "id", "id": "eq.1"}
    )
    assert rows == [{"id": 1}]
    method, url, headers, body = wire.calls[0]
    assert (method, url, body) == ("GET", f"{SUPABASE_URL}/rest/v1/profiles?select=id&id=eq.1", None)
    assert headers["apikey"] == "anon" and headers["Authorization"] == "Bearer user-token"
    assert "Prefer" not in headers


def test_update_and_insert_send_json_and_say_what_to_return() -> None:
    wire = Wire(body=b'[{"id": "p1"}]')
    database = Database(SUPABASE_URL, "anon", "t", wire)
    assert database.update("profiles", {"roles": "Dados"}, {"id": "eq.p1"}) == [{"id": "p1"}]
    wire.body = b""
    database.insert("profile_entries", {"text": "ação"})
    (m1, u1, h1, b1), (m2, u2, h2, b2) = wire.calls
    assert (m1, u1, h1["Prefer"], b1) == (
        "PATCH",
        f"{SUPABASE_URL}/rest/v1/profiles?id=eq.p1",
        "return=representation",
        {"roles": "Dados"},
    )
    assert (m2, u2, h2["Prefer"], b2) == (
        "POST",
        f"{SUPABASE_URL}/rest/v1/profile_entries",
        "return=minimal",
        {"text": "ação"},
    )


def test_an_error_answer_raises() -> None:
    with pytest.raises(DatabaseError, match="GET profiles: 401 denied"):
        Database(SUPABASE_URL, "anon", "t", Wire(401, b"denied")).select("profiles", {})


@pytest.mark.parametrize(
    ("answer", "code"),
    [
        (b'{"code": "23514", "message": "violates check"}', "23514"),
        (b'{"code": 23514}', None),
        (b"[1]", None),
        (b"denied", None),
    ],
)
def test_the_error_keeps_the_postgres_code_when_there_is_one(answer: bytes, code: str | None) -> None:
    with pytest.raises(DatabaseError) as error:
        Database(SUPABASE_URL, "anon", "t", Wire(400, answer)).update("vagas", {}, {})
    assert error.value.code == code


class FakeResponse(io.BytesIO):
    status = 200

    def __enter__(self) -> FakeResponse:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()


def test_the_urllib_transport_answers_status_and_body(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[Any] = []

    def ok(request: Any, timeout: float) -> FakeResponse:  # noqa: ANN401 - urllib's Request
        seen.append((request.get_method(), request.full_url, request.data, timeout))
        return FakeResponse(b"[]")

    monkeypatch.setattr("urllib.request.urlopen", ok)
    assert urllib_transport("POST", "http://x/rest/v1/t", {"A": "1"}, b"{}") == (200, b"[]")
    assert seen == [("POST", "http://x/rest/v1/t", b"{}", db_module.TIMEOUT_SECONDS)]


def test_the_urllib_transport_returns_http_errors_and_raises_on_network_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def refused(request: Any, timeout: float) -> FakeResponse:  # noqa: ANN401 - urllib's Request
        raise urllib.error.HTTPError(request.full_url, 403, "Forbidden", {}, io.BytesIO(b"no"))  # type: ignore[arg-type]

    monkeypatch.setattr("urllib.request.urlopen", refused)
    assert urllib_transport("GET", "http://x", {}, None) == (403, b"no")

    def down(request: Any, timeout: float) -> FakeResponse:  # noqa: ANN401 - urllib's Request
        raise urllib.error.URLError("refused")

    monkeypatch.setattr("urllib.request.urlopen", down)
    with pytest.raises(DatabaseError, match="GET http://x failed"):
        urllib_transport("GET", "http://x", {}, None)


def test_the_dependency_needs_the_public_key() -> None:
    user = AuthenticatedUser(id="u1", access_token="token")
    unset = Settings(supabase_url=HttpUrl(SUPABASE_URL), supabase_jwt_secret=SecretStr(SECRET))
    with pytest.raises(HTTPException) as error:
        get_database(user, unset)
    assert error.value.status_code == 503
    ready = Settings(supabase_url=HttpUrl(SUPABASE_URL), supabase_anon_key="anon")
    assert isinstance(get_database(user, ready), Database)


def test_several_reads_go_out_together_and_come_back_by_name() -> None:
    wire = Wire(body=b'[{"id": 1}]')
    database = Database(SUPABASE_URL, "anon", "t", wire)
    got = database.select_many({"profiles": {"select": "id"}, "vagas#last": {"limit": "1"}})
    assert got == {"profiles": [{"id": 1}], "vagas#last": [{"id": 1}]}
    assert sorted(url for _, url, _, _ in wire.calls) == [
        f"{SUPABASE_URL}/rest/v1/profiles?select=id",
        f"{SUPABASE_URL}/rest/v1/vagas?limit=1",
    ]


def test_delete_returns_the_rows_deleted() -> None:
    wire = Wire(body=b'[{"id": 3}]')
    assert Database(SUPABASE_URL, "anon", "t", wire).delete("job_requests", {"id": "eq.3"}) == [{"id": 3}]
    method, url, headers, body = wire.calls[0]
    assert (method, url, body) == ("DELETE", f"{SUPABASE_URL}/rest/v1/job_requests?id=eq.3", None)
    assert headers["Prefer"] == "return=representation"
