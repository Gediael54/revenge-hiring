"""Editing the technologies and areas: who may, what is refused, what a draft would change, and the save."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.modules.rules import CATALOG_TABLES, vocabulary
from app.modules.rules.catalog_editing import EDITED_TABLES, catalog_draft, catalog_rows, cleaned
from app.modules.rules.catalog_routes import SAVED, STALE
from app.modules.rules.routes import ONLY_ADMINS
from tests.conftest import TokenFactory
from tests.fake_postgrest import FakePostgrest

SEED = json.loads((Path(__file__).parent / "fixtures" / "catalog_rows.json").read_text(encoding="utf-8"))
PATH = "/rules/catalog"


def area(area_id: str, position: int, label: str, group: str) -> dict[str, Any]:
    return {
        "id": area_id,
        "position": position,
        "label": label,
        "description": "",
        "track_group": group,
        "resume_label_pt": label,
        "resume_label_en": label,
    }


def small() -> dict[str, list[dict[str, Any]]]:
    """Two areas and a handful of technologies."""
    groups = [("Backend", False), ("Data", False), ("Misto", True)]
    group_rows: list[dict[str, Any]] = [
        {"name": n, "position": p, "is_fallback": f, "resume_label_pt": n, "resume_label_en": n}
        for p, (n, f) in enumerate(groups, 1)
    ]
    areas = [area("data", 2, "Dados", "Data"), area("back", 1, "Back", "Backend")]
    return {
        "catalog_track_groups": group_rows,
        "catalog_areas": areas,
        "catalog_area_titles": [
            {"area_id": "back", "position": 1, "title": "Backend Developer"},
            {"area_id": "data", "position": 1, "title": "Data Engineer"},
        ],
        "catalog_area_keywords": [
            {"area_id": "back", "position": 2, "keyword": "Java"},
            {"area_id": "back", "position": 1, "keyword": "Go"},
            {"area_id": "data", "position": 1, "keyword": "Airflow"},
        ],
        "catalog_area_search_terms": [{"area_id": "data", "position": 1, "term": "data engineer"}],
        "technology_synonyms": [
            {"canonical": "go", "position": 1, "form": "go"},
            {"canonical": "go", "position": 2, "form": "golang"},
        ],
        "technology_implications": [{"skill": "airflow", "implied": "python"}],
        "technology_case_sensitive": [{"term": "go"}],
    }


@pytest.fixture
def db_tables() -> dict[str, list[dict[str, Any]]]:
    jobs: list[dict[str, Any]] = [
        {"id": 1, "titulo": "Backend Developer", "empresa": "A", "requisitos": "Go, k8s"},
        {"id": 2, "titulo": "Platform Engineer", "empresa": None, "requisitos": None},
        {"id": 3, "titulo": None, "empresa": "C", "requisitos": "Golang e Airflow"},
        {"id": 4, "titulo": "Data Engineer", "empresa": "D", "requisitos": "ready to go"},
    ]
    tracks: list[dict[str, Any]] = [
        {"id": "t_back", "label": "Backend", "catalog_area": "back"},
        {"id": "t_other", "label": "Outras", "catalog_area": None},
    ]
    return {**small(), "tracks": tracks, "vagas": jobs}


@pytest.fixture
def admin(api: TestClient, make_token: TokenFactory) -> TestClient:
    api.headers["Authorization"] = f"Bearer {make_token(app_metadata={'role': 'admin'})}"
    return api


def stored(admin: TestClient) -> dict[str, Any]:
    body: dict[str, Any] = admin.get(PATH).json()
    return body


def test_only_administrators_get_in(api: TestClient, make_token: TokenFactory, wire: FakePostgrest) -> None:
    api.headers["Authorization"] = f"Bearer {make_token()}"
    for method, path in (("GET", ""), ("PUT", ""), ("POST", "/check")):
        r = api.request(method, f"{PATH}{path}", json={})
        assert (r.status_code, r.json()["detail"]) == (403, ONLY_ADMINS)
    assert wire.calls == []


def test_the_catalog_comes_in_its_order(admin: TestClient) -> None:
    body = stored(admin)
    assert body["groups"] == ["Backend", "Data", "Misto"]
    draft = body["draft"]
    assert [(a["id"], a["keywords"]) for a in draft["areas"]] == [
        ("back", ["Go", "Java"]),
        ("data", ["Airflow"]),
    ]
    assert draft["synonyms"] == [["go", "golang"]]
    assert draft["implications"] == [{"skill": "airflow", "implied": ["python"]}]
    assert draft["case_sensitive"] == ["go"]


def test_the_real_catalog_goes_through_unchanged() -> None:
    draft = catalog_draft(SEED)
    assert cleaned(draft) == draft
    rows = catalog_rows(draft)
    assert set(rows) == set(EDITED_TABLES) == set(CATALOG_TABLES) - {"catalog_track_groups"}
    for table, found in rows.items():
        assert sorted(found, key=str) == sorted(({k: r[k] for k in found[0]} for r in SEED[table]), key=str)


def test_the_check_says_what_changes_and_saves_nothing(admin: TestClient, wire: FakePostgrest) -> None:
    installed = vocabulary()
    draft = stored(admin)["draft"]
    back, data = draft["areas"]
    back["titles"].append("Platform Engineer")
    back["keywords"].append("Kubernetes")
    data["keywords"] = []
    draft["implications"] = []
    draft["synonyms"].append(["Kubernetes", "K8s"])
    same = {"before": "nenhuma", "after": "nenhuma", "gained": [], "lost": []}
    assert admin.post(f"{PATH}/check", json={"draft": draft}).json() == {
        "compared": 4,
        "changed": 3,
        "changes": [
            {**same, "title": "", "company": "C", "lost": ["Airflow"]},
            {**same, "title": "Platform Engineer", "company": "", "after": "Back"},
            {
                "title": "Backend Developer",
                "company": "A",
                "before": "Back",
                "after": "Back",
                "gained": ["Kubernetes"],
                "lost": [],
            },
        ],
    }
    assert {method for method, _ in wire.calls} == {"GET"}
    assert vocabulary() is installed  # a draft never becomes the vocabulary of the process

    draft = stored(admin)["draft"]
    draft["case_sensitive"] = []
    changes = admin.post(f"{PATH}/check", json={"draft": draft}).json()["changes"]
    assert [(c["title"], c["gained"]) for c in changes] == [("Data Engineer", ["Go"])]


def test_saving_replaces_the_catalog_at_once(admin: TestClient, wire: FakePostgrest) -> None:
    body = stored(admin)
    draft = body["draft"]
    draft["areas"][0]["keywords"] = [" Go ", "", "Spring   Boot", "go"]
    draft["synonyms"] += [["Kubernetes", "K8s", "k8s"], ["", " "]]
    draft["implications"] += [
        {"skill": "K8s", "implied": ["Docker"]},
        {"skill": "kubernetes", "implied": ["docker"]},
    ]
    draft["case_sensitive"].append("Éxito")
    r = admin.put(PATH, json={"version": body["version"], "draft": draft})
    # the fake function changes no table: what comes back is what is stored
    assert r.json() == {"message": SAVED, "version": body["version"], "draft": stored(admin)["draft"]}
    assert [c for c in wire.calls if c[0] != "GET"] == [("POST", "save_catalog")]
    sent = wire.tables["save_catalog"][0]["draft"]
    assert [k["keyword"] for k in sent["catalog_area_keywords"] if k["area_id"] == "back"] == [
        "Go",
        "Spring Boot",
    ]
    assert [(a["id"], a["position"]) for a in sent["catalog_areas"]] == [("back", 1), ("data", 2)]
    assert [s["form"] for s in sent["technology_synonyms"]] == ["go", "golang", "kubernetes", "k8s"]
    assert sent["technology_implications"] == [
        {"skill": "airflow", "implied": "python"},
        {"skill": "kubernetes", "implied": "docker"},
    ]
    assert sent["technology_case_sensitive"] == [{"term": "go"}, {"term": "exito"}]


def test_a_draft_over_an_older_catalog_is_refused(admin: TestClient, wire: FakePostgrest) -> None:
    body = stored(admin)
    wire.tables["catalog_areas"][0]["id"] = "renamed"
    r = admin.put(PATH, json=body)
    assert (r.status_code, r.json()["detail"]) == (409, STALE)


BACK = {**area("back", 1, "Back", "Backend")}


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"areas": []}, "pelo menos uma área"),
        ({"areas": [{**BACK, "label": " "}]}, "Toda área precisa de um nome"),
        ({"areas": [{**BACK, "resume_label_en": ""}]}, "em português e em inglês"),
        ({"areas": [BACK, {**BACK, "id": "b", "label": "BACK"}]}, "duas áreas com o mesmo nome"),
        ({"areas": [BACK, {**BACK, "label": "B"}]}, "duas áreas com o mesmo nome"),
        ({"areas": [BACK, {**BACK, "id": "B 1", "label": "B"}]}, "código inválido"),
        ({"areas": [{**BACK, "track_group": "gone"}]}, "grupo que não existe"),
        ({"areas": [{**BACK, "id": "b"}]}, 'A área "Back" não pode ser removida: "Backend"'),
        ({"areas": [{**BACK, "titles": ["x" * 121]}]}, "longo demais"),
        ({"synonyms": [["Go"]]}, '"go" está sem outro nome'),
        ({"synonyms": [["go", "golang"], ["g", "Golang"]]}, '"golang" está em duas linhas'),
        ({"implications": [{"skill": "dbt", "implied": [" "]}]}, 'Falta um dos lados em "dbt"'),
        ({"implications": [{"skill": "", "implied": ["sql"]}]}, 'Falta um dos lados em "sql"'),
        ({"implications": [{"skill": "golang", "implied": ["go"]}]}, '"go" conta como ela mesma'),
    ],
)
def test_what_is_wrong_is_said_and_not_saved(
    admin: TestClient, wire: FakePostgrest, change: dict[str, Any], message: str
) -> None:
    body = stored(admin)
    body["draft"].update(change)
    for r in (admin.put(PATH, json=body), admin.post(f"{PATH}/check", json=body)):
        assert r.status_code == 422
        assert message in r.json()["detail"]
    assert "save_catalog" not in wire.tables
