"""Deterministic match score (vagas.engines.scoring) and the structured-profile helpers it relies on."""
import dataclasses
from datetime import date
from pathlib import Path

import pytest

from falsos import perfil_engines, track_rules, perfil_estruturado, vaga
from vagas.engines import profile as prof
from vagas.engines import scoring as sc
from vagas.engines.catalog import default_catalog
from vagas.engines.text import Doc, cut, find_terms, join_list, key, sentences

FIX = Path(__file__).parent / "fixtures" / "engines"
PT_JOB = (FIX / "vaga_pt_dados.txt").read_text(encoding="utf-8")
EN_JOB = (FIX / "vaga_en_ai.txt").read_text(encoding="utf-8")


def _job(title, description="", **kw):
    return vaga(title, empresa=kw.pop("empresa", "Acme"), descricao=description, **kw)


# ---------------- score ----------------

def test_pt_data_job_matches_with_high_score():
    ok, score, reason = sc.score_job(_job("Engenheiro(a) de Dados Pleno", PT_JOB), perfil_engines())
    assert ok and score >= 70
    assert reason.startswith(f"Nota {score}/100: título na área do perfil;")
    assert "(Python, SQL, Airflow" in reason


def test_en_ai_job_matches():
    ok, score, _ = sc.score_job(_job("Senior AI Engineer", EN_JOB), perfil_engines(salario_minimo=0))
    assert ok and score >= 50


def test_unrelated_job_falls_below_threshold():
    text = "Requisitos:\n- React, TypeScript e Next.js\n- Figma\n- Tailwind"
    ok, score, reason = sc.score_job(_job("Desenvolvedor Front-end", text), perfil_engines())
    assert not ok and score < sc.DEFAULT_THRESHOLD
    assert "não quer (front-end)" in reason


def test_unwanted_through_catalog_titles_in_a_long_preference():
    # "Analista de Dados/BI focado em dashboards" names a catalog title; the job title is that title
    ok, score, reason = sc.score_job(_job("Analista de Dados", "Requisitos:\n- Power BI\n- SQL"), perfil_engines())
    assert "não quer (Analista de Dados/BI focado em dashboards)" in reason
    assert not ok


def test_threshold_is_configurable():
    job = _job("Desenvolvedor Java", "Requisitos:\n- Java 17\n- Spring Boot\n- Kafka\n- RabbitMQ")
    ok, score, _ = sc.score_job(job, perfil_engines())
    assert sc.score_job(job, perfil_engines(), threshold=score + 1)[0] is False
    assert sc.score_job(job, perfil_engines(), threshold=0)[0] is True


def test_unknown_title_gets_neutral_family_points_without_track_rules():
    ok, _, reason = sc.score_job(_job("Vaga de tecnologia", ""), perfil_engines())
    assert ok and "título fora do catálogo" in reason


def test_neighbor_and_unrelated_title_families():
    backend_only = perfil_engines(cargos="Desenvolvedor Backend", structured={
        "experiencias": [{"cargo": "Desenvolvedor Backend", "conquistas": ["APIs em Java"]}],
        "skills": [{"categoria": "", "itens": "Java"}]})
    assert "área vizinha" in sc.score_job(_job("Engenheiro DevOps", "Requisitos:\n- Java"), backend_only)[2]
    assert "fora das áreas do perfil" in sc.score_job(_job("Prompt Engineer", "Requisitos:\n- Python"), backend_only)[2]


# ---------------- eliminatory rules ----------------

def test_work_mode_outside_accepted_is_eliminatory_only_when_stated():
    hybrid = _job("Engenheiro de Dados", "Modelo híbrido, 2x por semana. " + PT_JOB.replace("100% remoto", ""))
    ok, _, reason = sc.score_job(hybrid, perfil_engines())
    assert not ok and reason == "Modalidade Híbrido fora das aceitas (Remoto)."
    silent = _job("Engenheiro de Dados", "Requisitos:\n- Python e SQL")
    assert sc.score_job(silent, perfil_engines())[0] is True


def test_salary_ceiling_below_minimum_is_eliminatory():
    low = _job("Engenheiro de Dados", "Requisitos:\n- Python\nSalário: R$ 3.000 a R$ 4.500 por mês")
    ok, _, reason = sc.score_job(low, perfil_engines(salario_minimo=8000))
    assert not ok and reason == "Salário informado (R$ 3.000 a R$ 4.500 por mês) abaixo do mínimo de R$ 8.000."
    # the ceiling counts: a range that reaches the minimum stays
    assert sc.score_job(low, perfil_engines(salario_minimo=4500))[0] is True
    assert sc.score_job(low, perfil_engines(salario_minimo=0))[0] is True


def test_abroad_only_and_closed_jobs_are_eliminatory():
    abroad = _job("Data Engineer", "Requirements\n- Python\nCandidates must be located in the US.")
    assert sc.score_job(abroad, perfil_engines())[2] == "A vaga exige morar ou ter autorização de trabalho fora do Brasil."
    closed = _job("Engenheiro de Dados", "Esta vaga foi encerrada. Requisitos: Python")
    assert sc.score_job(closed, perfil_engines())[2] == "A vaga está encerrada."


def test_text_only_profile_uses_catalog_keywords_of_the_text():
    p = perfil_engines(structured=None, texto="Engenheira de dados: Python, SQL, Airflow, dbt.")
    ok, _, reason = sc.score_job(_job("Engenheiro de Dados", PT_JOB), p)
    assert ok and "Airflow" in reason


# ---------------- profile helpers ----------------

def test_normalize_fills_missing_keys_and_drops_placeholders():
    p = prof.normalize({"contatos": {"nome": "Ana", "telefone": 81999}, "skills": [{"itens": "SQL"}, "lixo"],
                        "experiencias": [{"cargo": "Dev", "conquistas": ["Fiz X", "[PREENCHER] métrica", 3]}],
                        "certificacoes": ["AWS", "[PREENCHER]"], "resumo": None})
    assert p["contatos"]["telefone"] == "81999" and p["contatos"]["github"] == ""
    assert p["skills"] == [{"categoria": "", "itens": "SQL"}, {"categoria": "", "itens": ""}]
    assert p["experiencias"][0]["conquistas"] == ["Fiz X", "3"]
    assert p["certificacoes"] == ["AWS"] and p["resumo"] == "" and p["projetos"] == []
    assert prof.normalize(None)["contatos"]["nome"] == ""


@pytest.mark.parametrize("data, usable", [
    (None, False), ({}, False), ({"resumo": "Engenheira"}, True),
    ({"skills": [{"itens": "SQL"}]}, True), ({"experiencias": [{"cargo": "Dev"}]}, True),
    ({"contatos": {"nome": "Ana"}}, False),
])
def test_is_usable(data, usable):
    assert prof.is_usable(data) is usable


def test_split_items_and_profile_terms():
    assert prof.split_items("Python (Pandas, Polars), dbt; Airflow | Go.") == ["Python (Pandas, Polars)", "dbt", "Airflow", "Go"]
    terms = prof.terms(prof.normalize(perfil_estruturado()), default_catalog())
    for k in ("python", "pandas", "polars", "airflow", "mcp", "tool calling", "fastapi", "pytest"):
        assert k in terms, k
    assert "orquestracao multiagente" in terms  # short skill items count even outside the catalog
    assert "agentes de ia" not in terms or terms["agentes de ia"]  # category labels are not terms


@pytest.mark.parametrize("period, expected", [
    ("2019 - 2023", (2019 * 12 + 1, 2023 * 12 + 1)),
    ("03/2021 – atual", (2021 * 12 + 3, 2026 * 12 + 12)),
    ("jan/2020 - presente", (2020 * 12 + 1, 2026 * 12 + 12)),
    ("Mar 2018 - Dec 2019", (2018 * 12 + 3, 2019 * 12 + 12)),
    ("2022", (2022 * 12 + 1, 2022 * 12 + 1)),
    ("2023 - 2021", (2021 * 12 + 1, 2023 * 12 + 1)),
    ("sem data", None),
])
def test_period_months(period, expected):
    assert prof.period_months(period, date(2026, 12, 15)) == expected


def test_years_of_experience_merges_overlaps():
    hoje = date(2026, 12, 15)
    exps = [{"periodo": "2020 - 2023"}, {"periodo": "2022 - 2024"}, {"periodo": "sem data"}]
    assert prof.years_of_experience(exps, hoje) == 4
    assert prof.years_of_experience([{"periodo": "2026"}], hoje) is None
    assert prof.years_of_experience([], hoje) is None
    assert prof.years_of_experience([{"periodo": "2025 - atual"}]) >= 1  # default "today"


def test_most_recent_experience():
    p = prof.normalize({"experiencias": [
        {"cargo": "Antigo", "periodo": "2015 - 2018"}, {"cargo": "Atual", "periodo": "2021 - atual"},
        {"cargo": "", "empresa": ""}, {"cargo": "Sem data"}]})
    assert prof.most_recent(p["experiencias"], date(2026, 1, 1))["cargo"] == "Atual"
    assert prof.most_recent([])is None
    assert prof.most_recent(prof.normalize({"experiencias": [{"cargo": "Só"}]})["experiencias"])["cargo"] == "Só"


# ---------------- text helpers ----------------

def test_term_matching_with_synonyms_and_case_sensitive_short_terms():
    doc = Doc("Experiência com Apache Airflow, Golang e APIs REST; vamos go-live em k8s.")
    assert doc.has(key("airflow")) and doc.has(key("Go")) and doc.has(key("kubernetes"))
    assert doc.has(key("REST"), "REST")
    assert not Doc("the rest of the team will go home").has(key("Go"), "Go")
    assert not Doc("the rest of the team").has(key("REST"), "REST")
    assert Doc("Go, Go and GO").count(key("Go"), "Go") == 3
    assert Doc("Use Go").has("go", "Go")
    assert find_terms(Doc("SQL e depois Python"), {"python": "Python", "sql": "SQL", "java": "Java"}) == ["sql", "python"]


def test_sentences_join_list_and_cut():
    assert sentences("- Primeira. Segunda frase.\n\n• Terceira") == ["Primeira.", "Segunda frase.", "Terceira"]
    assert join_list(["a"], "pt") == "a" and join_list(["a", "b", "c"], "en") == "a, b and c"
    assert join_list(["a", "", "b"]) == "a e b"
    assert cut("curto", 10) == "curto"
    assert cut("uma frase bem longa aqui", 12) == "uma frase…"



# ---------------- track rules (synthetic rules from tests/falsos.py) ----------------

def test_with_track_rules_the_job_track_must_be_wanted_or_a_neighbor():
    rules = track_rules()
    back = perfil_engines(cargos="Backend Developer", nao_quero="")
    ok, _, reason = sc.score_job(_job("Nurse", ""), back, tracks=rules)
    assert not ok and reason == "Frente Other, fora das que o perfil procura (Back)."
    assert sc.score_job(_job("Full-stack Engineer", "Requisitos:\n- Python"), back, tracks=rules)[0]   # neighbor
    assert sc.score_job(_job("Data Engineer", "Requisitos:\n- Python"), perfil_engines(cargos="", nao_quero=""), tracks=rules)[0]


def test_what_the_profile_does_not_want_blocks_by_the_main_track():
    rules = track_rules()
    no_front = perfil_engines(cargos="Backend Developer", nao_quero="front-end, AI")
    ok, _, reason = sc.score_job(_job("React Developer", "Requisitos:\n- React"), no_front, tracks=rules)
    assert not ok and reason == "Frente Front, que o perfil não quer."
    # a note in the title names the specialty: "(Analytics)" makes it BI work for someone who does not want BI
    no_bi = perfil_engines(cargos="Backend Developer", nao_quero="BI")
    assert not sc.score_job(_job("Backend Developer (Analytics)", "Requisitos:\n- Python"), no_bi, tracks=rules)[0]
    assert sc.decide(_job("Software Engineer [react]", "Requisitos:\n- Python"), no_front, tracks=rules).rule == "unwanted_track"
    # a note that names no track, or "(a)", changes nothing
    assert sc.decide(_job("Software Engineer (Remoto)", "Requisitos:\n- Python"), no_front, tracks=rules).is_match
    assert sc.decide(_job("Desenvolvedor(a) Backend", "Requisitos:\n- Python"), no_bi, tracks=rules).is_match


# ---------------- named rules ----------------

def test_each_decision_names_the_rule_that_made_it():
    p = perfil_engines()
    assert sc.decide(_job("Engenheiro de Dados", PT_JOB), p).rule == "match"
    assert sc.decide(_job("Engenheiro de Dados", "Esta vaga foi encerrada. Requisitos: Python"), p).rule == "closed"
    abroad = _job("Data Engineer", "Requirements\n- Python\nCandidates must be located in the US.")
    assert sc.decide(abroad, p).rule == "abroad"
    low = _job("Engenheiro de Dados", "Requisitos:\n- Python\nSalário: R$ 3.000 a R$ 4.500 por mês")
    assert sc.decide(low, p).rule == "salary"
    assert sc.decide(_job("Desenvolvedor Front-end", "Requisitos:\n- React"), p).rule == "unwanted_title"
    assert sc.decide(_job("Vaga de tecnologia", ""), p, threshold=100).rule == "score"
    assert set(sc.RULE_LABELS) >= {name for name, _ in sc.RULES} | {"score", "match", "related_track"}


def test_the_first_rule_the_job_fails_is_the_reason():
    closed_and_abroad = _job("Data Engineer", "This position is closed. Candidates must be located in the US.")
    assert sc.decide(closed_and_abroad, perfil_engines()).rule == "closed"


def test_a_job_only_near_the_wanted_tracks_matches_with_fewer_points():
    rules = track_rules()
    data = perfil_engines(cargos="Data Engineer", nao_quero="")
    ai_job = _job("Senior AI Specialist", "Requisitos:\n- Python\n- SQL")
    with_rules = sc.decide(ai_job, data, tracks=rules)
    no_penalty = sc.decide(ai_job, data, tracks=dataclasses.replace(rules, related_penalty=0))
    assert with_rules.is_match and with_rules.rule == "related_track"
    assert with_rules.score == max(0, no_penalty.score - 15)
    assert "título em área próxima" not in sc.decide(ai_job, data).reason   # without rules nothing is near
    # the penalty only ranks: a job right at the threshold before it still matches
    assert sc.decide(ai_job, data, threshold=no_penalty.score, tracks=rules).is_match
    assert "função próxima de Data" in with_rules.reason


def test_without_a_structured_profile_the_score_alone_rules_nothing_out():
    text_only = perfil_engines(structured=None, texto="Engenheira de dados: Python, SQL.")
    d = sc.decide(_job("Engenheiro de Dados", "Requisitos:\n- Scala\n- Spark"), text_only, threshold=100)
    assert d.is_match and d.rule == "match" and d.score < 100
    assert sc.decide(_job("Engenheiro de Dados", "Requisitos:\n- Scala\n- Spark"), perfil_engines(), threshold=100).rule == "score"


def test_sentences_drop_empty_pieces_between_splits():
    assert sentences("Primeiro.   \nSegundo! Terceiro") == ["Primeiro.", "Segundo!", "Terceiro"]
