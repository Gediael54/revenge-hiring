"""career_page_signs: signed-in users read it (the API adds career sites as them), nobody else does. Runs against
the local Supabase or in CI; skipped without its keys."""
from __future__ import annotations

import pytest
import requests

from test_track_rules import ANON, SECRET, SERVICE, URL, user_token

pytestmark = pytest.mark.skipif(not (URL and ANON and SERVICE and SECRET), reason="needs the local Supabase")


def _call(method: str, token: str, **kwargs) -> requests.Response:
    headers = {"apikey": ANON, "Authorization": f"Bearer {token}"}
    return requests.request(method, f"{URL}/rest/v1/career_page_signs", headers=headers, timeout=30, **kwargs)


def test_signed_in_users_read_and_cannot_write():
    token = user_token()
    assert "vagas?" in [r["pattern"] for r in _call("GET", token).json()]
    assert _call("POST", token, json={"pattern": "x"}).status_code in (401, 403)


def test_anonymous_reads_nothing():
    r = _call("GET", ANON)
    assert r.status_code in (401, 403) or r.json() == []
