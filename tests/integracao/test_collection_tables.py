"""The reliable collection tables (migration 20261217110000), used the way the robot uses them (app.modules.collection.daily).

Runs against the local Supabase or in CI; skipped without SUPABASE_URL, SUPABASE_ANON_KEY, SUPABASE_SERVICE_ROLE_KEY
and SUPABASE_JWT_SECRET.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import requests

from app.robot.store import RobotStore
from app.modules.collection.daily import Settings

URL = os.environ.get("SUPABASE_URL", "")
ANON = os.environ.get("SUPABASE_ANON_KEY", "")
SERVICE = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
SECRET = os.environ.get("SUPABASE_JWT_SECRET", "")

pytestmark = pytest.mark.skipif(not (URL and ANON and SERVICE and SECRET), reason="needs the local Supabase")


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _user_token() -> str:
    head = _b64(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    body = _b64(json.dumps({"sub": "11111111-1111-1111-1111-111111111111", "role": "authenticated",
                            "aud": "authenticated", "exp": int(time.time()) + 600}).encode())
    signature = hmac.new(SECRET.encode(), f"{head}.{body}".encode(), hashlib.sha256).digest()
    return f"{head}.{body}.{_b64(signature)}"


def _as_user(table: str) -> requests.Response:
    return requests.get(f"{URL}/rest/v1/{table}", params={"select": "*", "limit": 1},
                        headers={"apikey": ANON, "Authorization": f"Bearer {_user_token()}"}, timeout=30)


def _delete(table: str, params: dict) -> None:
    requests.delete(f"{URL}/rest/v1/{table}", params=params,
                    headers={"apikey": SERVICE, "Authorization": f"Bearer {SERVICE}"}, timeout=30).raise_for_status()


def test_the_seeded_settings_are_the_code_defaults():
    assert Settings.from_rows(RobotStore(URL, SERVICE).collection_settings()) == Settings()


def test_sightings_keep_the_first_time_a_job_was_seen():
    banco = RobotStore(URL, SERVICE)
    key = f"test.example/{uuid.uuid4()}"
    try:
        assert banco.record_sightings([{"chave_url": key, "source": "ibm", "backlog": False}]) == {key: False}
        assert banco.record_sightings([{"chave_url": key, "source": "ibm", "backlog": True}]) == {}  # first one stays
        recent = banco.recent_sightings(datetime.now(timezone.utc) - timedelta(minutes=5))
        assert key in recent
    finally:
        _delete("job_sightings", {"chave_url": f"eq.{key}"})


def test_source_runs_and_sample_checks_are_written_and_read_back():
    banco = RobotStore(URL, SERVICE)
    source = f"test-{uuid.uuid4()}"
    started = datetime.now(timezone.utc).isoformat()
    try:
        banco.record_source_runs([{"run_started_at": started, "source": source, "label": source, "found": 0,
                                   "error": None, "alert": f"{source}: 0 vagas sem erro"}])
        banco.record_sample_checks([{"checked_at": started, "site_url": source, "label": "", "sampled": 2,
                                     "found": 1, "missing": ["https://x/1"], "error": None}])
        rows = [r for r in banco.source_history(datetime.now(timezone.utc) - timedelta(minutes=5)) if r["source"] == source]
        assert rows and rows[0]["alert"] == f"{source}: 0 vagas sem erro"
    finally:
        _delete("source_runs", {"source": f"eq.{source}"})
        _delete("sample_checks", {"site_url": f"eq.{source}"})


def test_signed_in_users_read_runs_and_settings_but_not_sightings():
    assert _as_user("collection_settings").status_code == 200
    assert _as_user("source_runs").status_code == 200
    assert _as_user("sample_checks").status_code == 200
    assert _as_user("job_sightings").status_code in (401, 403)
