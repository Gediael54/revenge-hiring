"""The catalog tables (areas, track groups, technology vocabulary), read the way the robot reads them
(RobotStore.catalog). The seed must equal the snapshot the unit tests install (api/tests/fixtures/catalog_rows.json),
so what they check is what runs.

Runs against the local Supabase (npx supabase start) or in CI; skipped without it (see test_track_rules.py).
"""
from __future__ import annotations

import json

import pytest
import requests

from app.modules.rules import CATALOG_TABLES
from conftest import CATALOG_ROWS
from test_track_rules import ANON, SECRET, SERVICE, URL, user_token
from app.robot.store import RobotStore

pytestmark = pytest.mark.skipif(not (URL and ANON and SERVICE and SECRET), reason="needs the local Supabase")

SERVICE_HEADERS = {"apikey": SERVICE, "Authorization": f"Bearer {SERVICE}"}


def _rows(table: str) -> list[dict]:
    r = requests.get(f"{URL}/rest/v1/{table}", headers=SERVICE_HEADERS, params={"select": "*"}, timeout=30)
    r.raise_for_status()
    return r.json()


def _canonical(rows: list[dict]) -> list[str]:
    return sorted(json.dumps(r, sort_keys=True, ensure_ascii=False) for r in rows)


@pytest.mark.parametrize("table", CATALOG_TABLES)
def test_the_seed_is_the_snapshot_the_unit_tests_use(table):
    snapshot = json.loads(CATALOG_ROWS.read_text(encoding="utf-8"))[table]
    assert _canonical(_rows(table)) == _canonical(snapshot), f"rebuild {CATALOG_ROWS.name} from {table}"


def test_every_area_has_titles_keywords_and_a_short_list_of_search_terms():
    catalog = RobotStore(URL, SERVICE).catalog()
    assert len(catalog.areas) == 8 and catalog.fallback_group == "Misto"
    for area in catalog.areas.values():
        assert area.titles and area.keywords, area.id
        assert 5 <= len(area.search_terms) <= 8, area.id  # each term costs requests in every source
        lowered = [t.casefold() for t in area.search_terms]
        assert len(set(lowered)) == len(lowered), area.id
        assert area.track_group in catalog.groups, area.id


def test_every_track_area_is_in_the_catalog():
    areas = {r["id"] for r in _rows("catalog_areas")}
    used = {r["catalog_area"] for r in _rows("tracks") if r["catalog_area"]}
    assert used <= areas


def test_signed_in_users_read_the_catalog_and_anonymous_do_not():
    signed_in = {"apikey": ANON, "Authorization": f"Bearer {user_token()}"}
    anonymous = {"apikey": ANON, "Authorization": f"Bearer {ANON}"}
    for table in CATALOG_TABLES:
        assert requests.get(f"{URL}/rest/v1/{table}", headers=signed_in, timeout=30).json(), table
        r = requests.get(f"{URL}/rest/v1/{table}", headers=anonymous, timeout=30)
        assert r.status_code in (401, 403) or r.json() == [], table


def test_signed_in_users_cannot_change_the_catalog():
    signed_in = {"apikey": ANON, "Authorization": f"Bearer {user_token()}", "Prefer": "return=representation"}
    r = requests.patch(f"{URL}/rest/v1/catalog_areas", headers=signed_in, params={"id": "eq.backend"},
                       json={"label": "Hacked"}, timeout=30)
    assert r.json() == []  # only administrators' rows pass the policy: no row changed
    assert not [a for a in _rows("catalog_areas") if a["label"] == "Hacked"]
    r = requests.patch(f"{URL}/rest/v1/catalog_track_groups", headers=signed_in, params={"name": "eq.Backend"},
                       json={"position": 50}, timeout=30)
    assert r.status_code in (401, 403)  # nobody edits the groups on the site
    r = requests.post(f"{URL}/rest/v1/technology_synonyms", headers=signed_in,
                      json={"canonical": "x", "position": 1, "form": "x"}, timeout=30)
    assert r.status_code in (401, 403)


def test_the_tables_reject_bad_rows():
    """Forms are stored as lowercase keys; one form belongs to one group, whose first form is its canonical key."""
    for table, row in [
        ("technology_synonyms", {"canonical": "airflow", "position": 99, "form": "Airflow"}),
        ("technology_synonyms", {"canonical": "outro", "position": 1, "form": "airflow"}),
        ("technology_synonyms", {"canonical": "novo", "position": 1, "form": "outro nome"}),
        ("technology_implications", {"skill": "rust", "implied": "rust"}),
        ("catalog_track_groups", {"name": "Outro", "position": 99, "is_fallback": True,
                                  "resume_label_pt": "x", "resume_label_en": "x"}),
    ]:
        r = requests.post(f"{URL}/rest/v1/{table}", headers=SERVICE_HEADERS, json=row, timeout=30)
        assert r.status_code in (400, 409), (table, row, r.text)
