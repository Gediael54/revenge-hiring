"""The search box in plain words (app.modules.jobs.sentence), with the words the migration seeds."""

from __future__ import annotations

from typing import Any

import pytest

from app.modules.jobs.sentence import read_sentence, search_words
from tests.listing_seed import seeded_listing_rows, seeded_search_words

ROWS = seeded_search_words()
WORDS = search_words(ROWS)


@pytest.mark.parametrize(
    ("text", "query", "wanted", "unwanted"),
    [
        (
            "vagas remotas de python sem estágio no itaú",
            "python itaú",
            {"work_mode": {"Remoto"}},
            {"level": {"Estágio"}},
        ),
        (
            "Engenheiro de Dados, sênior, CLT",
            "Engenheiro Dados",
            {"level": {"Sênior"}, "contract": {"CLT"}},
            {},
        ),
        ("python ou go em recife", "(python OR go) recife", {}, {}),
        ("python pleno ou sênior", "python", {"level": {"Pleno", "Sênior"}}, {}),
        ("dados sem ser presencial", "dados", {}, {"work_mode": {"Presencial"}}),
        ("dados sem estágio ou trainee nem java", "dados -trainee -java", {}, {"level": {"Estágio"}}),
        ("home office node.js, c++ e .net", "node.js c++ .net", {"work_mode": {"Remoto"}}, {}),
        ("python remoto ou go", "python go", {"work_mode": {"Remoto"}}, {}),
        ("home python", "home python", {}, {}),
        ("python ou", "python", {}, {}),
        ("ou python \u2013 sem", "python", {}, {}),
        ("vagas", "", {}, {}),
        ("", "", {}, {}),
    ],
)
def test_a_sentence(
    text: str, query: str, wanted: dict[str, set[str]], unwanted: dict[str, set[str]]
) -> None:
    s = read_sentence(text, WORDS)
    assert (s.query, s.wanted, s.unwanted) == (query, wanted, unwanted)


@pytest.mark.parametrize(
    "text",
    [
        "python OR go remoto",
        "-estágio",
        'sem "engenheiro de dados"',
        "empresa:itaú remoto",
        "(go) remoto",
        "a | b",
    ],
)
def test_the_search_syntax_is_left_alone(text: str) -> None:
    s = read_sentence(text, WORDS)
    assert (s.query, s.wanted, s.unwanted) == (text, {}, {})


def test_the_sentence_over_a_job() -> None:
    job: dict[str, Any] = {
        "titulo": "Dev Python",
        "levels": ["Pleno"],
        "work_mode": "Remoto",
        "contracts": ["CLT"],
    }

    def passes(text: str) -> bool:
        test = read_sentence(text, WORDS).matcher()
        assert test
        return test(job)

    assert passes("python remoto sem estágio")
    assert passes("remoto")
    assert not passes("java remoto")
    assert not passes("python presencial")
    assert not passes("python sem ser remoto")
    assert read_sentence("vagas", WORDS).matcher() is None


def test_every_label_exists() -> None:
    labels = {(r["facet"], r["label"]) for r in seeded_listing_rows()["job_label_rules"]}
    assert {(r["meaning"], r["label"]) for r in ROWS if r["label"]} <= labels
    assert len(ROWS) == len(WORDS)
