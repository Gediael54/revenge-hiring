"""Engines in the pipeline: enrich_without_ai, the "ai" switches in processar/triage/manual requests, and the
reduced Claude calls (enriquecer(skip=...), write_parts)."""
import json
from datetime import date
from pathlib import Path

import pytest
import yaml

from falsos import LeitorDoCatalogo, bloquear_rede, perfil_engines, perfil_estruturado, vaga  # noqa: F401
from vagas import __main__ as m
from vagas import enriquecer as enr
from vagas import engines
from vagas.enriquecer import SCHEMA, VagaEnriquecida
from app.shared.claude import ClaudeError
from vagas.perfis import Perfil

pytestmark = pytest.mark.usefixtures("bloquear_rede")

FIX = Path(__file__).parent / "fixtures" / "engines"
PT_JOB = (FIX / "vaga_pt_dados.txt").read_text(encoding="utf-8")
EN_JOB = (FIX / "vaga_en_ai.txt").read_text(encoding="utf-8")
ALL_AI = dict(m.AI_DEFAULTS)


def _job(title="Engenheiro(a) de Dados Pleno", text=PT_JOB, url="https://acme.example/1", **kw):
    return vaga(title, company=kw.pop("empresa", "Acme"), url=url, description=text, **kw)


def _claude_data(**kw):
    d = {k: "da IA" for k in SCHEMA["properties"]}
    d.update(aderente=True, vaga_aberta=True, idioma="pt", frente="Engenharia de Dados", titulo="Eng IA", empresa="Acme",
             requisitos="Python, Airflow", atividades="pipelines", curriculo={"nome": "IA"})
    d.update(kw)
    return d


@pytest.fixture
def claude(monkeypatch):
    """Fake enriquecer and write_parts in __main__, recording every call."""
    calls = {"enriquecer": [], "write_parts": []}

    def fake_enriquecer(v, texto, pref, skip=frozenset()):
        calls["enriquecer"].append((v.title, frozenset(skip)))
        return VagaEnriquecida(v, {k: x for k, x in _claude_data().items() if k not in skip})

    def fake_write_parts(v, texto, pref, parts, fields):
        calls["write_parts"].append((v.title, frozenset(parts), fields["titulo"]))
        return {k: {"nome": "IA"} if k == "curriculo" else "Sobre mim da IA" for k in parts}

    monkeypatch.setattr(m, "enriquecer", fake_enriquecer)
    monkeypatch.setattr(m, "write_parts", fake_write_parts)
    return calls


# ---------------- enrich_without_ai ----------------

def test_enrich_without_ai_returns_the_full_contract():
    e = engines.enrich_without_ai(_job(), perfil_engines(), today=date(2026, 12, 15))
    d = e.dados
    assert set(SCHEMA["required"]) <= set(d)
    assert d["aderente"] is True and d["vaga_aberta"] is True and d["motivo"].startswith("Nota ")
    assert d["curriculo"]["nome"] == "Maria Exemplo" and "SaúdeTech" not in d["sobre_mim"]
    linha = m.linha_banco("p1", e)  # the rest of the pipeline accepts it
    assert linha["status"] == "Nova" and linha["curriculo"] is d["curriculo"]


def test_enrich_without_ai_requires_something_to_write_from():
    with pytest.raises(engines.MissingBase, match="p1"):
        engines.enrich_without_ai(_job(), perfil_engines(structured=None))
    with pytest.raises(engines.MissingBase):
        engines.enrich_without_ai(_job(), perfil_engines(structured={"contatos": {"nome": "Só nome"}}))


def test_enrich_without_ai_not_matching_job():
    e = engines.enrich_without_ai(_job("Desenvolvedor Front-end", "Requisitos:\n- React"), perfil_engines())
    assert e.dados["aderente"] is False
    assert m.linha_banco("p1", e)["status"] == "Não aderente"


# ---------------- settings ----------------

def test_ai_settings_and_threshold_defaults():
    assert m.ai_settings({}) == ALL_AI
    assert m.ai_settings({"ai": {"enrichment": False, "resume": 0, "unknown": False}}) == {
        "decision": True, "triage": True, "enrichment": False, "about_me": True, "resume": False,
        "fallback": True}
    assert m.match_threshold({}) == engines.DEFAULT_THRESHOLD
    assert m.match_threshold({"engines": {"match_threshold": "40"}}) == 40


def test_repository_config_leaves_claude_only_what_the_engines_cannot_write():
    """The engines decide and read the job's fields (2026-12-21) and write the resume and the "Sobre Mim"
    (2026-12-23); Claude writes only the jobs of the fallback."""
    cfg = yaml.safe_load((m.RAIZ / "config" / "fontes.yaml").read_text(encoding="utf-8"))
    expected = {**ALL_AI, "decision": False, "triage": False, "enrichment": False, "about_me": False, "resume": False}
    assert m.ai_settings(cfg) == expected and m.match_threshold(cfg) == 25


def test_with_decision_off_the_engine_overrides_claudes_verdict(monkeypatch):
    p = perfil_engines()
    job = vaga("Desenvolvedor Front-end", description="Requisitos:\n- React")
    monkeypatch.setattr(m, "enriquecer", lambda *a, **kw: VagaEnriquecida(
        job, {"aderente": True, "vaga_aberta": True, "motivo": "Claude gostou"}))
    e = m.enrich_job(p, job, {**ALL_AI, "decision": False}, engines.MatchSettings())
    assert e.dados["aderente"] is False and e.dados["match_rule"] == "unwanted_title"
    assert e.dados["motivo"].startswith("Nota") and isinstance(e.dados["match_score"], int)
    # with decision on, Claude's verdict stays
    assert m.enrich_job(p, job, ALL_AI, engines.MatchSettings()).dados["motivo"] == "Claude gostou"


def test_with_decision_off_triage_uses_the_engine_even_if_triage_is_on(monkeypatch):
    p = perfil_engines()
    monkeypatch.setattr(m.triagem, "triar", lambda *a: (_ for _ in ()).throw(AssertionError("Claude called")))
    selecao = {p.id: [vaga("Desenvolvedor Front-end", description="Requisitos:\n- React")]}
    resultados = {p.id: m.Resultado(p)}
    m.triar_selecao(selecao, [p], resultados, {**ALL_AI, "decision": False}, engines.MatchSettings())
    assert selecao[p.id] == [] and resultados[p.id].descartadas[0].dados["match_rule"] == "unwanted_title"


# ---------------- enrich_job: which engine per step ----------------

def test_all_ai_is_the_single_claude_call(claude):
    e = m.enrich_job(perfil_engines(), _job(), ALL_AI)
    assert claude["enriquecer"] == [("Engenheiro(a) de Dados Pleno", frozenset())] and claude["write_parts"] == []
    assert e.dados["sobre_mim"] == "da IA"


def test_all_engines_never_calls_claude(claude):
    ai = {"triage": False, "enrichment": False, "about_me": False, "resume": False}
    e = m.enrich_job(perfil_engines(), _job(), ai)
    assert claude == {"enriquecer": [], "write_parts": []}
    assert e.dados["curriculo"]["nome"] == "Maria Exemplo" and e.dados["sobre_mim"].startswith("Sou engenheira de dados")


def test_engine_fields_and_resume_with_ai_only_for_about_me(claude):
    ai = {**ALL_AI, "enrichment": False, "resume": False}
    e = m.enrich_job(perfil_engines(), _job(), ai)
    assert claude["enriquecer"] == []
    assert claude["write_parts"] == [("Engenheiro(a) de Dados Pleno", frozenset({"sobre_mim"}), "Engenheiro(a) de Dados Pleno")]
    assert e.dados["sobre_mim"] == "Sobre mim da IA" and e.dados["curriculo"]["nome"] == "Maria Exemplo"
    assert e.dados["salario"] == "R$ 9.000 a R$ 12.000 por mês"  # fields from the engines


def test_engine_fields_skip_claude_for_jobs_that_do_not_match_unless_manual(claude):
    ai = {**ALL_AI, "enrichment": False}
    front = _job("Desenvolvedor Front-end", "Requisitos:\n- React")
    e = m.enrich_job(perfil_engines(), front, ai)
    assert claude["write_parts"] == [] and e.dados["aderente"] is False
    m.enrich_job(perfil_engines(), front, ai, manual=True)
    assert claude["write_parts"] == [("Desenvolvedor Front-end", frozenset({"sobre_mim", "curriculo"}), "Desenvolvedor Front-end")]


def test_claude_failure_in_write_parts_keeps_the_engine_text(claude, monkeypatch, caplog):
    def broken(*a):
        raise ClaudeError("fora do ar")

    monkeypatch.setattr(m, "write_parts", broken)
    e = m.enrich_job(perfil_engines(), _job(), {**ALL_AI, "enrichment": False})
    assert e.dados["sobre_mim"].startswith("Sou engenheira de dados") and "keeping the engines' version" in caplog.text
    assert "[p1]" in caplog.text  # the profile's code, never the person's name: run logs are public


def test_ai_fields_with_engine_resume_and_about_me(claude):
    ai = {**ALL_AI, "about_me": False, "resume": False}
    e = m.enrich_job(perfil_engines(), _job(), ai)
    assert claude["enriquecer"] == [("Engenheiro(a) de Dados Pleno", frozenset({"sobre_mim", "curriculo"}))]
    assert e.dados["salario"] == "da IA"  # fields from Claude
    assert e.dados["curriculo"]["nome"] == "Maria Exemplo" and e.dados["sobre_mim"].startswith("Sou engenheira de dados")


def test_ai_fields_with_engine_resume_only(claude):
    e = m.enrich_job(perfil_engines(), _job(), {**ALL_AI, "resume": False})
    assert claude["enriquecer"] == [("Engenheiro(a) de Dados Pleno", frozenset({"curriculo"}))]
    assert e.dados["sobre_mim"] == "da IA" and e.dados["curriculo"]["nome"] == "Maria Exemplo"


def test_profile_the_engines_cannot_read_falls_back_to_claude(claude, caplog):
    caplog.set_level("INFO")
    ai = {"triage": False, "enrichment": False, "about_me": False, "resume": False}
    e = m.enrich_job(perfil_engines(structured=None), _job(), ai)
    assert claude["enriquecer"] == [("Engenheiro(a) de Dados Pleno", frozenset())]
    assert e.dados["sobre_mim"] == "da IA" and "nothing the engines can read" in caplog.text


TEXT_PROFILE = """Contatos | Nome | Ana Exemplo
Resumo | Engenheira de dados, com Python e Airflow
Skills | Dados | Python, Airflow, SQL
Experiência | Acme Dados | Engenheira de dados | 2022 - atual | Reduziu a carga de 3 h para 20 min com Python"""
ENGINES = {"decision": False, "triage": False, "enrichment": False, "about_me": False, "resume": False, "fallback": True}


def test_a_text_only_profile_is_read_by_rules_and_written_without_claude(claude):
    p = perfil_engines(structured=None, texto=TEXT_PROFILE)
    e = m.enrich_job(p, _job(), ENGINES)
    assert claude == {"enriquecer": [], "write_parts": []}
    assert e.dados["curriculo"]["nome"] == "Ana Exemplo" and "competencias_vaga" in e.dados
    assert e.dados["sobre_mim"].startswith("Sou engenheira de dados, com Python e Airflow. Na empresa Acme Dados, reduzi a carga")
    assert p.structured is None  # the match decision still reads the text


def test_claude_writes_what_the_engines_cannot(claude):
    both = frozenset({"sobre_mim", "curriculo"})
    english = _job("Senior AI Engineer", EN_JOB)
    short = _job("Engenheiro de Dados", "Vaga de dados com Python e Airflow.")
    for job in (english, short):
        e = m.enrich_job(perfil_engines(), job, ENGINES)
        assert e.dados["sobre_mim"] == "Sobre mim da IA"
    assert [x[1] for x in claude["write_parts"]] == [both, both]
    m.enrich_job(perfil_engines(), english, {**ENGINES, "fallback": False})
    m.enrich_job(perfil_engines(), _job(), ENGINES)  # in the profile's language, with a whole description
    assert len(claude["write_parts"]) == 2 and claude["enriquecer"] == []


# ---------------- processar, triage and manual requests ----------------

def test_processar_with_engines_sorts_matching_and_not_matching(claude):
    p = perfil_engines()
    boa, ruim = _job(url="https://a/1"), _job("Desenvolvedor Front-end", "Requisitos:\n- React", url="https://a/2")
    resultados = {"p1": m.Resultado(p)}
    ai = {"triage": False, "enrichment": False, "about_me": False, "resume": False}
    m.processar([(p, boa), (p, ruim)], resultados, ai, engines.MatchSettings())
    r = resultados["p1"]
    assert [e.vaga for e in r.aceitas] == [boa] and [e.vaga for e in r.descartadas] == [ruim]
    assert claude == {"enriquecer": [], "write_parts": []}


def test_triage_with_engines_does_not_call_haiku(monkeypatch):
    monkeypatch.setattr(m.triagem, "triar", lambda *a: pytest.fail("Haiku must not be called"))
    p = perfil_engines()
    boa, ruim = _job(url="https://a/1"), _job("Desenvolvedor Front-end", "Requisitos:\n- React", url="https://a/2")
    selecao, resultados = {"p1": [boa, ruim]}, {"p1": m.Resultado(p)}
    m.triar_selecao(selecao, [p], resultados, {**ALL_AI, "triage": False}, engines.MatchSettings())
    assert selecao["p1"] == [boa]
    (d,) = resultados["p1"].descartadas
    assert "não quer (front-end)" in d.dados["motivo"] and d.dados["curriculo"] is None


def test_triage_with_ai_setting_still_uses_haiku(monkeypatch):
    seen = []
    monkeypatch.setattr(m.triagem, "triar", lambda vagas, pref: seen.append(len(vagas)) or {0: (True, "")})
    p = perfil_engines()
    m.triar_selecao({"p1": [_job()]}, [p], {"p1": m.Resultado(p)}, ALL_AI, engines.MatchSettings())
    assert seen == [1]


def test_manual_requests_follow_the_switch(claude):
    from test_main import BancoFalso, _pedido

    banco = BancoFalso(pedidos=[_pedido(1, titulo="Desenvolvedor Front-end", descricao="Requisitos:\n- React")])
    ai = {"triage": True, "enrichment": False, "about_me": False, "resume": False, "fallback": False}
    assert m.processar_pedidos(banco, {"p1": perfil_engines()}, ai, engines.MatchSettings()) == 1
    (linha,) = banco.inseridas
    assert linha["status"] == "Nova" and linha["curriculo"]["nome"] == "Maria Exemplo"
    assert claude == {"enriquecer": [], "write_parts": []}


def test_main_seco_with_json_profile_and_engines_only(tmp_path, monkeypatch):
    cfg = {"filtro": {"incluir": "(dados)", "excluir": "(estagio)", "localizacao_ok": "(brasil)", "dias_max": 7},
           "preferencias": {"cargos": "Engenheiro de Dados", "modalidades": ["Remoto"], "salario_minimo": 3000},
           "ai": {"triage": False, "enrichment": False, "about_me": False, "resume": False}}
    config = tmp_path / "fontes.yaml"
    config.write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    perfil = tmp_path / "perfil.json"
    perfil.write_text(json.dumps(perfil_estruturado(), ensure_ascii=False), encoding="utf-8")
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    monkeypatch.setattr(m, "coletar", lambda *a: [_job(url="https://boa/1", location="Brasil")])
    monkeypatch.setattr(m, "enriquecer", lambda *a, **k: pytest.fail("no Claude"))
    monkeypatch.setattr(m.triagem, "triar", lambda *a: pytest.fail("no Haiku"))
    import vagas.banco
    monkeypatch.setattr(vagas.banco, "Banco", LeitorDoCatalogo)
    pdfs = []
    monkeypatch.setattr(m.curriculo_pdf, "gerar", lambda cv, idioma, destino: pdfs.append(cv["nome"]))

    saida = tmp_path / "saida"
    assert m.main(["--config", str(config), "--saida", str(saida), "--seco", "--perfil", str(perfil)]) == 0
    (linha,) = json.loads((saida / "local" / "linhas.json").read_text(encoding="utf-8"))
    assert linha["status"] == "Nova" and linha["salario"] == "R$ 9.000 a R$ 12.000 por mês"
    assert pdfs == ["Maria Exemplo"]


# ---------------- reduced Claude calls ----------------

def test_enriquecer_skip_removes_parts_from_the_schema(monkeypatch):
    seen = {}

    def fake(prompt, schema, **kw):
        seen.update(prompt=prompt, schema=schema, kw=kw)
        return {"ok": True}

    monkeypatch.setattr(enr, "claude_json", fake)
    enr.enriquecer(_job(), "perfil", {}, skip={"curriculo"})
    assert "curriculo" not in seen["schema"]["properties"] and "curriculo" not in seen["schema"]["required"]
    assert "sobre_mim" in seen["schema"]["required"] and "NÃO escreva: curriculo" in seen["prompt"]
    assert SCHEMA["properties"]["curriculo"]  # the shared schema is untouched


def test_write_parts_asks_only_for_the_given_parts(monkeypatch):
    seen = {}

    def fake(prompt, schema, **kw):
        seen.update(prompt=prompt, schema=schema, kw=kw)
        return {"sobre_mim": "x"}

    monkeypatch.setattr(enr, "claude_json", fake)
    fields = engines.extract_fields(_job()).as_contract()
    assert enr.write_parts(_job(text="curta"), "perfil", None, {"sobre_mim", "outra"}, fields) == {"sobre_mim": "x"}
    assert seen["schema"]["required"] == ["sobre_mim"] and list(seen["schema"]["properties"]) == ["sobre_mim"]
    assert "escreva só: sobre_mim" in seen["prompt"] and "frente: Engenharia de Dados" in seen["prompt"]
    assert seen["kw"]["tools"] == ["WebFetch"] and seen["kw"]["system"] is enr.SISTEMA


# ---------------- Perfil carries the structured profile ----------------

def test_perfil_from_db_carries_perfil_estruturado():
    filtro = {"incluir": "(dados)", "excluir": "(x)", "localizacao_ok": "(brasil)"}
    p = Perfil.do_banco({"id": "p", "nome": "Ana", "perfil_estruturado": {"resumo": "oi"}}, filtro)
    assert p.structured == {"resumo": "oi"}
    assert Perfil.do_banco({"id": "p", "nome": "Ana", "perfil_estruturado": None}, filtro).structured is None
    assert Perfil.local("t", {"filtro": filtro}).structured is None


# ---------------- competencias_vaga on every path ----------------

def test_competencias_vaga_on_the_claude_path_and_in_the_db_row(claude):
    e = m.enrich_job(perfil_engines(), _job(), ALL_AI)
    assert e.dados["competencias_vaga"][0] == {"nome": "Python", "tem": True}
    assert m.linha_banco("p1", e)["competencias_vaga"] is e.dados["competencias_vaga"]
    # text-only profile: matched against the free text
    e = m.enrich_job(perfil_engines(structured=None, texto="Sei Airflow"), _job(), ALL_AI)
    assert {"nome": "Airflow", "tem": True} in e.dados["competencias_vaga"]
    assert {"nome": "Python", "tem": False} in e.dados["competencias_vaga"]


def test_competencias_vaga_from_the_engines():
    e = engines.enrich_without_ai(_job(), perfil_engines())
    assert {"nome": "Delta Lake", "tem": False} in e.dados["competencias_vaga"]
    assert all(set(x) == {"nome", "tem"} for x in e.dados["competencias_vaga"])


def test_linha_banco_without_competencias_vaga_sends_none():
    e = VagaEnriquecida(_job(), _claude_data())
    assert m.linha_banco("p1", e)["competencias_vaga"] is None


def test_ai_fields_with_engine_about_me_only(claude):
    e = m.enrich_job(perfil_engines(), _job(), {**ALL_AI, "about_me": False})
    assert claude["enriquecer"] == [("Engenheiro(a) de Dados Pleno", frozenset({"sobre_mim"}))]
    assert e.dados["curriculo"] == _claude_data()["curriculo"]  # resume from Claude
    assert e.dados["sobre_mim"].startswith("Sou engenheira de dados")
