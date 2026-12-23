"""The search box as a database query (app.modules.jobs.search): the same as the site's databaseQuery for
every recorded input (tests/fixtures/search_query_parity.json)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from app.modules.jobs import search_query
from app.modules.jobs.search import matcher

CASES = json.loads(
    (Path(__file__).parent / "fixtures" / "search_query_parity.json").read_text(encoding="utf-8")
)


@pytest.mark.parametrize("case", CASES, ids=[str(i) for i in range(len(CASES))])
def test_same_query_as_the_site(case: dict[str, Any]) -> None:
    assert search_query(case["args"][0]) == case["output"]


# ------------------------------------------------------------------ the whole query, over each job
ITAU = {
    "titulo": "Engenheiro de Dados Sênior",
    "empresa": "Itaú",
    "localizacao": "São Paulo",
    "tipo": "Remoto",
    "requisitos": "Python, Airflow, SQL",
    "origem": "Gupy",
    "contrato": "CLT",
}
NUBANK = {
    "titulo": "Backend Engineer",
    "empresa": "Nubank",
    "tipo": "Híbrido",
    "requisitos": "Go, Kafka",
    "salario": "R$ 12 mil",
}
INTERN = {"titulo": "Estágio em Dados", "empresa": "Outra", "requisitos": "Python", "origem": "Gupy"}


@pytest.mark.parametrize(
    ("query", "companies"),
    [
        ("PYTHON airflow", "Itaú"),
        ("python AND sql", "Itaú"),
        ("python e sql", "Itaú"),
        ("itau", "Itaú"),
        ("kafka OR airflow", "Itaú Nubank"),
        ("kafka ou airflow", "Itaú Nubank"),
        ("kafka | airflow", "Itaú Nubank"),
        ("python -estágio", "Itaú"),
        ("python NOT estagio", "Itaú"),
        ("python não estágio", "Itaú"),
        ('"engenheiro de dados"', "Itaú"),
        ('"dados engenheiro"', ""),
        ("(go OR airflow) remoto", "Itaú"),
        ("NOT (python OR go)", ""),
        ("-(python OR go)", ""),  # a lone "-" is a term no job has
        ("empresa:nubank", "Nubank"),
        ("titulo:dados", "Itaú Outra"),
        ("fonte:gupy -titulo:estágio", "Itaú"),
        ('titulo:"backend engineer"', "Nubank"),
        ("local:remoto", "Itaú"),
        ("salario:mil", "Nubank"),
        ("cor:azul", ""),  # not a field: plain text
        # stray operators and parentheses
        ("(python", "Itaú Outra"),
        ("python) kafka", ""),
        ("python) OR kafka", "Itaú Nubank Outra"),
        ("OR python", "Itaú Outra"),
        ("python OR", "Itaú Outra"),
        ("python NOT", "Itaú Outra"),
        ("NOT OR kafka", "Nubank"),
        ('python titulo:""', "Itaú Outra"),
        ("dados engenheiro outra", ""),
    ],
)
def test_the_query_over_each_job(query: str, companies: str) -> None:
    test = matcher(query)
    assert test is not None
    assert " ".join(j["empresa"] for j in (ITAU, NUBANK, INTERN) if test(j)) == companies


@pytest.mark.parametrize("query", ["", "   ", ")", '""', "NOT", "()"])
def test_a_query_that_asks_for_nothing(query: str) -> None:
    assert matcher(query) is None
