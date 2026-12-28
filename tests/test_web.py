"""Claude's web search and the career pages (no network)."""
from datetime import date

import pytest

from app.modules.collection.sources.job_ad import DIRECT, PLATFORM
from falsos import bloquear_rede  # noqa: F401
from vagas.fontes import web
from vagas.llm import ErroLLM

pytestmark = pytest.mark.usefixtures("bloquear_rede")


def test_para_vagas_descarta_link_que_nao_e_http():
    itens = [
        {"url": "https://acme.com/vagas/1", "titulo": "Eng", "empresa": "Acme", "origem": "Página de Carreiras - Acme",
         "portal_direto": True, "localizacao": "Recife", "resumo": "Python"},
        {"url": "/vagas/2", "titulo": "relativa"},
        {"titulo": "sem url"},
        {"url": "http://remotar.com.br/job/3", "portal_direto": False},
    ]
    a, b = web._para_vagas(itens)
    assert (a.source, a.source_type, a.location, a.description, a.extra) == (
        "Página de Carreiras - Acme", DIRECT, "Recife", "Python", {"via_web": True})
    assert b.source == "Busca web" and b.source_type == PLATFORM and b.title == ""


def test_paginas_carreira_em_lotes_e_lote_com_erro_nao_para_os_outros(monkeypatch):
    prompts = []

    def falso_claude_json(prompt, schema, ferramentas=None):
        prompts.append((prompt, ferramentas))
        if "Empresa2" in prompt:
            raise ErroLLM("tempo esgotado")
        # of each batch only the first page is read; alone, Empresa1 answers and Empresa3 has no job
        first = prompt.split("\n- ")[1].split(":")[0]
        if first == "Empresa3":
            return {"vagas": []}
        return {"vagas": [{"url": f"https://x/{first}", "titulo": "Eng", "empresa": "E", "portal_direto": True,
                           "origem": f"Página de Carreiras - {first}"}]}

    monkeypatch.setattr(web, "claude_json", falso_claude_json)
    paginas = [{"empresa": f"Empresa{i}", "url": f"https://e{i}/carreiras"} for i in range(5)]
    erros = {}
    vagas = web.paginas_carreira(paginas, por_chamada=2, erros=erros)
    assert len(prompts) == 6  # 3 batches, then the 3 pages without jobs, one by one
    assert "- Empresa0: https://e0/carreiras\n- Empresa1: https://e1/carreiras" in prompts[0][0]
    assert prompts[0][1] == ["WebFetch", "WebSearch"]
    assert [v.url for v in vagas] == ["https://x/Empresa0", "https://x/Empresa4", "https://x/Empresa1"]
    assert list(erros) == ["https://e2/carreiras"]  # Empresa3 failed in the batch and was read alone: just no job
    assert len(web.paginas_carreira(paginas[:1])) == 1  # without the errors' dict


def test_paginas_carreira_vazia_nao_chama_claude(monkeypatch):
    monkeypatch.setattr(web, "claude_json", lambda *a, **k: pytest.fail("não devia chamar"))
    assert web.paginas_carreira([]) == []


def test_busca_aberta_monta_prompt_com_preferencias(monkeypatch):
    recebido = {}

    def falso_claude_json(prompt, schema, ferramentas=None, tempo_max=None):
        recebido.update(prompt=prompt, ferramentas=ferramentas, tempo_max=tempo_max)
        return {"vagas": [{"url": "https://nerdin.com.br/vaga/1", "titulo": "Dev", "empresa": "Y", "origem": "Nerdin",
                           "portal_direto": False}]}

    monkeypatch.setattr(web, "claude_json", falso_claude_json)
    cfg = {"empresas_prioritarias": ["Itaú", "Nubank"], "sites": ["Remotar", "Nerdin"]}
    pref = {"cargos": "Engenheiro de Dados", "nao_quero": "BI", "modalidades": ["Remoto", "Híbrido"]}
    (v,) = web.busca_aberta(cfg, pref)
    p = recebido["prompt"]
    assert f"Hoje é {date.today():%d/%m/%Y}" in p
    assert "modalidade: Remoto, Híbrido" in p and "para estes cargos: Engenheiro de Dados" in p
    assert "Não inclua: BI" in p and "Itaú, Nubank" in p and "Remotar, Nerdin" in p
    assert recebido["ferramentas"] == ["WebSearch", "WebFetch"] and recebido["tempo_max"] == 1800
    assert v.source == "Nerdin" and v.extra["via_web"]


def test_busca_aberta_sem_preferencias_aceita_qualquer_modalidade(monkeypatch):
    prompts = []
    monkeypatch.setattr(web, "claude_json", lambda p, s, **k: prompts.append(p) or {"vagas": []})
    assert web.busca_aberta({}) == []
    assert "modalidade: remoto, híbrido ou presencial" in prompts[0]


def test_busca_aberta_desabilitada_nao_chama_claude(monkeypatch):
    monkeypatch.setattr(web, "claude_json", lambda *a, **k: pytest.fail("não devia chamar"))
    assert web.busca_aberta({"habilitada": False}, {"cargos": "x"}) == []


def test_busca_aberta_erro_do_claude_devolve_vazio(monkeypatch):
    def falha(*a, **k):
        raise ErroLLM("caiu")

    monkeypatch.setattr(web, "claude_json", falha)
    assert web.busca_aberta({}, {}) == []
