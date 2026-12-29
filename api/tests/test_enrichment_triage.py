from typing import Any

import pytest

from app.modules.collection.sources.job_ad import PLATFORM, JobAd
from app.modules.enrichment import triage
from app.shared.claude import TRIAGE_MODEL, ClaudeError


def _jobs(n: int) -> list[JobAd]:
    return [
        JobAd("Gupy", PLATFORM, f"Vaga {i}", f"Empresa {i}", f"https://x/{i}", description="d " * 400)
        for i in range(n)
    ]


def test_batches_of_15_to_the_small_model_with_global_indexes(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[Any] = []

    def fake_claude(prompt: str, _schema: object, **options: object) -> dict[str, Any]:
        calls.append((prompt, options))
        # it refuses the first job of each batch
        return {
            "vagas": [
                {"i": 0, "aderente": False, "motivo": "fora"},
                {"i": 1, "aderente": True, "motivo": "ok"},
            ]
        }

    monkeypatch.setattr(triage, "claude_json", fake_claude)
    r = triage.triage_jobs(_jobs(20), {"cargos": "dados", "modalidades": ["Remoto"], "salario_minimo": 3000})
    assert len(calls) == 2  # 15 + 5
    assert calls[0][1]["model"] == TRIAGE_MODEL and calls[0][1]["system"] == triage.SYSTEM
    assert "[14] Vaga 14" in calls[0][0] and "[0] Vaga 15" in calls[1][0]
    assert "Modalidade aceita: Remoto" in calls[0][0] and "R$ 3000" in calls[0][0]
    assert len(calls[0][0].split("[0] ")[1].split(" — ")[-1]) <= triage.EXCERPT + 1  # the description is cut
    assert r[0] == (False, "fora") and r[15] == (False, "fora")
    assert r[1] == (True, "ok") and r[2] == (True, "")  # no answer: it goes on
    assert len(r) == 20


def test_a_failure_or_an_invalid_index_never_rules_out(monkeypatch: pytest.MonkeyPatch) -> None:
    answers: Any = iter(
        [
            ClaudeError("caiu"),
            {"vagas": [{"i": 99, "aderente": False, "motivo": "x"}, {"i": "a", "aderente": False}]},
        ]
    )

    def fake_claude(prompt: str, _schema: object, **options: object) -> dict[str, Any]:
        item = next(answers)
        if isinstance(item, Exception):
            raise item
        answer: dict[str, Any] = item
        return answer

    monkeypatch.setattr(triage, "claude_json", fake_claude)
    r = triage.triage_jobs(_jobs(16), {})
    assert all(match for match, _ in r.values()) and len(r) == 16


def test_no_job_no_call(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(triage, "claude_json", lambda *a, **k: pytest.fail("no call expected"))
    assert triage.triage_jobs([], {}) == {}
