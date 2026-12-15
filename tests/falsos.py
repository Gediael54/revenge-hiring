"""Dublês usados pelos testes de unidade: nada aqui fala com rede, banco ou com o `claude`.

Fica fora do conftest.py de propósito: assim a trava de rede não vale para tests/integracao.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
import requests

from vagas.modelos import PORTAL_DIRETO, Vaga


class Resposta:
    """Imita o pedaço de requests.Response que o código usa."""

    def __init__(self, dados=None, status_code: int = 200, text: str = ""):
        self._dados = dados
        self.status_code = status_code
        self.text = text

    def json(self):
        return self._dados

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")


@pytest.fixture
def bloquear_rede(monkeypatch):
    """Qualquer tentativa de sair para a rede ou chamar um processo derruba o teste."""

    def proibido(*a, **kw):
        raise AssertionError(f"teste tentou sair do processo: {a[:2]!r}")

    monkeypatch.setattr(requests.Session, "request", proibido)
    monkeypatch.setattr(subprocess, "run", proibido)


def falso_get_json(respostas: dict, chamadas: list | None = None):
    """get_json que devolve respostas[url] (ou chama respostas(url, kw) se for função) e anota as chamadas."""

    def _get_json(url, **kw):
        if chamadas is not None:
            chamadas.append((url, kw))
        if callable(respostas):
            return respostas(url, kw)
        return respostas.get(url)

    return _get_json


def vaga(titulo="Engenheiro de Dados", empresa="X", url="https://x.example/1", fonte="Greenhouse (x)", **kw) -> Vaga:
    kw.setdefault("localizacao", "Brazil")
    return Vaga(fonte, kw.pop("tipo_fonte", PORTAL_DIRETO), titulo, empresa, url, **kw)


ESTRUTURADO = Path(__file__).parent / "fixtures" / "engines" / "perfil_estruturado.json"
PREF_ENGINES = {
    "cargos": "Engenheiro de Dados, AI Engineer, Desenvolvedor Python backend",
    "nao_quero": "front-end, mobile, QA, Analista de Dados/BI focado em dashboards e Power BI",
    "modalidades": ["Remoto"],
    "salario_minimo": 8000,
}


def perfil_estruturado() -> dict:
    """Structured "Meu Perfil" used by the engine tests (a fresh copy each time)."""
    return json.loads(ESTRUTURADO.read_text(encoding="utf-8"))


def perfil_engines(structured="padrao", texto="perfil em texto", **pref):
    """Perfil with the structured profile and lenient filters, for the engine tests."""
    from vagas.filtros import Filtro
    from vagas.perfis import Perfil

    return Perfil("p1", "Maria", texto, {**PREF_ENGINES, **pref},
                  Filtro({"incluir": ".", "excluir": "^$", "localizacao_ok": "."}),
                  structured=perfil_estruturado() if structured == "padrao" else structured)
