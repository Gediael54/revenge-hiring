"""Editing the track rules: who may, what is refused, what a draft would change, and the save."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.modules.rules import Row
from app.modules.rules.editing import BY_THE_TEXT, draft_of, problem, version
from app.modules.rules.routes import ONLY_ADMINS, SAVED, STALE
from tests.conftest import TokenFactory
from tests.fake_postgrest import FakePostgrest

from .rules_samples import track_rows

JOBS: list[dict[str, Any]] = [
    {"id": 1, "titulo": "React Developer", "empresa": "A"},
    {"id": 2, "titulo": "Data Engineer", "empresa": "B"},
    {"id": 3, "titulo": "Gerente de Negócios", "empresa": None},
    {"id": 4, "titulo": None, "empresa": "D"},
]


@pytest.fixture
def db_tables() -> dict[str, list[dict[str, Any]]]:
    rows: dict[str, list[dict[str, Any]]] = {t: [{**r} for r in found] for t, found in track_rows().items()}
    return {**rows, "vagas": [{**j} for j in JOBS]}


@pytest.fixture
def admin(api: TestClient, make_token: TokenFactory) -> TestClient:
    api.headers["Authorization"] = f"Bearer {make_token(app_metadata={'role': 'admin'})}"
    return api


def stored(admin: TestClient) -> dict[str, Any]:
    body: dict[str, Any] = admin.get("/rules/tracks").json()
    return body


@pytest.mark.parametrize("metadata", [None, {}, {"role": "editor"}, "admin"])
def test_only_administrators_get_in(
    api: TestClient, make_token: TokenFactory, wire: FakePostgrest, metadata: object
) -> None:
    api.headers["Authorization"] = f"Bearer {make_token(app_metadata=metadata)}"
    for method, path in (("GET", ""), ("PUT", ""), ("POST", "/check")):
        r = api.request(method, f"/rules/tracks{path}", json={})
        assert (r.status_code, r.json()["detail"]) == (403, ONLY_ADMINS)
    assert wire.calls == []


def test_the_set_comes_in_the_order_the_rules_are_tried(admin: TestClient) -> None:
    draft = stored(admin)["draft"]
    assert [t["label"] for t in draft["tracks"]] == ["AI", "BI", "Back", "Data", "Front", "Full", "Other"]
    assert [t["id"] for t in draft["tracks"] if t["is_fallback"]] == ["other"]
    assert [r["track_id"] for r in draft["rules"]] == [
        "other",
        "full",
        "front",
        "data",
        "ai",
        "bi",
        "back",
        "bi",
    ]
    assert draft["related_penalty"] == 15


def test_a_set_without_settings() -> None:
    draft = draft_of({**track_rows(), "track_settings": []})
    assert (draft.tech_role_pattern, draft.related_penalty) == ("", 0)


def test_the_version_ignores_the_order_and_the_ids_of_the_rules() -> None:
    rows = track_rows()
    rules: list[Row] = [{**r, "id": n} for n, r in enumerate(reversed(rows["track_rules"]))]
    again = {**rows, "track_rules": rules}
    assert version(again) == version(rows)
    assert version({**rows, "tracks": rows["tracks"][1:]}) != version(rows)


def test_the_check_says_which_jobs_change_and_saves_nothing(admin: TestClient, wire: FakePostgrest) -> None:
    draft = stored(admin)["draft"]
    draft["rules"] = [r for r in draft["rules"] if r["track_id"] != "front"]
    draft["rules"].append({"track_id": "ai", "pattern": "negocios"})
    r = admin.post("/rules/tracks/check", json={"draft": draft, "title": " Engenheiro de Dados "})
    assert r.json() == {
        "compared": 4,
        "changed": 2,
        "changes": [
            {"title": "Gerente de Negócios", "company": "", "before": BY_THE_TEXT, "after": "AI"},
            {"title": "React Developer", "company": "A", "before": "Front", "after": "Back"},
        ],
        "title_track": "Data",
    }
    assert {method for method, _ in wire.calls} == {"GET"}
    untitled = admin.post("/rules/tracks/check", json={"draft": stored(admin)["draft"]}).json()
    assert (untitled["changed"], untitled["title_track"]) == (0, None)
    vague = {"draft": draft, "title": "Especialista"}
    assert admin.post("/rules/tracks/check", json=vague).json()["title_track"] == BY_THE_TEXT


def test_saving_replaces_the_set_at_once(admin: TestClient, wire: FakePostgrest) -> None:
    body = stored(admin)
    draft = body["draft"]
    draft["tracks"].append({"id": "track_8", "label": " Jogos "})
    draft["rules"].append({"track_id": "track_8", "pattern": "unity"})
    r = admin.put("/rules/tracks", json={"version": body["version"], "draft": draft})
    assert r.json() == {"message": SAVED, "version": body["version"]}  # the fake function changes no table
    assert [c for c in wire.calls if c[0] != "GET"] == [("POST", "save_track_rules")]
    sent = wire.tables["save_track_rules"][0]["draft"]
    # what the screen does not edit stays, and the generic rules are numbered last
    assert {
        "id": "data",
        "label": "Data",
        "catalog_area": "engenharia_de_dados",
        "is_fallback": False,
    } in sent["tracks"]
    assert sent["tracks"][-1] == {
        "id": "track_8",
        "label": "Jogos",
        "catalog_area": None,
        "is_fallback": False,
    }
    assert [(r["position"], r["track_id"], r["kind"]) for r in sent["rules"][-2:]] == [
        (80, "track_8", "title"),
        (90, "bi", "generic"),
    ]
    assert {"track_id": "full", "neighbor_id": "back", "closeness": "serves"} in sent["neighbors"]
    assert {"key": "related_penalty", "value": "15"} in sent["settings"]


def test_a_draft_over_an_older_set_is_refused(admin: TestClient, wire: FakePostgrest) -> None:
    body = stored(admin)
    wire.tables["tracks"][0]["label"] = "Changed meanwhile"
    r = admin.put("/rules/tracks", json=body)
    assert (r.status_code, r.json()["detail"]) == (409, STALE)


FRONT = {"track_id": "front", "pattern": "x"}


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"tracks": [{"id": "other", "label": " "}]}, "Toda área precisa de um nome."),
        (
            {"tracks": [{"id": "a", "label": "Data"}, {"id": "b", "label": "data "}]},
            "duas áreas com o mesmo nome",
        ),
        ({"tracks": [{"id": "a", "label": "A"}, {"id": "a", "label": "B"}]}, "duas áreas com o mesmo nome"),
        ({"tracks": [{"id": "A 1", "label": "A"}]}, "código inválido"),
        ({"tracks": [{"id": "a", "label": "A"}]}, 'A área "Other" recebe as vagas sem regra'),
        ({"rules": [{"track_id": "gone", "pattern": "x"}]}, "área que não existe mais"),
        ({"neighbors": [{"track_id": "ai", "neighbor_id": "ai"}]}, "ligação repetida"),
        ({"neighbors": [{"track_id": "ai", "neighbor_id": "bi"}] * 2}, "ligação repetida"),
        (
            {"promotions": [{"from_track_id": "ai", "to_track_id": "bi", "pattern": "x"}] * 2},
            "ligação repetida",
        ),
        ({"rules": [{**FRONT, "pattern": " "}]}, "A regra de Front está vazia."),
        ({"rules": [{**FRONT, "pattern": "React"}]}, "A regra de Front tem maiúscula ou acento"),
        ({"rules": [{**FRONT, "pattern": "seguran[çc]a"}]}, "A regra de Front tem maiúscula ou acento"),
        ({"rules": [{**FRONT, "pattern": "(react"}]}, "A regra de Front não é uma expressão válida."),
        ({"rules": [{**FRONT, "pattern": "react|"}]}, "A regra de Front combina com qualquer título."),
        (
            {"promotions": [{"from_track_id": "ai", "to_track_id": "bi", "pattern": ""}]},
            "A troca de AI para BI está vazia.",
        ),
        ({"tech_role_pattern": ""}, "A lista de cargos de tecnologia está vazia."),
    ],
)
def test_what_is_wrong_is_said_and_not_saved(
    admin: TestClient, wire: FakePostgrest, change: dict[str, Any], message: str
) -> None:
    body = stored(admin)
    body["draft"].update(change)
    for r in (admin.put("/rules/tracks", json=body), admin.post("/rules/tracks/check", json=body)):
        assert r.status_code == 422
        assert message in r.json()["detail"]
    assert "save_track_rules" not in wire.tables


def test_an_escape_with_a_capital_is_not_a_capital_letter() -> None:
    rows = track_rows()
    draft = draft_of(rows)
    draft.rules[0].pattern = r"\Bseo\b|\S+ manager"
    assert problem(draft, rows["tracks"]) is None
    assert problem(draft, []) is None  # a database without a fallback track yet
