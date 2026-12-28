import pytest

from falsos import bloquear_rede, vaga  # noqa: F401
from vagas import enriquecer as enr

pytestmark = pytest.mark.usefixtures("bloquear_rede")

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

    def falso_claude_json(prompt, schema, tools=None, system=None):
        recebido.update(prompt=prompt, schema=schema, tools=tools)
        return {"aderente": True}

    monkeypatch.setattr(enr, "claude_json", falso_claude_json)
    v = vaga(description=descricao)
    e = enr.enriquecer(v, "perfil")
    assert e.vaga is v and e.dados == {"aderente": True}
    assert recebido["tools"] == ferramentas
    assert recebido["schema"] is enr.SCHEMA
    assert "Modalidade aceita (eliminatório): qualquer" in recebido["prompt"]  # pref=None vira {}


def test_schema_exige_todos_os_campos_da_linha():
    assert set(enr.SCHEMA["required"]) == set(enr.SCHEMA["properties"])
