"""The "Sobre Mim" text (app.modules.resumes.about)."""

from __future__ import annotations

from datetime import date
from typing import Any

import pytest

from app.modules import profiles, resumes
from app.modules.resumes.about import MAX_CHARS, first_person, job_title
from tests.conftest import CATALOG
from tests.test_resumes_stories import DICTIONARY

TODAY = date(2026, 12, 15)
FIRST = "Sou engenheira de dados, com Python e SQL."
CLOSING = "Quero levar essa experiência para a vaga de Dev na empresa Acme."


def _about(requirements: str = "", *experiences: dict[str, Any], **profile: object) -> str:
    base = profiles.normalize({"experiencias": list(experiences), **profile})
    job = {"titulo": "Dev", "empresa": "Acme", "requisitos": requirements}
    return resumes.write_about_me(base, job, DICTIONARY, CATALOG, TODAY)


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("Reduziu o custo e acabou com os alertas", "reduzi o custo e acabei com os alertas"),
        ("Migrou a base", "migrei a base"),
        ("Pagou a dívida", "paguei a dívida"),
        ("Trocou o cache", "troquei o cache"),
        ("Começou o projeto", "comecei o projeto"),
        ("Desenvolveu APIs", "desenvolvi APIs"),
        ("Construiu a carga", "construí a carga"),
        ("Fez a carga", "fiz a carga"),
        ("Está tirando do RPA 150 pedidos", "estou tirando do RPA 150 pedidos"),
        ("Automatizou", "automatizei"),
        ("Reduzi o custo e o time ficou", "Reduzi o custo e o time ficou"),
        ("Museu digital em Go", "Museu digital em Go"),
        ("API de agenda", "API de agenda"),
    ],
)
def test_first_person(line: str, expected: str) -> None:
    assert first_person(line) == expected


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Data Engineer, Senior (full remote) | Acme", "Data Engineer, Senior"),
        ("Engenheiro(a) de Dados", "Engenheiro(a) de Dados"),
        (" (Remoto)", "(Remoto)"),
    ],
)
def test_job_title(title: str, expected: str) -> None:
    assert job_title(title) == expected


@pytest.mark.parametrize(
    ("summary", "opening"),
    [
        ("Engenheira de dados, com Python e SQL. Gosto de café.", FIRST),
        ("Profissional com 3 anos em dados", "Sou profissional com 3 anos em dados."),
        ("Atuo com dados há 3 anos.", "Atuo com dados há 3 anos."),
        ("Experiência em dados e BI", "Tenho experiência em dados e BI."),
        ("Backend engineer with Go", "I am a backend engineer with Go."),
        ("Analyst with SQL", "I am an analyst with SQL."),
    ],
)
def test_the_opening_is_the_persons_own_summary(summary: str, opening: str) -> None:
    text = _about(resumo=summary)
    closing = (
        CLOSING
        if "I am" not in opening
        else ("I would like to bring this experience to the Dev role at Acme.")
    )
    assert text == f"{opening} {closing}"


def test_a_long_summary_ends_at_a_comma_outside_parentheses() -> None:
    tools = ", ".join(f"ferramenta{i}" for i in range(40))
    text = _about(resumo=f"Engenheira de dados, com Python ({tools})")
    assert text == f"Sou engenheira de dados. {CLOSING}"
    assert "…" in _about(resumo="Engenheira de dados " + "muito " * 60)


def test_without_a_summary_the_latest_role_opens() -> None:
    dev = {"empresa": "Beta", "cargo": "Dev", "periodo": "2020 - 2024"}
    assert _about("", dev) == (
        f"Atuo como Dev na empresa Beta e somo 4 anos de experiência em tecnologia. {CLOSING}"
    )
    assert _about("", {"cargo": "Dev"}) == f"Atuo como Dev. {CLOSING}"
    assert (
        _about("", {"empresa": "Beta"}, resumo="Falo de dados") == CLOSING
    )  # nothing is claimed for the person


def test_the_achievements_that_show_the_job_in_the_first_person() -> None:
    a = {"empresa": "Beta", "conquistas": ["Organizou eventos", "Reduziu a carga com Python; o resto ficou"]}
    b = {"empresa": "Gama", "conquistas": ["API de agenda com Kafka"]}
    text = _about("Python, Kafka, Docker", a, b, resumo="Engenheira de dados", skills=[{"itens": "Docker"}])
    assert text == (
        "Sou engenheira de dados. Na empresa Beta, reduzi a carga com Python. "
        "Entre as minhas entregas na empresa Gama: API de agenda com Kafka. "
        f"Do que a vaga pede, também trabalho com Docker. {CLOSING}"
    )


def test_two_lines_of_one_company_and_lines_without_company() -> None:
    lines = ["Migrou a base para PostgreSQL", "Carga em Python"]
    assert "Na empresa Beta, migrei a base para PostgreSQL. Outra entrega: Carga em Python." in _about(
        "PostgreSQL, Python", {"empresa": "Beta", "conquistas": lines}
    )
    story = {"resultado": "Migrei o monólito para produção", "tecnologias": ["Go"]}
    alone = _about("Go, Python", {"cargo": "", "conquistas": [story, "Reduziu a carga em Python"]})
    assert alone.startswith("Migrei o monólito para produção, usando Go. ")
    assert "Entre as minhas entregas: Painel de vendas." in _about(
        "", {"cargo": "", "conquistas": ["Painel de vendas"]}
    )


def test_an_english_profile_gives_english() -> None:
    e = {"empresa": "Beta", "conquistas": ["Reduced load time by 40% using Python", "Built APIs using Go"]}
    text = _about("Python, Go, Kafka", e, resumo="Data engineer", skills=[{"itens": "Kafka"}])
    assert text == (
        "I am a data engineer. At Beta, I reduced load time by 40% using Python. I also built APIs using Go. "
        "Of what the job asks, I also work with Kafka. "
        "I would like to bring this experience to the Dev role at Acme."
    )


def test_the_text_never_passes_the_limit() -> None:
    long = "Reescreveu a carga em Python " + "com cuidado " * 100
    text = _about("Python, Go", {"empresa": "Beta", "conquistas": [long, "Criou APIs em Go"]}, resumo="Dev")
    assert len(text) <= MAX_CHARS and "…" in text and text.endswith(CLOSING)
    fits = "Reescreveu a carga em Python " + "com cuidado " * 40
    both = {"empresa": "Beta", "conquistas": [fits + "sempre", fits + "em Go"]}
    text = _about("Python, Go, Docker", both, resumo="Dev", skills=[{"itens": "Docker"}])
    assert text.count("reescrevi") == 1  # there is no room for the second line, and it is not cut
