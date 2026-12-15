"""Dublês usados pelos testes de unidade: nada aqui fala com rede, banco ou com o `claude`.

Fica fora do conftest.py de propósito: assim a trava de rede não vale para tests/integracao.
"""
from __future__ import annotations

import subprocess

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
