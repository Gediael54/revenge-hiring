"""Only administrators change the track rules, all at once (migration 20261228190000_track_rules_admin.sql)."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time

import pytest
import requests

from test_rls import ANON, DONO, SEGREDO, URL, Cliente, pytestmark  # noqa: F401

TABLES = {"tracks": "id,label,catalog_area,is_fallback", "track_rules": "track_id,position,kind,exclusive,pattern",
          "track_neighbors": "track_id,neighbor_id,closeness", "track_promotions": "from_track_id,to_track_id,pattern",
          "track_settings": "key,value"}
DENIED = (401, 403)


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _client(**claims) -> Cliente:
    """A signed-in person whose token carries these claims."""
    head = _b64(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    body = _b64(json.dumps({"sub": DONO, "role": "authenticated", "aud": "authenticated",
                            "exp": int(time.time()) + 600, **claims}).encode())
    signature = hmac.new(SEGREDO.encode(), f"{head}.{body}".encode(), hashlib.sha256).digest()
    client = Cliente(None)
    client.h = {"apikey": ANON, "Authorization": f"Bearer {head}.{body}.{_b64(signature)}"}
    return client


ADMIN = {"app_metadata": {"role": "admin"}}


def _save(client: Cliente, draft: dict) -> requests.Response:
    return requests.post(f"{URL}/rest/v1/rpc/save_track_rules", headers=client.h, json={"draft": draft}, timeout=30)


def _stored(client: Cliente) -> dict:
    rows = {t: client.get(t, select=columns).json() for t, columns in TABLES.items()}
    return {t: sorted(found, key=lambda r: json.dumps(r, sort_keys=True)) for t, found in rows.items()}


def _draft(stored: dict) -> dict:
    return {t.removeprefix("track_"): [dict(r) for r in rows] for t, rows in stored.items()}


@pytest.fixture
def admin():
    """An administrator; the rules go back to what they were after the test."""
    client = _client(**ADMIN)
    before = _stored(client)
    yield client
    assert _save(client, _draft(before)).ok
    assert _stored(client) == before


@pytest.mark.parametrize("claims", [{}, {"app_metadata": {"role": "x"}}, {"user_metadata": {"role": "admin"}}])
def test_nobody_else_changes_a_rule(claims):
    client = _client(**claims)
    before = _stored(client)
    assert before["tracks"] and before["track_rules"]  # everyone reads them
    assert _save(client, _draft(before)).status_code in DENIED
    assert client.post("tracks", {"id": "x", "label": "X"}).status_code in DENIED
    assert client.patch("tracks", {"id": "eq.backend"}, {"label": "X"}).json() == []
    assert client.delete("track_rules", {"track_id": "eq.backend"}).json() == []
    assert _save(Cliente(None), _draft(before)).status_code in DENIED
    assert _stored(client) == before


def test_an_administrator_saves_the_whole_set(admin):
    draft = _draft(_stored(admin))
    by_id = {t["id"]: t for t in draft["tracks"]}
    by_id["backend"]["label"], by_id["mobile"]["label"] = by_id["mobile"]["label"], by_id["backend"]["label"]
    draft["tracks"].append({"id": "track_19", "label": "Jogos", "catalog_area": None, "is_fallback": False})
    draft["rules"].append({"track_id": "track_19", "position": 5, "kind": "title", "exclusive": False,
                           "pattern": r"\bunity\b"})
    draft["neighbors"] = [{"track_id": "track_19", "neighbor_id": "backend", "closeness": "related"}]
    next(s for s in draft["settings"] if s["key"] == "related_penalty")["value"] = "20"
    r = _save(admin, draft)
    assert r.ok, r.text
    assert _draft(_stored(admin)) == {t: sorted(rows, key=lambda x: json.dumps(x, sort_keys=True))
                                      for t, rows in draft.items()}


def test_a_set_that_breaks_halfway_changes_nothing(admin):
    before = _stored(admin)
    for change in ({"rules": [{"track_id": "gone", "position": 1, "kind": "title", "exclusive": False, "pattern": "x"}]},
                   {"tracks": [t for t in before["tracks"] if not t["is_fallback"]]}):
        assert not _save(admin, {**_draft(before), **change}).ok
        assert _stored(admin) == before
