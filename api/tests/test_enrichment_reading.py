from typing import Any

import pytest

from app.modules.collection import DIRECT, JobAd
from app.modules.enrichment import reading


def _job(description: str, extra: dict[str, Any] | None = None) -> JobAd:
    return JobAd(
        "Greenhouse (x)",
        DIRECT,
        "Engenheiro de Dados",
        "X",
        "https://x.example/1",
        location="Brazil",
        description=description,
        extra=extra or {},
    )


PREF = {
    "cargos": "Engenheiro de Dados",
    "nao_quero": "Vendas",
    "modalidades": ["Remoto"],
    "salario_minimo": 9000,
    "beneficios_desejados": "plano de saúde",
}


def test_a_short_description_asks_to_open_the_page() -> None:
    v = _job("  curta  ", {"prazo": "20/12", "senioridade": "Pleno", "linkedin_id": "9", "contrato": ""})
    p = reading.build_prompt(v, "MEU PERFIL", PREF)
    assert "MEU PERFIL" in p
    assert f"abra {v.url} com WebFetch" in p
    assert "prazo: 20/12" in p and "senioridade: Pleno" in p
    assert "linkedin_id" not in p  # only the known extras go
    assert "contrato:" not in p  # an empty one does not
    assert "Modalidade aceita (eliminatório): Remoto" in p
    assert "R$ 9000/mês" in p
    assert "Descrição:\ncurta" in p
    # the resume skill and the fixed rules go in the system instructions (cache), not in each request
    assert reading.RESUME_SKILL not in p and reading.RESUME_SKILL in reading.SYSTEM
    assert p.rstrip().endswith("curta")  # the job comes last


def test_a_long_description_without_preferences() -> None:
    v = _job("a" * 600)
    p = reading.build_prompt(v, "perfil", {})
    assert "WebFetch" not in p.split("# O que fazer")[0]
    assert "Modalidade aceita (eliminatório): qualquer" in p
    assert "R$ 0/mês" in p


def test_a_job_without_a_description() -> None:
    assert "(sem descrição)" in reading.build_prompt(_job(""), "perfil", {})


@pytest.mark.parametrize("description, tools", [("curta", ["WebFetch"]), ("x" * 600, None)])
def test_the_page_is_opened_only_when_the_description_is_short(
    monkeypatch: pytest.MonkeyPatch, description: str, tools: list[str] | None
) -> None:
    seen: dict[str, Any] = {}

    def fake_claude(prompt: str, schema: object, **options: object) -> dict[str, Any]:
        seen.update(options, prompt=prompt, schema=schema)
        return {"aderente": True}

    monkeypatch.setattr(reading, "claude_json", fake_claude)
    v = _job(description)
    e = reading.enrich(v, "perfil")
    assert e.job is v and e.data == {"aderente": True}
    assert seen["tools"] == tools
    assert seen["schema"] is reading.SCHEMA
    assert "Modalidade aceita (eliminatório): qualquer" in seen["prompt"]  # pref=None becomes {}


def test_the_schema_requires_every_field() -> None:
    assert set(reading.SCHEMA["required"]) == set(reading.SCHEMA["properties"])


def _record(monkeypatch: pytest.MonkeyPatch, answer: dict[str, Any]) -> dict[str, Any]:
    seen: dict[str, Any] = {}

    def fake_claude(prompt: str, schema: object, **options: object) -> dict[str, Any]:
        seen.update(options, prompt=prompt, schema=schema)
        return answer

    monkeypatch.setattr(reading, "claude_json", fake_claude)
    return seen


def test_a_skipped_part_leaves_the_schema(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = _record(monkeypatch, {"ok": True})
    reading.enrich(_job("x" * 600), "perfil", {}, skip={"curriculo"})
    assert "curriculo" not in seen["schema"]["properties"] and "curriculo" not in seen["schema"]["required"]
    assert "sobre_mim" in seen["schema"]["required"] and "NÃO escreva: curriculo" in seen["prompt"]
    assert reading.SCHEMA["properties"]["curriculo"]  # the shared schema is untouched


def test_write_parts_asks_only_for_the_given_parts(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = _record(monkeypatch, {"sobre_mim": "x"})
    fields = {"frente": "Engenharia de Dados"}
    parts = reading.write_parts(_job("curta"), "perfil", None, {"sobre_mim", "outra"}, fields)
    assert parts == {"sobre_mim": "x"}
    assert seen["schema"]["required"] == ["sobre_mim"] and list(seen["schema"]["properties"]) == ["sobre_mim"]
    assert "escreva só: sobre_mim" in seen["prompt"] and "frente: Engenharia de Dados" in seen["prompt"]
    assert seen["tools"] == ["WebFetch"] and seen["system"] is reading.SYSTEM
