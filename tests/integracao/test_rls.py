"""Permissões do banco (RLS e privilégios por coluna) contra um Supabase de verdade.

Roda com o Supabase local (npx supabase start) ou no CI. Variáveis: SUPABASE_URL, SUPABASE_ANON_KEY,
SUPABASE_JWT_SECRET e DB_URL (para semear com psql). Sem elas, os testes são pulados.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

import pytest
import requests

URL = os.environ.get("SUPABASE_URL", "")
ANON = os.environ.get("SUPABASE_ANON_KEY", "")
SEGREDO = os.environ.get("SUPABASE_JWT_SECRET", "")
DB_URL = os.environ.get("DB_URL", "")

# Sem psql na máquina, dá para semear pelo contêiner do banco: DB_CONTAINER=supabase_db_<projeto>
CONTAINER = os.environ.get("DB_CONTAINER", "")

pytestmark = pytest.mark.skipif(
    not (URL and ANON and SEGREDO and ((DB_URL and shutil.which("psql")) or CONTAINER)),
    reason="precisa do Supabase local e do psql (ou DB_CONTAINER)",
)

DONO = "11111111-1111-1111-1111-111111111111"   # e2e@teste.local, perfil aaaa…
OUTRO = "22222222-2222-2222-2222-222222222222"  # outro@teste.local, perfil bbbb…
PERFIL_DONO = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
PERFIL_OUTRO = "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"


def _b64(dados: bytes) -> str:
    return base64.urlsafe_b64encode(dados).rstrip(b"=").decode()


def token(usuario: str) -> str:
    cab = _b64(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    corpo = _b64(json.dumps({"sub": usuario, "role": "authenticated", "aud": "authenticated",
                             "exp": int(time.time()) + 600}).encode())
    assinatura = hmac.new(SEGREDO.encode(), f"{cab}.{corpo}".encode(), hashlib.sha256).digest()
    return f"{cab}.{corpo}.{_b64(assinatura)}"


class Cliente:
    def __init__(self, usuario: str | None):
        self.h = {"apikey": ANON, "Authorization": f"Bearer {token(usuario) if usuario else ANON}"}

    def get(self, tabela, **params):
        return requests.get(f"{URL}/rest/v1/{tabela}", headers=self.h, params=params, timeout=30)

    def patch(self, tabela, filtro, corpo):
        return requests.patch(f"{URL}/rest/v1/{tabela}", headers={**self.h, "Prefer": "return=representation"},
                              params=filtro, json=corpo, timeout=30)

    def post(self, tabela, corpo):
        return requests.post(f"{URL}/rest/v1/{tabela}", headers={**self.h, "Prefer": "return=representation"},
                             json=corpo, timeout=30)

    def delete(self, tabela, filtro):
        return requests.delete(f"{URL}/rest/v1/{tabela}", headers={**self.h, "Prefer": "return=representation"},
                               params=filtro, timeout=30)


def psql(sql: bytes, check: bool = True) -> subprocess.CompletedProcess:
    """Runs SQL as the database owner (in the container when DB_CONTAINER is set); -At prints bare rows."""
    if CONTAINER:
        cmd = ["docker", "exec", "-i", CONTAINER, "psql", "-U", "postgres", "-q", "-At", "-v", "ON_ERROR_STOP=1"]
    else:
        cmd = ["psql", DB_URL, "-q", "-At", "-v", "ON_ERROR_STOP=1"]
    return subprocess.run(cmd, input=sql, check=check, capture_output=True)


@pytest.fixture(autouse=True)
def semear():
    psql((Path(__file__).resolve().parents[2] / "web" / "e2e" / "semear.sql").read_bytes())


def test_cada_um_ve_so_os_proprios_perfis_e_vagas():
    dono, outro = Cliente(DONO), Cliente(OUTRO)
    assert [p["id"] for p in dono.get("profiles", select="id").json()] == [PERFIL_DONO]
    assert [p["id"] for p in outro.get("profiles", select="id").json()] == [PERFIL_OUTRO]
    titulos_dono = {v["titulo"] for v in dono.get("vagas", select="titulo").json()}
    assert "Vaga do Outro" not in titulos_dono and "Engenheiro de Dados Pleno" in titulos_dono
    assert outro.get("vagas", select="titulo", perfil_id=f"eq.{PERFIL_DONO}").json() == []


def test_anonimo_nao_le_nada():
    anon = Cliente(None)
    for tabela in ("profiles", "vagas", "job_requests", "robot_runs", "career_sites"):
        r = anon.get(tabela)
        assert r.status_code in (401, 403) or r.json() == [], tabela


def test_dono_muda_status_mas_nao_o_conteudo_da_vaga():
    dono = Cliente(DONO)
    r = dono.patch("vagas", {"url": "eq.https://exemplo.com/1"}, {"status": "Candidatei", "notas": "liguei"})
    assert r.status_code == 200 and r.json()[0]["status"] == "Candidatei"
    r = dono.patch("vagas", {"url": "eq.https://exemplo.com/1"}, {"titulo": "Diretor"})
    assert r.status_code in (401, 403)  # sem privilégio na coluna
    r = dono.patch("vagas", {"url": "eq.https://exemplo.com/1"}, {"status": "Inventado"})
    assert r.status_code == 400  # check constraint


def test_nao_altera_vaga_de_outro_perfil():
    r = Cliente(DONO).patch("vagas", {"url": "eq.https://exemplo.com/3"}, {"status": "Descartada"})
    assert r.status_code == 200 and r.json() == []  # RLS: nenhuma linha visível para alterar


def test_usuario_nao_cria_vaga():
    r = Cliente(DONO).post("vagas", {"perfil_id": PERFIL_DONO, "chave_url": "x", "url": "https://x"})
    assert r.status_code in (401, 403)


def test_perfil_nao_pode_ser_passado_para_outro_dono():
    r = Cliente(DONO).patch("profiles", {"id": f"eq.{PERFIL_DONO}"}, {"name": "Novo nome"})
    assert r.status_code == 200 and r.json()[0]["name"] == "Novo nome"
    r = Cliente(DONO).patch("profiles", {"id": f"eq.{PERFIL_DONO}"}, {"owner_id": OUTRO})
    assert r.status_code in (400, 401, 403)


def test_signed_in_person_neither_creates_nor_deletes_a_profile():
    dono = Cliente(DONO)
    assert dono.post("profiles", {"owner_id": DONO, "name": "Segundo"}).status_code in (401, 403)
    assert dono.delete("profiles", {"id": f"eq.{PERFIL_DONO}"}).status_code in (401, 403)
    assert [p["id"] for p in dono.get("profiles", select="id").json()] == [PERFIL_DONO]


def test_the_database_refuses_a_second_profile_for_an_account():
    r = psql(f"insert into public.profiles (owner_id, name) values ('{DONO}', 'Segundo');".encode(), check=False)
    assert r.returncode != 0 and b"profiles_owner_id_key" in r.stderr


NOVA = "33333333-3333-3333-3333-333333333333"


@pytest.mark.parametrize("meta, nome", [('{"full_name": "Ana Souza"}', "Ana Souza"), ("{}", "nova.conta")])
def test_a_new_account_gets_its_only_profile_paused(meta, nome):
    try:
        psql(f"""insert into auth.users (instance_id, id, aud, role, email, raw_user_meta_data)
                 values ('00000000-0000-0000-0000-000000000000', '{NOVA}', 'authenticated', 'authenticated',
                         'nova.conta@teste.local', '{meta}');""".encode())
        profiles = psql(f"select count(*), min(name), bool_or(active) from public.profiles where owner_id = '{NOVA}';".encode())
        assert profiles.stdout.decode().strip() == f"1|{nome}|f"
        assert [p["name"] for p in Cliente(NOVA).get("profiles", select="name").json()] == [nome]
    finally:
        psql(f"delete from auth.users where id = '{NOVA}';".encode())


def test_pedido_so_no_proprio_perfil():
    dono = Cliente(DONO)
    assert dono.post("job_requests", {"profile_id": PERFIL_DONO, "url": "https://exemplo.com/v"}).status_code == 201
    assert dono.post("job_requests", {"profile_id": PERFIL_OUTRO, "url": "https://exemplo.com/v"}).status_code in (401, 403)
    # o usuário não marca pedido como processado: isso é do robô
    r = dono.post("job_requests", {"profile_id": PERFIL_DONO, "url": "https://exemplo.com/w", "status": "Processado"})
    assert r.status_code in (401, 403)


def test_site_de_carreira_compartilhado_mas_so_o_autor_apaga():
    dono, outro = Cliente(DONO), Cliente(OUTRO)
    r = dono.post("career_sites", {"company": "Empresa Teste", "url": "https://exemplo.com/rls-carreiras"})
    assert r.status_code == 201
    site = r.json()[0]["id"]
    assert any(s["id"] == site for s in outro.get("career_sites").json())
    assert outro.delete("career_sites", {"id": f"eq.{site}"}).json() == []
    assert dono.delete("career_sites", {"id": f"eq.{site}"}).json()[0]["id"] == site


def test_minha_base_so_no_proprio_perfil():
    dono, outro = Cliente(DONO), Cliente(OUTRO)
    r = dono.post("profile_entries", {"profile_id": PERFIL_DONO, "text": "Reduzi 400 ms por requisição."})
    assert r.status_code == 201
    assert dono.post("profile_entries", {"profile_id": PERFIL_OUTRO, "text": "invasão"}).status_code in (401, 403)
    assert outro.get("profile_entries", select="text", profile_id=f"eq.{PERFIL_DONO}").json() == []
    assert Cliente(None).get("profile_entries", select="text").status_code in (401, 403) or Cliente(None).get("profile_entries", select="text").json() == []
    # the text is kept as written: there is no update
    assert dono.patch("profile_entries", {"profile_id": f"eq.{PERFIL_DONO}"}, {"text": "outro"}).status_code in (401, 403)


def test_profile_translations_are_read_and_corrected_only_by_the_owner():
    line = "Reduzi a carga"
    psql(f"""insert into public.profile_translations (perfil_id, language, source, text)
             values ('{PERFIL_DONO}', 'en', '{line}', 'Reduced the load')""".encode())
    mine = Cliente(DONO).get("profile_translations", select="source,text,source_hash").json()
    assert mine == [{"source": line, "text": "Reduced the load", "source_hash": hashlib.md5(line.encode()).hexdigest()}]
    assert Cliente(OUTRO).get("profile_translations", select="text").json() == []
    assert Cliente(None).get("profile_translations").status_code in (401, 403)
    mine_only = {"perfil_id": f"eq.{PERFIL_DONO}"}
    assert Cliente(OUTRO).patch("profile_translations", mine_only, {"text": "z"}).json() == []
    fixed = Cliente(DONO).patch("profile_translations", mine_only, {"text": "Cut the load", "edited": True})
    assert [(r["text"], r["edited"]) for r in fixed.json()] == [("Cut the load", True)]
    assert Cliente(DONO).patch("profile_translations", mine_only, {"source": "z"}).status_code in (401, 403)
    row = {"perfil_id": PERFIL_DONO, "language": "en", "source": "x", "text": "y"}
    assert Cliente(OUTRO).post("profile_translations", row).status_code in (401, 403)
    assert Cliente(DONO).post("profile_translations", row).status_code == 201


@pytest.mark.parametrize(("table", "old_row", "new_name", "column", "value"), [
    ("sites_carreira", {"empresa": "Empresa Teste", "url": "https://exemplo.com/old-name"}, "career_sites", "company",
     "Empresa Teste"),
    ("pedidos", {"perfil_id": PERFIL_DONO, "titulo": "Old name", "url": "https://exemplo.com/old"}, "job_requests",
     "title", "Old name"),
    ("entradas_perfil", {"perfil_id": PERFIL_DONO, "texto": "Old name"}, "profile_entries", "text", "Old name"),
])
def test_the_old_name_of_a_renamed_table_still_answers_with_the_same_rules(table, old_row, new_name, column, value):
    """Until the last migration of step 11 drops them, views keep the old names working."""
    owner, other = Cliente(DONO), Cliente(OUTRO)
    r = owner.post(table, old_row)
    assert r.status_code == 201, r.text
    row = {"id": f"eq.{r.json()[0]['id']}"}
    assert owner.get(new_name, **row).json()[0][column] == value
    assert other.delete(table, row).json() == []
    assert Cliente(None).get(table).status_code in (401, 403)
    assert len(owner.delete(table, row).json()) == 1
    assert owner.get(new_name, **row).json() == []


def test_the_old_name_of_the_runs_is_read_only():
    owner = Cliente(DONO)
    assert owner.get("execucoes", select="iniciada_em,novas,descartadas,falhas").status_code == 200
    assert owner.post("execucoes", {"perfil_id": PERFIL_DONO}).status_code in (401, 403)
