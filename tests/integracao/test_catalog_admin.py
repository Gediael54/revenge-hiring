"""Only administrators change the technologies and areas, all at once (migration 20261228210000_catalog_admin.sql)."""
from __future__ import annotations

import json

import pytest
import requests

from test_rls import URL, Cliente, pytestmark  # noqa: F401
from test_track_rules_admin import ADMIN, DENIED, _client

TABLES = ("catalog_areas", "catalog_area_titles", "catalog_area_keywords", "catalog_area_search_terms",
          "technology_synonyms", "technology_implications", "technology_case_sensitive")


def _save(client: Cliente, draft: dict) -> requests.Response:
    return requests.post(f"{URL}/rest/v1/rpc/save_catalog", headers=client.h, json={"draft": draft}, timeout=30)


def _sorted(rows: list[dict]) -> list[dict]:
    return sorted(rows, key=lambda r: json.dumps(r, sort_keys=True))


def _stored(client: Cliente) -> dict:
    return {t: _sorted(client.get(t, select="*").json()) for t in TABLES}


@pytest.fixture
def admin():
    """An administrator; the catalog goes back to what it was after the test."""
    client = _client(**ADMIN)
    before = _stored(client)
    yield client
    assert _save(client, before).ok
    assert _stored(client) == before


def test_nobody_else_changes_the_catalog():
    client = _client()
    before = _stored(client)
    assert all(before.values())  # everyone reads it
    assert _save(client, before).status_code in DENIED
    assert client.post("technology_case_sensitive", {"term": "x"}).status_code in DENIED
    assert client.patch("catalog_areas", {"id": "eq.backend"}, {"label": "X"}).json() == []
    assert client.delete("technology_synonyms", {"canonical": "eq.go"}).json() == []
    assert _save(Cliente(None), before).status_code in DENIED
    assert _stored(client) == before


def test_an_administrator_saves_the_whole_catalog(admin):
    draft = _stored(admin)
    draft["catalog_areas"] = [a for a in draft["catalog_areas"] if a["id"] != "arquitetura"]
    draft["catalog_areas"].append({**draft["catalog_areas"][0], "id": "area_9", "position": 90, "label": "Jogos"})
    for table in TABLES[1:4]:
        draft[table] = [r for r in draft[table] if r["area_id"] != "arquitetura"]
    draft["catalog_area_keywords"].append({"area_id": "area_9", "position": 1, "keyword": "Unity"})
    draft["technology_synonyms"] += [{"canonical": "unity", "position": 1, "form": "unity"},
                                     {"canonical": "unity", "position": 2, "form": "unity3d"}]
    draft["technology_case_sensitive"] = [{"term": "go"}]
    r = _save(admin, draft)
    assert r.ok, r.text
    assert _stored(admin) == {t: _sorted(rows) for t, rows in draft.items()}


def test_a_catalog_that_breaks_halfway_changes_nothing(admin):
    before = _stored(admin)
    for change in ({"technology_case_sensitive": [{"term": "GO"}]}, {"catalog_areas": []},
                   {"catalog_area_titles": [{"area_id": "gone", "position": 1, "title": "x"}]}):
        assert not _save(admin, {**before, **change}).ok
        assert _stored(admin) == before
