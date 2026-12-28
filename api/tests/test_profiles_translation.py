"""The profile in another language, line by line (app.modules.profiles.translation)."""

from __future__ import annotations

from datetime import date
from typing import Any

import pytest

from app.modules import profiles, resumes
from tests.conftest import CATALOG
from tests.test_resumes_stories import DICTIONARY

TODAY = date(2026, 12, 15)
PROFILE: dict[str, Any] = {
    "contatos": {"nome": "Ana Lima", "cidade": "Recife"},
    "resumo": "Engenheira de dados, com Python.\nGosto de café.",
    "skills": [{"categoria": "Dados", "itens": "Python, Airflow"}],
    "experiencias": [
        {
            "empresa": "Acme Dados",
            "cargo": "Engenheira de dados",
            "periodo": "2022 - atual",
            "local": "Remoto",
            "conquistas": [
                {
                    "contexto": "A carga demorava",
                    "resultado": "Reduzi a carga",
                    "metrica": "de 3 h para 20 min",
                    "acao": "reescrevendo as consultas",
                    "tecnologias": ["Python"],
                },
                "Migrei 40 pipelines para o Airflow",
            ],
        },
        {"empresa": "Beta", "cargo": "Engenheira de dados", "periodo": "2020 - 2022"},
    ],
    "formacao": [
        {"curso": "Computação", "instituicao": "UFPE", "periodo": "2016 - 2020", "status": "Concluído"}
    ],
    "certificacoes": ["AWS SAA"],
    "idiomas": [{"idioma": "Inglês", "nivel": "Avançado"}],
    "projetos": [{"nome": "Painel", "descricao": "Painel de vendas", "link": "https://x.example"}],
}
ENGLISH = {
    "Engenheira de dados, com Python. Gosto de café.": "Data engineer, with Python. I like coffee.",
    "Dados": "Data",
    "Python, Airflow": "Python, Airflow",
    "Engenheira de dados": "Data engineer",
    "2022 - atual": "2022 - present",
    "Remoto": "Remote",
    "Reduzi a carga": "Reduced the load as planned",  # "as" is a word in Portuguese too
    "de 3 h para 20 min": "from 3 h to 20 min",
    "reescrevendo as consultas": "rewriting the queries",
    "Migrei 40 pipelines para o Airflow": "Migrated 40 pipelines to Airflow",
    "Computação": "Computer Science",
    "Concluído": "Completed",
    "AWS SAA": "AWS SAA",
    "Inglês": "English",
    "Avançado": "Advanced",
    "Painel": "Dashboard",
    "Painel de vendas": "Sales dashboard",
}
JOB = {"titulo": "Data Engineer", "empresa": "Gama", "requisitos": "Python, Airflow", "idioma": "en"}


def test_the_lines_to_translate_without_repeats() -> None:
    lines = profiles.source_lines(PROFILE)
    assert list(lines) == list(ENGLISH)  # no name, company, institution, link, context, tag or bare years
    assert lines["reescrevendo as consultas"] == "acao"
    assert lines["Migrei 40 pipelines para o Airflow"] == "conquista"


def test_a_profile_is_translated_whole_or_not_at_all() -> None:
    p = profiles.translate(PROFILE, ENGLISH)
    assert p is not None
    assert p["resumo"] == "Data engineer, with Python. I like coffee."
    first, second = p["experiencias"]
    assert (first["empresa"], first["cargo"], first["periodo"]) == (
        "Acme Dados",
        "Data engineer",
        "2022 - present",
    )
    assert first["conquistas"][0]["contexto"] == "A carga demorava"
    assert (second["cargo"], second["periodo"]) == ("Data engineer", "2020 - 2022")
    assert p["formacao"][0]["instituicao"] == "UFPE"
    assert profiles.translate(PROFILE, {k: v for k, v in ENGLISH.items() if k != "Painel"}) is None


def test_the_engines_write_a_translated_profile_in_its_language() -> None:
    p = profiles.translate(PROFILE, ENGLISH)
    assert p is not None
    resume = resumes.build_resume_from_stories(p, JOB, DICTIONARY, CATALOG, "en")
    assert resume["resumo"].endswith("I like coffee. Hands-on experience with Python and Airflow.")
    assert resume["experiencias"][0]["topicos"] == [
        "Reduced the load as planned from 3 h to 20 min, rewriting the queries with Python.",
        "Migrated 40 pipelines to Airflow",
    ]
    text = resumes.write_about_me(p, JOB, DICTIONARY, CATALOG, TODAY, written="en")
    assert text == (
        "I am a data engineer, with Python. At Acme Dados, I reduced the load as planned from 3 h to 20 min, "
        "rewriting the queries with Python. I also migrated 40 pipelines to Airflow. "
        "I would like to bring this experience to the Data Engineer role at Gama."
    )


@pytest.mark.parametrize(("language", "other"), [("pt", "en"), ("en", "pt")])
def test_other_language(language: str, other: str) -> None:
    assert profiles.other_language(language) == other


@pytest.mark.parametrize(
    ("source", "text"),
    [
        ("1.735 reenvios e 9,8 s", "1,735 resends and 9.8 s"),
        ("Agentes de IA", "AI Agents"),  # the dictionary knows both names
        ("servidores MCP", "MCP servers"),
        ("painéis em Power BI", "Power BI dashboards"),  # a word, not a technology that was added
        ("Modelagem de Dados, SQL Avançado", "Data Modeling, Advanced SQL"),  # cognates
        ("KPIs e Orquestração", "KPI tracking and orchestration"),
    ],
)
def test_a_faithful_translation(source: str, text: str) -> None:
    assert profiles.faithful(source, text, DICTIONARY)


@pytest.mark.parametrize(
    ("source", "text"),
    [
        ("Reduzi a carga", " "),
        ("Reduzi 40% da carga", "Reduced 45% of the load"),
        ("Reduzi 40% da carga", "Reduced the load"),
        ("Carga em Python", "Load in Python and Kafka"),
        ("Carga em Python e Kafka", "Load in Python"),
    ],
)
def test_a_translation_that_changes_a_fact_is_refused(source: str, text: str) -> None:
    assert not profiles.faithful(source, text, DICTIONARY)
