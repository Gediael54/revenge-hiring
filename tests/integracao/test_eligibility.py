"""Who may apply (affirmative groups, places), read from the database the way the robot reads them
(RobotStore.eligibility). Runs against the local Supabase or in CI; skipped without its keys."""
from __future__ import annotations

import pytest
import requests

from test_track_rules import ANON, SECRET, SERVICE, URL, user_token
from app.robot.store import RobotStore

pytestmark = pytest.mark.skipif(not (URL and ANON and SERVICE and SECRET), reason="needs the local Supabase")
TABLES = ("affirmative_groups", "match_settings")


@pytest.fixture(scope="module")
def rules():
    return RobotStore(URL, SERVICE).eligibility()


@pytest.mark.parametrize("title,groups", [
    ("Data Engineer - Vaga exclusiva para PCD", ["disability"]),
    ("Analytics Engineer - Vaga para mulheres", ["women"]),
    ("Engenharia de Software | Afirmativa para mulheres & pessoas pretas e pardas", ["women", "black_people"]),
    ("Pessoa Desenvolvedora Golang (PcD)", ["disability"]),
    ("CAS | Coordenação de Engenharia (Preferencialmente para mulheres)", []),  # only a preference
    ("Analista de Suporte Jr | TI | Ribeirão Preto", []),  # a place, not a group
    ("Desenvolvimento Back-End (Python) Pleno (Vaga afirmativa)", []),  # no group named
])
def test_the_seeded_groups(rules, title, groups):
    assert [g.id for g in rules.reserved_for(title)] == groups


@pytest.mark.parametrize("location,named", [
    ("São Paulo, SP", True), ("Sudeste,Brazil", True), ("Brasil (Remoto)", False), ("BR", False),
    ("Remoto - Brasil/América Latina", False), ("", False),
])
def test_a_location_names_a_place(rules, location, named):
    assert rules.names_a_place(location) is named


def test_signed_in_users_read_the_tables_and_anonymous_do_not():
    signed_in = {"apikey": ANON, "Authorization": f"Bearer {user_token()}"}
    anonymous = {"apikey": ANON, "Authorization": f"Bearer {ANON}"}
    for table in TABLES:
        assert requests.get(f"{URL}/rest/v1/{table}", headers=signed_in, timeout=30).json(), table
        r = requests.get(f"{URL}/rest/v1/{table}", headers=anonymous, timeout=30)
        assert r.status_code in (401, 403) or r.json() == [], table
    r = requests.post(f"{URL}/rest/v1/affirmative_groups", headers=signed_in,
                      json={"id": "x", "position": 999, "label": "x", "pattern": "x"}, timeout=30)
    assert r.status_code in (401, 403)
