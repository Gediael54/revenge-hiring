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


@pytest.fixture(autouse=True)
def semear():
    sql = Path(__file__).resolve().parents[2] / "web" / "e2e" / "semear.sql"
    if CONTAINER:
        cmd = ["docker", "exec", "-i", CONTAINER, "psql", "-U", "postgres", "-q", "-v", "ON_ERROR_STOP=1"]
    else:
        cmd = ["psql", DB_URL, "-q", "-v", "ON_ERROR_STOP=1"]
    subprocess.run(cmd, input=sql.read_bytes(), check=True, capture_output=True)


def test_cada_um_ve_so_os_proprios_perfis_e_vagas():
    dono, outro = Cliente(DONO), Cliente(OUTRO)
    assert [p["id"] for p in dono.get("perfis", select="id").json()] == [PERFIL_DONO]
    assert [p["id"] for p in outro.get("perfis", select="id").json()] == [PERFIL_OUTRO]
    titulos_dono = {v["titulo"] for v in dono.get("vagas", select="titulo").json()}
    assert "Vaga do Outro" not in titulos_dono and "Engenheiro de Dados Pleno" in titulos_dono
    assert outro.get("vagas", select="titulo", perfil_id=f"eq.{PERFIL_DONO}").json() == []


def test_anonimo_nao_le_nada():
    anon = Cliente(None)
    for tabela in ("perfis", "vagas", "pedidos", "execucoes", "sites_carreira"):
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
    r = Cliente(DONO).patch("perfis", {"id": f"eq.{PERFIL_DONO}"}, {"nome": "Novo nome"})
    assert r.status_code == 200 and r.json()[0]["nome"] == "Novo nome"
    r = Cliente(DONO).patch("perfis", {"id": f"eq.{PERFIL_DONO}"}, {"dono": OUTRO})
    assert r.status_code in (400, 401, 403)


def test_pedido_so_no_proprio_perfil():
    dono = Cliente(DONO)
    assert dono.post("pedidos", {"perfil_id": PERFIL_DONO, "url": "https://exemplo.com/v"}).status_code == 201
    assert dono.post("pedidos", {"perfil_id": PERFIL_OUTRO, "url": "https://exemplo.com/v"}).status_code in (401, 403)
    # o usuário não marca pedido como processado: isso é do robô
    r = dono.post("pedidos", {"perfil_id": PERFIL_DONO, "url": "https://exemplo.com/w", "status": "Processado"})
    assert r.status_code in (401, 403)


def test_site_de_carreira_compartilhado_mas_so_o_autor_apaga():
    dono, outro = Cliente(DONO), Cliente(OUTRO)
    r = dono.post("sites_carreira", {"empresa": "Empresa Teste", "url": "https://exemplo.com/rls-carreiras"})
    assert r.status_code == 201
    site = r.json()[0]["id"]
    assert any(s["id"] == site for s in outro.get("sites_carreira").json())
    assert outro.delete("sites_carreira", {"id": f"eq.{site}"}).json() == []
    assert dono.delete("sites_carreira", {"id": f"eq.{site}"}).json()[0]["id"] == site


def test_minha_base_so_no_proprio_perfil():
    dono, outro = Cliente(DONO), Cliente(OUTRO)
    r = dono.post("entradas_perfil", {"perfil_id": PERFIL_DONO, "texto": "Reduzi 400 ms por requisição."})
    assert r.status_code == 201
    assert dono.post("entradas_perfil", {"perfil_id": PERFIL_OUTRO, "texto": "invasão"}).status_code in (401, 403)
    assert outro.get("entradas_perfil", select="texto", perfil_id=f"eq.{PERFIL_DONO}").json() == []
    assert Cliente(None).get("entradas_perfil", select="texto").status_code in (401, 403) or Cliente(None).get("entradas_perfil", select="texto").json() == []
    # the text is kept as written: there is no update
    assert dono.patch("entradas_perfil", {"perfil_id": f"eq.{PERFIL_DONO}"}, {"texto": "outro"}).status_code in (401, 403)
