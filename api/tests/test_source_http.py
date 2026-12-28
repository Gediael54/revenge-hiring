"""The sources' requests: retries, pauses and what counts as no answer."""

import logging
import random
import time
from typing import Any

import pytest
import requests

from app.modules.collection.sources import http
from tests.source_fakes import Response


class ScriptedSession:
    """Gives the answers in order; an exception in the list is raised."""

    def __init__(self, *script: object) -> None:
        self.script = list(script)
        self.calls: list[tuple[str, str, dict[str, Any]]] = []

    def request(self, method: str, url: str, **options: object) -> object:
        self.calls.append((method, url, options))
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


@pytest.fixture
def waits(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    done: list[float] = []
    monkeypatch.setattr(time, "sleep", done.append)
    monkeypatch.setattr(random, "uniform", lambda _a, _b: 0.5)
    return done


def _use(monkeypatch: pytest.MonkeyPatch, *script: object) -> ScriptedSession:
    session = ScriptedSession(*script)
    monkeypatch.setattr(http, "_session", session)
    return session


def test_the_session_looks_like_a_browser() -> None:
    assert http._session.headers["User-Agent"] == http.BROWSER
    assert http._session.headers["Accept-Language"] == "pt-BR,pt;q=0.9,en;q=0.8"


def test_a_first_success_waits_nothing(monkeypatch: pytest.MonkeyPatch, waits: list[float]) -> None:
    ok: Any = Response({"a": 1})
    s = _use(monkeypatch, ok)
    assert http.fetch("GET", "https://api/x", params={"q": 1}) is ok
    assert s.calls == [("GET", "https://api/x", {"params": {"q": 1}, "timeout": 30})]
    assert waits == []


def test_the_given_timeout_is_kept(monkeypatch: pytest.MonkeyPatch, waits: list[float]) -> None:
    s = _use(monkeypatch, Response())
    http.fetch("POST", "https://api/x", timeout=5)
    assert s.calls[0][2]["timeout"] == 5


def test_a_4xx_is_final(monkeypatch: pytest.MonkeyPatch, waits: list[float]) -> None:
    s = _use(monkeypatch, Response(status_code=404))
    assert http.fetch("GET", "https://api/x") is None
    assert len(s.calls) == 1 and waits == []


@pytest.mark.parametrize("status", [429, 500, 502, 503, 504])
def test_429_and_5xx_are_tried_again_with_longer_waits(
    monkeypatch: pytest.MonkeyPatch, waits: list[float], status: int
) -> None:
    ok: Any = Response()
    s = _use(monkeypatch, Response(status_code=status), Response(status_code=status), ok)
    assert http.fetch("GET", "https://api/x", first_wait=2.0) is ok
    assert len(s.calls) == 3
    assert waits == [2.0 + 0.5, 4.0 + 0.5]


def test_a_network_error_is_tried_again(monkeypatch: pytest.MonkeyPatch, waits: list[float]) -> None:
    ok: Any = Response()
    _use(monkeypatch, requests.ConnectionError("caiu"), ok)
    assert http.fetch("GET", "https://api/x") is ok
    assert waits == [3.0 + 0.5]


def test_it_gives_up_after_the_attempts(monkeypatch: pytest.MonkeyPatch, waits: list[float]) -> None:
    s = _use(monkeypatch, *[Response(status_code=503)] * 3)
    assert http.fetch("GET", "https://api/x", attempts=3, first_wait=1.0) is None
    assert len(s.calls) == 3
    assert waits == [1.5, 2.5]  # no wait after the last attempt


def test_get_json(monkeypatch: pytest.MonkeyPatch, waits: list[float]) -> None:
    _use(monkeypatch, Response({"jobs": [1]}), Response(status_code=404))
    assert http.get_json("https://api/a") == {"jobs": [1]}
    assert http.get_json("https://api/b") is None


def test_the_log_shows_the_status(
    monkeypatch: pytest.MonkeyPatch, waits: list[float], caplog: pytest.LogCaptureFixture
) -> None:
    real = requests.Response()
    real.status_code = 503
    ok = requests.Response()
    ok.status_code = 200
    _use(monkeypatch, real, ok)
    with caplog.at_level(logging.INFO, logger="app.modules.collection.sources.http"):
        http.fetch("GET", "https://api/x")
    assert "HTTP 503 on https://api/x, trying again" in caplog.text


def test_zero_attempts_make_no_request(monkeypatch: pytest.MonkeyPatch, waits: list[float]) -> None:
    monkeypatch.setattr(http._session, "request", lambda *a, **kw: pytest.fail("no request expected"))
    assert http.fetch("GET", "https://api/x", attempts=0) is None
    assert waits == []
