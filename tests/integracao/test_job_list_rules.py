"""The job list's labels (job_label_rules, salary_bands, job_list_settings) in the database: exactly what the
migration seeds (the API's tests run on that seed), readable by signed-in users only. Runs against the local
Supabase or in CI; skipped without its keys."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
import requests

from test_track_rules import ANON, SECRET, SERVICE, URL, user_token

# the API's own copy of the seed (api/tests/listing_seed.py); "tests" is also this suite's folder, so by path
_SPEC = importlib.util.spec_from_file_location("listing_seed", Path(__file__).parents[2] / "api" / "tests" / "listing_seed.py")
_SEED = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_SEED)
seeded_listing_rows, seeded_search_words = _SEED.seeded_listing_rows, _SEED.seeded_search_words

pytestmark = pytest.mark.skipif(not (URL and ANON and SERVICE and SECRET), reason="needs the local Supabase")
ORDER = {"job_label_rules": "facet,position", "salary_bands": "position", "job_list_settings": "key", "search_words": "word"}


def _get(table: str, token: str) -> requests.Response:
    headers = {"apikey": ANON, "Authorization": f"Bearer {token}"}
    return requests.get(f"{URL}/rest/v1/{table}?select=*&order={ORDER[table]}", headers=headers, timeout=30)


def test_the_tables_hold_the_seed():
    seed = {**seeded_listing_rows(), "search_words": seeded_search_words()}
    token = user_token()
    for table, order in ORDER.items():
        keys = order.split(",")
        expected = sorted(seed[table], key=lambda r: [r[k] for k in keys])
        got = _get(table, token).json()
        if table == "salary_bands":
            got = [{**b, "max_monthly": None if b["max_monthly"] is None else int(b["max_monthly"])} for b in got]
        assert got == expected, table


def test_anonymous_reads_nothing():
    for table in ORDER:
        r = _get(table, ANON)
        assert r.status_code in (401, 403) or r.json() == [], table
