import json
import os
import subprocess

import pytest

from falsos import bloquear_rede, vaga  # noqa: F401
from vagas import enriquecer as enr
from vagas import llm

pytestmark = pytest.mark.usefixtures("bloquear_rede")


class Processo:
    def __init__(self, stdout="", stderr=""):
        self.stdout, self.stderr = stdout, stderr


def _roteiro(monkeypatch, *saidas):
    """subprocess.run falso: cada item é um dict (vira JSON), um texto cru ou uma exceção."""
    chamadas = []
    fila = list(saidas)

    def run(cmd, **kw):
        assert os.path.isdir(kw["cwd"]) and os.listdir(kw["cwd"]) == []  # roda numa pasta vazia
        chamadas.append((cmd, kw))
        item = fila.pop(0)
        if isinstance(item, Exception):
            raise item
        if isinstance(item, Processo):
            return item
        return Processo(json.dumps(item) if isinstance(item, dict) else item)

    monkeypatch.setattr(llm.subprocess, "run", run)
    return chamadas


def _opcao(cmd, nome):
    return cmd[cmd.index(nome) + 1]


def test_claude_json_devolve_structured_output_e_monta_o_comando(monkeypatch):
    monkeypatch.delenv("CLAUDE_BIN", raising=False)
    chamadas = _roteiro(monkeypatch, {"is_error": False, "structured_output": {"ok": True}})
    schema = {"type": "object", "properties": {"título": {"type": "string"}}}

    assert llm.claude_json("olá", schema) == {"ok": True}

    (cmd, kw), = chamadas
    assert cmd[:2] == ["claude", "-p"]
    assert _opcao(cmd, "--output-format") == "json"
    assert json.loads(_opcao(cmd, "--json-schema")) == schema
    assert "título" in _opcao(cmd, "--json-schema")  # sem escapar acento
    assert _opcao(cmd, "--model") == llm.MODELO_PADRAO
    assert "--no-session-persistence" in cmd
    assert "--allowedTools" not in cmd
    # modo enxuto: sem ferramentas nenhuma (nem Bash/Edit existem), instruções próprias, sem MCP e sem configurações
    assert _opcao(cmd, "--tools") == ""
    assert _opcao(cmd, "--system-prompt") == llm.SISTEMA_PADRAO
    assert "--strict-mcp-config" in cmd and "--disable-slash-commands" in cmd
    assert _opcao(cmd, "--setting-sources") == ""
    assert kw["input"] == "olá" and kw["timeout"] == 900 and kw["text"] and kw["capture_output"]


def test_claude_json_ferramentas_modelo_e_binario(monkeypatch):
    monkeypatch.setenv("CLAUDE_BIN", "/opt/claude")
    chamadas = _roteiro(monkeypatch, {"structured_output": {}})
    assert llm.claude_json("p", {}, ferramentas=["WebFetch", "WebSearch"], modelo="opus", tempo_max=10) == {}
    cmd, kw = chamadas[0]
    assert cmd[0] == "/opt/claude"
    assert _opcao(cmd, "--allowedTools") == "WebFetch,WebSearch"
    assert _opcao(cmd, "--model") == "opus"
    assert _opcao(cmd, "--tools") == "WebFetch,WebSearch"  # só as liberadas existem na sessão
    assert kw["timeout"] == 10


def test_claude_json_saida_invalida_tenta_de_novo(monkeypatch):
    chamadas = _roteiro(monkeypatch, Processo("não é json", "erro feio"), {"structured_output": {"n": 2}})
    assert llm.claude_json("p", {}) == {"n": 2}
    assert len(chamadas) == 2


def test_claude_json_erro_do_modelo_esgota_tentativas(monkeypatch):
    chamadas = _roteiro(
        monkeypatch,
        {"is_error": True, "result": "limite de uso"},
        {"is_error": True, "result": "limite de uso de novo"},
    )
    with pytest.raises(llm.ErroLLM, match="limite de uso de novo"):
        llm.claude_json("p", {})
    assert len(chamadas) == 2


def test_claude_json_sem_structured_output_usa_subtype_na_mensagem(monkeypatch):
    _roteiro(monkeypatch, {"is_error": False, "subtype": "error_max_turns"})
    with pytest.raises(llm.ErroLLM, match="error_max_turns"):
        llm.claude_json("p", {}, tentativas=1)


def test_claude_json_tempo_esgotado(monkeypatch):
    _roteiro(monkeypatch, subprocess.TimeoutExpired("claude", 5), subprocess.TimeoutExpired("claude", 5))
    with pytest.raises(llm.ErroLLM, match=r"tempo esgotado \(5s\)"):
        llm.claude_json("p", {}, tempo_max=5)


def test_claude_json_erro_guarda_so_o_fim_do_stderr(monkeypatch):
    _roteiro(monkeypatch, Processo("", "x" * 1000 + "FIM"))
    with pytest.raises(llm.ErroLLM) as e:
        llm.claude_json("p", {}, tentativas=1)
    assert len(str(e.value)) == 800 and str(e.value).endswith("FIM")


def test_claude_json_never_logs_the_output_itself(monkeypatch, caplog):
    """The output can hold the person's resume, and the run logs are public."""
    _roteiro(monkeypatch, Processo("curriculo da Ana", ""), {"is_error": False, "result": "curriculo da Ana", "subtype": "success"})
    with pytest.raises(llm.ErroLLM, match="success"):
        llm.claude_json("p", {})
    assert "saída que não é JSON" in caplog.text and "Ana" not in caplog.text


# ---------- enriquecer ----------

PREF = {"cargos": "Engenheiro de Dados", "nao_quero": "Vendas", "modalidades": ["Remoto"], "salario_minimo": 9000,
        "beneficios_desejados": "plano de saúde"}


def test_montar_prompt_descricao_curta_pede_webfetch():
    v = vaga(description="  curta  ", extra={"prazo": "20/12", "senioridade": "Pleno", "linkedin_id": "9", "contrato": ""})
    p = enr.montar_prompt(v, "MEU PERFIL", PREF)
    assert "MEU PERFIL" in p
    assert f"abra {v.url} com WebFetch" in p
    assert "prazo: 20/12" in p and "senioridade: Pleno" in p
    assert "linkedin_id" not in p  # só os extras conhecidos entram
    assert "contrato:" not in p  # extra vazio não entra
    assert "Modalidade aceita (eliminatório): Remoto" in p
    assert "R$ 9000/mês" in p
    assert "Descrição:\ncurta" in p
    # a skill e as regras fixas vão nas instruções de sistema (cache), não no pedido de cada vaga
    assert enr.SKILL_CURRICULO not in p and enr.SKILL_CURRICULO in enr.SISTEMA
    assert p.rstrip().endswith("curta")  # a vaga vem por último


def test_montar_prompt_descricao_longa_e_sem_preferencias():
    v = vaga(description="a" * 600)
    p = enr.montar_prompt(v, "perfil", {})
    assert "WebFetch" not in p.split("# O que fazer")[0]
    assert "Modalidade aceita (eliminatório): qualquer" in p
    assert "R$ 0/mês" in p


def test_montar_prompt_sem_descricao():
    assert "(sem descrição)" in enr.montar_prompt(vaga(description=""), "perfil", {})


@pytest.mark.parametrize("descricao, ferramentas", [("curta", ["WebFetch"]), ("x" * 600, None)])
def test_enriquecer_libera_webfetch_so_quando_a_descricao_e_curta(monkeypatch, descricao, ferramentas):
    recebido = {}

    def falso_claude_json(prompt, schema, ferramentas=None, sistema=None):
        recebido.update(prompt=prompt, schema=schema, ferramentas=ferramentas)
        return {"aderente": True}

    monkeypatch.setattr(enr, "claude_json", falso_claude_json)
    v = vaga(description=descricao)
    e = enr.enriquecer(v, "perfil")
    assert e.vaga is v and e.dados == {"aderente": True}
    assert recebido["ferramentas"] == ferramentas
    assert recebido["schema"] is enr.SCHEMA
    assert "Modalidade aceita (eliminatório): qualquer" in recebido["prompt"]  # pref=None vira {}


def test_schema_exige_todos_os_campos_da_linha():
    assert set(enr.SCHEMA["required"]) == set(enr.SCHEMA["properties"])


def test_claude_json_soma_o_uso_de_tokens(monkeypatch):
    monkeypatch.setattr(llm, "USO", {"chamadas": 0, "entrada": 0, "saida": 0})
    uso = {"input_tokens": 10, "cache_creation_input_tokens": 100, "cache_read_input_tokens": 1000, "output_tokens": 7}
    _roteiro(monkeypatch, {"structured_output": {}, "usage": uso}, {"structured_output": {}})
    llm.claude_json("a", {}, sistema="só JSON")
    llm.claude_json("b", {})
    assert llm.USO == {"chamadas": 2, "entrada": 1110, "saida": 7}
