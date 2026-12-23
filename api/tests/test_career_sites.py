"""Career sites: the list, the checks before one is added, and the guard against internal addresses."""

from __future__ import annotations

import http.client
import io
import re
import socket
import threading
import urllib.error
from collections.abc import Callable, Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.modules.collection import career_sites
from app.modules.collection.career_sites import (
    NotAllowedError,
    check_page,
    find_duplicate,
    looks_like_jobs,
    normalize_url,
    read_page,
    require_public,
)
from app.modules.collection.routes import get_page_reader
from app.shared.db import DatabaseError
from tests.conftest import USER_ID
from tests.fake_postgrest import MIGRATIONS
from tests.test_profiles_routes import tables

ITAU = {
    "id": 1,
    "empresa": "Itaú",
    "url": "https://vemproitau.gupy.io/",
    "sistema": "Gupy",
    "criado_por": None,
}
ONETOPIA = {
    "id": 2,
    "empresa": "Onetopia",
    "url": "https://onetopia.com.br/carreiras/#vagas",
    "sistema": "Página (Claude)",
    "criado_por": USER_ID,
}


def seeded_signs() -> list[str]:
    sql = (MIGRATIONS / "20261223120000_career_page_signs.sql").read_text(encoding="utf-8")
    return re.findall(r"\('([^']+)'\)", sql)


@pytest.fixture
def db_tables() -> dict[str, list[dict[str, Any]]]:
    return tables(
        sites_carreira=[dict(ONETOPIA), dict(ITAU)],
        career_page_signs=[{"pattern": p} for p in seeded_signs()],
    )


@pytest.fixture
def page(api: TestClient) -> Callable[[str], None]:
    """Sets the content of every page opened."""

    def answer(html: str) -> None:
        api.app.dependency_overrides[get_page_reader] = lambda: lambda _url: html  # type: ignore[attr-defined]

    return answer


def add(api: TestClient, company: str, url: str) -> tuple[int, Any]:
    r = api.post("/career-sites", json={"company": company, "url": url})
    return r.status_code, r.json()


def test_the_list_says_which_ones_are_mine(api: TestClient) -> None:
    sites = api.get("/career-sites").json()["sites"]
    assert [(s["empresa"], s["mine"]) for s in sites] == [("Itaú", False), ("Onetopia", True)]
    assert "criado_por" not in sites[0]


def test_a_jobs_page_is_added(
    api: TestClient, page: Callable[[str], None], db_tables: dict[str, Any]
) -> None:
    page("<h1>Trabalhe conosco</h1>")
    code, body = add(api, " Nova ", " https://nova.com/jobs ")
    assert (code, body["warning"]) == (200, False)
    assert db_tables["sites_carreira"][-1] == {"empresa": "Nova", "url": "https://nova.com/jobs"}


def test_a_page_without_signs_of_jobs_is_added_with_a_warning(
    api: TestClient, page: Callable[[str], None]
) -> None:
    page("<p>Bem-vindo</p>")
    code, body = add(api, "Nova", "https://nova.com")
    assert (code, body["warning"]) == (200, True)
    assert "não parece listar vagas" in body["message"]


def test_what_is_refused(api: TestClient, page: Callable[[str], None], db_tables: dict[str, Any]) -> None:
    page("vagas")
    assert add(api, " ", "https://nova.com") == (422, {"detail": "Informe a empresa."})
    assert add(api, "Nova", "nova.com")[1]["detail"].startswith("O link precisa começar")
    assert add(api, "itau", "https://itau.com.br/x")[1]["detail"].startswith("Já monitorada: Itaú (Gupy).")
    assert "até 80 caracteres" in add(api, "N" * 81, "https://nova.com")[1]["detail"]
    assert len(db_tables["sites_carreira"]) == 2


def test_a_page_that_does_not_open_is_refused(api: TestClient) -> None:
    code, body = add(api, "Nova", "http://127.0.0.1/")  # the real reader
    assert code == 422
    assert body["detail"] == (
        "Não consegui abrir essa página: esse endereço não é permitido. Confira o endereço."
    )


def test_the_databases_refusals(
    api: TestClient, page: Callable[[str], None], monkeypatch: pytest.MonkeyPatch
) -> None:
    page("vagas")
    monkeypatch.setattr("tests.fake_postgrest._refused", lambda *_: "23505")  # added by someone meanwhile
    assert add(api, "Nova", "https://nova.com") == (422, {"detail": "Esse site já está na lista."})
    monkeypatch.setattr("tests.fake_postgrest._refused", lambda *_: "42501")
    with pytest.raises(DatabaseError):
        add(api, "Nova", "https://nova.com")


def test_a_site_is_removed_once(api: TestClient) -> None:
    assert api.delete("/career-sites/2").json()["message"] == "Site removido."
    assert api.delete("/career-sites/2").status_code == 404


# ------------------------------------------------------------------ the rules
def test_the_same_page_whatever_the_way_it_is_written() -> None:
    assert normalize_url("https://www.Onetopia.com.br/carreiras/?a=1#vagas") == "onetopia.com.br/carreiras"
    assert normalize_url("http://user@x.com:8080/a") == "x.com:8080/a"
    assert normalize_url("Not a url ") == "not a url"


def test_a_duplicate_is_the_same_page_or_the_same_company() -> None:
    sites = [ITAU, ONETOPIA]
    assert find_duplicate(sites, "Itaú", "http://onetopia.com.br/carreiras") == ONETOPIA  # the page first
    assert find_duplicate(sites, "itau", "https://itau.com.br/carreiras") == ITAU
    assert find_duplicate(sites, "Nova", "https://nova.com") is None
    assert find_duplicate(sites, "!", "https://nova.com") is None


@pytest.mark.parametrize(
    ("html", "expected"),
    [
        ("<h1>Trabalhe conosco</h1>", True),
        ("<p>Open positions</p>", True),
        ("<p>Candidate-se</p>", True),
        ("<script>var vagas=1</script><style>.jobs{}</style><p>Sobre nós</p>", False),
        ("<p>vagaroso</p>", False),
    ],
)
def test_signs_of_jobs_in_the_visible_text(html: str, expected: bool) -> None:
    assert looks_like_jobs(html, seeded_signs()) is expected


def raising(error: Exception) -> Callable[[str], str]:
    def read(_url: str) -> str:
        raise error

    return read


@pytest.mark.parametrize(
    ("error", "problem"),
    [
        (NotAllowedError("x"), "esse endereço não é permitido"),
        (urllib.error.HTTPError("x", 404, "", {}, io.BytesIO()), "a página respondeu com erro 404"),  # type: ignore[arg-type]
        (TimeoutError(), "a página não abriu (endereço errado ou fora do ar)"),
        (http.client.BadStatusLine("x"), "a página não abriu (endereço errado ou fora do ar)"),
        (UnicodeError(), "a página não abriu (endereço errado ou fora do ar)"),
    ],
)
def test_why_a_page_did_not_open(error: Exception, problem: str) -> None:
    assert check_page("https://x", [], raising(error)).problem == problem


# ------------------------------------------------------------------ internal addresses
@pytest.mark.parametrize(
    "url",
    [
        "http://localhost/x",
        "http://127.0.0.1:3000",
        "http://10.0.0.5",
        "http://192.168.1.1",
        "http://172.20.0.1",
        "http://169.254.169.254/latest/meta-data",
        "http://[::1]/",
        "http://[fd00::1]/",
        "http://[::ffff:127.0.0.1]/",
        "http://2130706433/",
        "http://0x7f000001/",
        "file:///etc/passwd",
        "nada",
    ],
)
def test_internal_addresses_are_refused(url: str) -> None:
    with pytest.raises(NotAllowedError):
        require_public(url)


def resolves_to(monkeypatch: pytest.MonkeyPatch, *addresses: str) -> None:
    found = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (a, 0)) for a in addresses]
    monkeypatch.setattr("socket.getaddrinfo", lambda *_, **__: found)


def test_a_public_name_must_not_point_inside(monkeypatch: pytest.MonkeyPatch) -> None:
    resolves_to(monkeypatch, "8.8.8.8")
    require_public("https://onetopia.com.br/carreiras")
    resolves_to(monkeypatch, "8.8.8.8", "10.0.0.5")
    with pytest.raises(NotAllowedError):
        require_public("https://onetopia.com.br/carreiras")


class Pages(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path == "/moved":
            self.send_response(302)
            self.send_header("Location", "/vagas")
            self.end_headers()
            return
        self.send_response(200)
        self.end_headers()
        self.wfile.write(f"vagas em {self.path}".encode())

    def log_message(self, *_: object) -> None:
        """Quiet."""


@pytest.fixture
def server() -> Iterator[str]:
    with HTTPServer(("127.0.0.1", 0), Pages) as running:
        thread = threading.Thread(target=running.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        yield f"http://127.0.0.1:{running.server_port}"
        running.shutdown()
        thread.join()


def test_the_page_is_read_following_redirects(server: str, monkeypatch: pytest.MonkeyPatch) -> None:
    checked: list[str] = []
    monkeypatch.setattr(career_sites, "require_public", checked.append)
    assert read_page(f"{server}/moved") == "vagas em /vagas"
    assert checked == [f"{server}/moved", f"{server}/vagas"]  # each hop
    assert read_page(f"{server}/área?q=São Paulo#x") == "vagas em /%C3%A1rea?q=S%C3%A3o%20Paulo"


def test_a_redirect_inside_is_not_followed(server: str, monkeypatch: pytest.MonkeyPatch) -> None:
    def only_the_first(url: str) -> None:
        if not url.endswith("/moved"):
            raise NotAllowedError(url)

    monkeypatch.setattr(career_sites, "require_public", only_the_first)
    assert check_page(f"{server}/moved", []).problem == "esse endereço não é permitido"
