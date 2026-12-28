import pytest

from vagas import triagem
from app.shared.claude import ClaudeError
from app.modules.collection.sources.job_ad import JobAd, PLATFORM


def _vagas(n):
    return [JobAd("Gupy", PLATFORM, f"Vaga {i}", f"Empresa {i}", f"https://x/{i}", description="d " * 400) for i in range(n)]


def test_lotes_de_15_com_haiku_e_indices_globais(monkeypatch):
    chamadas = []

    def falso(prompt, schema, **kw):
        chamadas.append((prompt, kw))
        # recusa a primeira vaga de cada lote
        return {"vagas": [{"i": 0, "aderente": False, "motivo": "fora"}, {"i": 1, "aderente": True, "motivo": "ok"}]}

    monkeypatch.setattr(triagem, "claude_json", falso)
    r = triagem.triar(_vagas(20), {"cargos": "dados", "modalidades": ["Remoto"], "salario_minimo": 3000})
    assert len(chamadas) == 2  # 15 + 5
    assert chamadas[0][1]["model"] == triagem.TRIAGE_MODEL and chamadas[0][1]["system"] == triagem.SISTEMA
    assert "[14] Vaga 14" in chamadas[0][0] and "[0] Vaga 15" in chamadas[1][0]
    assert "Modalidade aceita: Remoto" in chamadas[0][0] and "R$ 3000" in chamadas[0][0]
    assert len(chamadas[0][0].split("[0] ")[1].split(" — ")[-1]) <= triagem.TRECHO + 1  # descrição cortada
    assert r[0] == (False, "fora") and r[15] == (False, "fora")
    assert r[1] == (True, "ok") and r[2] == (True, "")  # sem resposta = segue para a análise completa
    assert len(r) == 20


def test_falha_ou_indice_invalido_nunca_descarta(monkeypatch):
    respostas = iter([ClaudeError("caiu"), {"vagas": [{"i": 99, "aderente": False, "motivo": "x"}, {"i": "a", "aderente": False}]}])

    def falso(prompt, schema, **kw):
        item = next(respostas)
        if isinstance(item, Exception):
            raise item
        return item

    monkeypatch.setattr(triagem, "claude_json", falso)
    r = triagem.triar(_vagas(16), {})
    assert all(aderente for aderente, _ in r.values()) and len(r) == 16


def test_sem_vagas_nao_chama_o_claude(monkeypatch):
    monkeypatch.setattr(triagem, "claude_json", lambda *a, **k: pytest.fail("não devia chamar"))
    assert triagem.triar([], {}) == {}
