"""The real track rules, read from the database the way the robot reads them (RobotStore.track_rules).

Runs against the local Supabase (npx supabase start) or in CI. Needs SUPABASE_URL, SUPABASE_ANON_KEY,
SUPABASE_SERVICE_ROLE_KEY and SUPABASE_JWT_SECRET; skipped without them. The title cases are the same as
web/tests/tracks.test.ts, so the robot and the site agree on the same rows.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time

import pytest
import requests

from app.robot.store import RobotStore
from app.modules.rules import Catalog, TrackRules, job_track, job_tracks, near, profile_tracks, serves, title_track

URL = os.environ.get("SUPABASE_URL", "")
ANON = os.environ.get("SUPABASE_ANON_KEY", "")
SERVICE = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
SECRET = os.environ.get("SUPABASE_JWT_SECRET", "")
USER = "11111111-1111-1111-1111-111111111111"
TABLES = ("tracks", "track_rules", "track_neighbors", "track_promotions", "track_settings")

pytestmark = pytest.mark.skipif(not (URL and ANON and SERVICE and SECRET), reason="needs the local Supabase")


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def user_token() -> str:
    head = _b64(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    body = _b64(json.dumps({"sub": USER, "role": "authenticated", "aud": "authenticated",
                            "exp": int(time.time()) + 600}).encode())
    signature = hmac.new(SECRET.encode(), f"{head}.{body}".encode(), hashlib.sha256).digest()
    return f"{head}.{body}.{_b64(signature)}"


@pytest.fixture(scope="module")
def catalog() -> Catalog:
    return RobotStore(URL, SERVICE).catalog()


@pytest.fixture(scope="module")
def rules() -> TrackRules:
    return RobotStore(URL, SERVICE).track_rules()


@pytest.mark.parametrize("title,track", [
    ("Desenvolvedor Fullstack Java/Angular Senior", "Full Stack"),
    ("Desenvolvedor Java Angular Pleno", "Full Stack"),
    ("React Front-End Developer", "Front-end"),
    ("Desenvolvedor Front-end React Native Sr", "Mobile"),
    ("SDET (Software Development Engineer in Test)", "QA e Testes"),
    ("Analista de Segurança da Informação", "Segurança"),
    ("Consultor Salesforce Marketing Cloud", "Outras áreas"),
    ("Desenvolvedor ServiceNow Sênior", "ERP e Plataformas (SAP, ServiceNow…)"),
    ("AI Marketing Specialist", "Outras áreas"),
    ("Analista Financeiro - Power BI", "Outras áreas"),       # finance; Power BI alone is not a tech role
    ("Data Center Engineer", "DevOps, SRE e Cloud"),
    ("Engenheiro de Pré-Vendas", "Outras áreas"),
    ("Analytics Engineer Sênior", "Analytics Engineering"),
    ("Cientista de Dados Pleno", "Ciência de Dados e ML"),
    ("Engenheiro(a) de Dados AWS – Sênior", "Engenharia de Dados"),
    ("AI Engineer - Generative AI and Agents", "IA e Agentes"),
    ("Analista de Dados Júnior", "Análise de Dados e BI"),
    ("SRE / Infra Engineer Sênior", "DevOps, SRE e Cloud"),
    ("Desenvolvedor(a) Java/.NET (foco em SRE)", "Backend"),
    ("Engenheiro(a) de Software — Sênior (IA - Produto)", "Backend"),
    ("Product Owner", "Produto e Agilidade"),
    ("UX Designer Pleno", "Design"),
    ("Analista de Suporte N2", "Suporte de TI"),
    ("Arquiteto(a) de Dados Sênior", "Engenharia de Dados"),     # 2026-12-21: architecture means data architecture
    ("Arquiteto de Soluções de Dados", "Engenharia de Dados"),
    ("Data & AI Architect", "Engenharia de Dados"),
    ("Pessoa Arquiteta de Software Java SR", "Arquitetura"),
    ("Pre-Sales Data and AI Architect", "Outras áreas"),
])
def test_title_track(rules, title, track):
    assert title_track(title, rules) == track


def test_a_title_no_rule_matches_has_no_title_track(rules):
    assert title_track("Gerente de Negócios PJ", rules) is None


def test_vague_title_takes_the_stack_area_then_generic_rules_then_fallback(rules, catalog):
    assert job_track("Especialista I", "Airflow, Spark, dbt e Databricks", catalog, rules) == "Engenharia de Dados"
    assert job_track("Especialista de Dados", "comunicação", catalog, rules) == "Análise de Dados e BI"
    assert job_track("Especialista II", "comunicação", catalog, rules) == "Outras áreas"
    assert job_track("Gerente de Negócios PJ", "", catalog, rules) == "Outras áreas"


def test_a_title_can_name_several_tracks(rules, catalog):
    assert job_tracks("Tech Lead | AI Security", "", catalog, rules) == {"Segurança", "IA e Agentes"}
    full = job_tracks("Senior Full-stack Engineer (Java/React)", "", catalog, rules)
    assert "Full Stack" in full and "Front-end" not in full


def test_profile_tracks_and_neighbors(rules):
    wanted = profile_tracks("Analista de Dados, Engenheiro de Dados; AI Engineer e funções correlatas", None, rules)
    assert wanted == {"Análise de Dados e BI", "Engenharia de Dados", "IA e Agentes"}
    assert profile_tracks("", ["analytics engineer"], rules) == {"Analytics Engineering"}
    assert serves({"Full Stack"}, {"Backend"}, rules)
    assert serves({"Analytics Engineering"}, {"Engenharia de Dados"}, rules)
    assert not serves({"Full Stack"}, {"Engenharia de Dados"}, rules)
    # an architect of software, security or cloud no longer serves a data profile (2026-12-21)
    assert not serves({"Arquitetura"}, {"Engenharia de Dados"}, rules)
    assert profile_tracks("Arquiteto de Dados", None, rules) == {"Engenharia de Dados"}


def test_related_tracks_are_near_but_do_not_serve(rules):
    """"Funções correlatas": an AI or data science job is near a data profile; it matches with fewer points."""
    data = {"Engenharia de Dados", "Análise de Dados e BI"}
    assert near({"IA e Agentes"}, data, rules) == data
    assert near({"Ciência de Dados e ML"}, {"Engenharia de Dados"}, rules) == {"Engenharia de Dados"}
    assert not serves({"IA e Agentes"}, data, rules)
    assert near({"Front-end"}, data, rules) == set()
    assert rules.related_penalty == 15
    assert not serves({"DevOps, SRE e Cloud"}, {"Backend"}, rules) and near({"DevOps, SRE e Cloud"}, {"Backend"}, rules) == set()


def test_a_platform_developer_is_platform_work_only(rules, catalog):
    assert job_tracks("Desenvolvedor/Desenvolvedora ServiceNow (ITOM)", "", catalog, rules) == {"ERP e Plataformas (SAP, ServiceNow…)"}


def test_the_seed_has_one_fallback_track_and_every_rule():
    rows = {t: requests.get(f"{URL}/rest/v1/{t}", headers={"apikey": SERVICE, "Authorization": f"Bearer {SERVICE}"},
                            timeout=30).json() for t in TABLES}
    assert sum(1 for t in rows["tracks"] if t["is_fallback"]) == 1
    assert len(rows["track_rules"]) >= 19


def test_signed_in_users_read_the_rules_and_anonymous_do_not():
    signed_in = {"apikey": ANON, "Authorization": f"Bearer {user_token()}"}
    anonymous = {"apikey": ANON, "Authorization": f"Bearer {ANON}"}
    for table in TABLES:
        assert requests.get(f"{URL}/rest/v1/{table}", headers=signed_in, timeout=30).json(), table
        r = requests.get(f"{URL}/rest/v1/{table}", headers=anonymous, timeout=30)
        assert r.status_code in (401, 403) or r.json() == [], table


def test_signed_in_users_cannot_change_the_rules():
    signed_in = {"apikey": ANON, "Authorization": f"Bearer {user_token()}", "Prefer": "return=representation"}
    r = requests.patch(f"{URL}/rest/v1/tracks", headers=signed_in, params={"id": "eq.backend"},
                       json={"label": "Hacked"}, timeout=30)
    assert r.json() == []  # only administrators write (test_track_rules_admin.py): the policy leaves no row to change
    stored = requests.get(f"{URL}/rest/v1/tracks", headers=signed_in, params={"id": "eq.backend"}, timeout=30).json()
    assert [t["label"] for t in stored] == ["Backend"]
    r = requests.post(f"{URL}/rest/v1/track_rules", headers=signed_in,
                      json={"track_id": "backend", "position": 1, "pattern": "x"}, timeout=30)
    assert r.status_code in (401, 403)
