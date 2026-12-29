"""Claude's web search and the career pages (no network)."""

from datetime import date
from typing import Any

import pytest

from app.modules.collection.sources import web_search as web
from app.modules.collection.sources.job_ad import DIRECT, PLATFORM
from app.shared.claude import ClaudeError


def test_a_link_that_is_not_http_is_dropped() -> None:
    items: list[dict[str, Any]] = [
        {
            "url": "https://acme.com/vagas/1",
            "titulo": "Eng",
            "empresa": "Acme",
            "origem": "Página de Carreiras - Acme",
            "portal_direto": True,
            "localizacao": "Recife",
            "resumo": "Python",
        },
        {"url": "/vagas/2", "titulo": "relativa"},
        {"titulo": "sem url"},
        {"url": "http://remotar.com.br/job/3", "portal_direto": False},
    ]
    a, b = web._job_ads(items)
    assert (a.source, a.source_type, a.location, a.description, a.extra) == (
        "Página de Carreiras - Acme",
        DIRECT,
        "Recife",
        "Python",
        {"via_web": True},
    )
    assert b.source == "Busca web" and b.source_type == PLATFORM and b.title == ""


def test_career_pages_in_batches_and_a_failed_batch_stops_no_other(monkeypatch: pytest.MonkeyPatch) -> None:
    prompts: list[Any] = []

    def fake_claude(prompt: str, _schema: object, tools: object = None) -> dict[str, Any]:
        prompts.append((prompt, tools))
        if "Empresa2" in prompt:
            raise ClaudeError("tempo esgotado")
        # of each batch only the first page is read; alone, Empresa1 answers and Empresa3 has no job
        first = prompt.split("\n- ")[1].partition(":")[0]
        if first == "Empresa3":
            return {"vagas": []}
        return {
            "vagas": [
                {
                    "url": f"https://x/{first}",
                    "titulo": "Eng",
                    "empresa": "E",
                    "portal_direto": True,
                    "origem": f"Página de Carreiras - {first}",
                }
            ]
        }

    monkeypatch.setattr(web, "claude_json", fake_claude)
    pages = [{"empresa": f"Empresa{i}", "url": f"https://e{i}/carreiras"} for i in range(5)]
    errors: dict[str, str] = {}
    jobs = web.career_pages(pages, per_call=2, errors=errors)
    assert len(prompts) == 6  # 3 batches, then the 3 pages without jobs, one by one
    assert "- Empresa0: https://e0/carreiras\n- Empresa1: https://e1/carreiras" in prompts[0][0]
    assert prompts[0][1] == ["WebFetch", "WebSearch"]
    assert [v.url for v in jobs] == ["https://x/Empresa0", "https://x/Empresa4", "https://x/Empresa1"]
    assert list(errors) == [
        "https://e2/carreiras"
    ]  # Empresa3 failed in the batch and was read alone: just no job
    assert len(web.career_pages(pages[:1])) == 1  # without the errors' dict


def test_no_career_page_no_call(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(web, "claude_json", lambda *a, **k: pytest.fail("não devia chamar"))
    assert web.career_pages([]) == []


def test_the_open_search_asks_for_what_the_profile_wants(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, Any] = {}

    def fake_claude(
        prompt: str, _schema: object, tools: object = None, timeout_seconds: int = 0
    ) -> dict[str, Any]:
        seen.update(prompt=prompt, tools=tools, timeout_seconds=timeout_seconds)
        return {
            "vagas": [
                {
                    "url": "https://nerdin.com.br/vaga/1",
                    "titulo": "Dev",
                    "empresa": "Y",
                    "origem": "Nerdin",
                    "portal_direto": False,
                }
            ]
        }

    monkeypatch.setattr(web, "claude_json", fake_claude)
    cfg = {"empresas_prioritarias": ["Itaú", "Nubank"], "sites": ["Remotar", "Nerdin"]}
    pref = {"cargos": "Engenheiro de Dados", "nao_quero": "BI", "modalidades": ["Remoto", "Híbrido"]}
    (v,) = web.open_search(cfg, pref)
    p = seen["prompt"]
    assert f"Hoje é {date.today():%d/%m/%Y}" in p
    assert "modalidade: Remoto, Híbrido" in p and "para estes cargos: Engenheiro de Dados" in p
    assert "Não inclua: BI" in p and "Itaú, Nubank" in p and "Remotar, Nerdin" in p
    assert seen["tools"] == ["WebSearch", "WebFetch"] and seen["timeout_seconds"] == 1800
    assert v.source == "Nerdin" and v.extra["via_web"]


def test_the_open_search_without_preferences_takes_any_work_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    prompts: list[str] = []

    def fake_claude(prompt: str, _schema: object, **_options: object) -> dict[str, Any]:
        prompts.append(prompt)
        return {"vagas": []}

    monkeypatch.setattr(web, "claude_json", fake_claude)
    assert web.open_search({}) == []
    assert "modalidade: remoto, híbrido ou presencial" in prompts[0]


def test_the_open_search_turned_off_makes_no_call(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(web, "claude_json", lambda *a, **k: pytest.fail("não devia chamar"))
    assert web.open_search({"habilitada": False}, {"cargos": "x"}) == []


def test_an_error_of_claude_gives_no_job(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*_args: object, **_options: object) -> None:
        raise ClaudeError("caiu")

    monkeypatch.setattr(web, "claude_json", fail)
    assert web.open_search({}, {}) == []
