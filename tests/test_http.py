import logging

import pytest
import requests

from falsos import Resposta, bloquear_rede  # noqa: F401
from vagas import http

pytestmark = pytest.mark.usefixtures("bloquear_rede")


class SessaoRoteirizada:
    """Devolve as respostas na ordem; uma exceção na lista é levantada."""

    def __init__(self, *roteiro):
        self.roteiro = list(roteiro)
        self.chamadas = []

    def request(self, metodo, url, **kw):
        self.chamadas.append((metodo, url, kw))
        item = self.roteiro.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


@pytest.fixture
def esperas(monkeypatch):
    feitas = []
    monkeypatch.setattr(http.time, "sleep", feitas.append)
    monkeypatch.setattr(http.random, "uniform", lambda a, b: 0.5)
    return feitas


def _usar(monkeypatch, sessao):
    monkeypatch.setattr(http, "_sessao", sessao)
    return sessao


def test_sessao_se_apresenta_como_navegador():
    assert http._sessao.headers["User-Agent"] == http.NAVEGADOR
    assert http._sessao.headers["Accept-Language"].startswith("pt-BR")


def test_pedir_sucesso_de_primeira_sem_espera_e_com_timeout_padrao(monkeypatch, esperas):
    ok = Resposta({"a": 1})
    s = _usar(monkeypatch, SessaoRoteirizada(ok))
    assert http.pedir("GET", "https://api/x", params={"q": 1}) is ok
    assert s.chamadas == [("GET", "https://api/x", {"params": {"q": 1}, "timeout": 30})]
    assert esperas == []


def test_pedir_respeita_timeout_informado(monkeypatch, esperas):
    s = _usar(monkeypatch, SessaoRoteirizada(Resposta()))
    http.pedir("POST", "https://api/x", timeout=5)
    assert s.chamadas[0][2]["timeout"] == 5


def test_pedir_erro_definitivo_4xx_nao_tenta_de_novo(monkeypatch, esperas):
    s = _usar(monkeypatch, SessaoRoteirizada(Resposta(status_code=404)))
    assert http.pedir("GET", "https://api/x") is None
    assert len(s.chamadas) == 1 and esperas == []


@pytest.mark.parametrize("status", [429, 500, 502, 503, 504])
def test_pedir_tenta_de_novo_em_429_e_5xx_com_espera_exponencial(monkeypatch, esperas, status):
    ok = Resposta()
    s = _usar(monkeypatch, SessaoRoteirizada(Resposta(status_code=status), Resposta(status_code=status), ok))
    assert http.pedir("GET", "https://api/x", espera_base=2.0) is ok
    assert len(s.chamadas) == 3
    assert esperas == [2.0 + 0.5, 4.0 + 0.5]


def test_pedir_tenta_de_novo_apos_excecao_de_rede(monkeypatch, esperas):
    ok = Resposta()
    _usar(monkeypatch, SessaoRoteirizada(requests.ConnectionError("caiu"), ok))
    assert http.pedir("GET", "https://api/x") is ok
    assert esperas == [3.0 + 0.5]


def test_pedir_desiste_depois_das_tentativas(monkeypatch, esperas):
    s = _usar(monkeypatch, SessaoRoteirizada(*[Resposta(status_code=503)] * 3))
    assert http.pedir("GET", "https://api/x", tentativas=3, espera_base=1.0) is None
    assert len(s.chamadas) == 3
    assert esperas == [1.5, 2.5]  # não espera depois da última tentativa


def test_get_json(monkeypatch, esperas):
    _usar(monkeypatch, SessaoRoteirizada(Resposta({"jobs": [1]}), Resposta(status_code=404)))
    assert http.get_json("https://api/a") == {"jobs": [1]}
    assert http.get_json("https://api/b") is None


def test_pedir_log_de_nova_tentativa_mostra_o_status(monkeypatch, esperas, caplog):
    real = requests.Response()
    real.status_code = 503
    ok = requests.Response()
    ok.status_code = 200
    _usar(monkeypatch, SessaoRoteirizada(real, ok))
    with caplog.at_level(logging.INFO, logger="vagas.http"):
        http.pedir("GET", "https://api/x")
    assert "HTTP 503 em https://api/x, nova tentativa" in caplog.text


def test_pedir_with_zero_attempts_makes_no_request(monkeypatch, esperas):
    monkeypatch.setattr(http._sessao, "request", lambda *a, **kw: pytest.fail("no request expected"))
    assert http.pedir("GET", "https://api/x", tentativas=0) is None
    assert esperas == []
