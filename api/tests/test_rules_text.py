"""Text helpers of the rules module: normalization, synonyms, term lookup, sentences."""

import pytest

from app.modules.rules import (
    Doc,
    clean_item,
    cut,
    find_terms,
    forms,
    join_list,
    key,
    plain,
    sentences,
    skill_key,
    strip_version,
)


def test_plain_and_keys_collapse_accents_case_and_synonyms() -> None:
    assert plain("  Ciência   de DADOS ") == "ciencia de dados"
    assert key("Apache Airflow") == key("airflow") == "airflow"
    assert key("Rust") == "rust"
    assert forms("kubernetes") == ("kubernetes", "k8s")
    assert forms("rust") == ("rust",)


@pytest.mark.parametrize(
    ("term", "expected"),
    [("Java 17", "Java"), ("Python 3.11", "Python"), ("Node 18.x", "Node"), ("Go", "Go")],
)
def test_strip_version(term: str, expected: str) -> None:
    assert strip_version(term) == expected


def test_skill_key_ignores_versions_and_synonyms() -> None:
    assert skill_key("Postgres 16") == "postgresql"


def test_term_matching_with_synonyms_and_case_sensitive_short_terms() -> None:
    doc = Doc("Experiência com Apache Airflow, Golang e APIs REST; vamos go-live em k8s.")
    assert doc.has(key("airflow")) and doc.has(key("Go")) and doc.has(key("kubernetes"))
    assert doc.has(key("REST"), "REST")
    assert not Doc("the rest of the team will go home").has(key("Go"), "Go")
    assert not Doc("the rest of the team").has(key("REST"), "REST")
    assert Doc("Go, Go and GO").count(key("Go"), "Go") == 3
    assert Doc("Use Go").has("go", "Go")
    candidates = {"python": "Python", "sql": "SQL", "java": "Java"}
    assert find_terms(Doc("SQL e depois Python"), candidates) == ["sql", "python"]


def test_a_case_sensitive_term_also_matches_its_display_spelling() -> None:
    assert Doc("Power BI e DAX").has("dax", "DAX")
    assert Doc("usa o Dax").has("dax", "Dax")
    assert not Doc("usa o Dax").has("dax", "")


def test_overlapping_forms_keep_the_longest_match() -> None:
    doc = Doc("Apache Airflow")
    assert doc.spans("airflow") == [(0, 14)]
    assert doc.find("airflow") == 0
    assert Doc("nada").find("airflow") == -1


def test_doc_positions_map_back_to_the_original_text() -> None:
    doc = Doc("Ação com SQL")
    start, end = doc.spans("sql")[0]
    assert doc.text[start:end] == "SQL"
    assert Doc("").text == ""


def test_sentences_join_list_and_cut() -> None:
    assert sentences("- Primeira. Segunda frase.\n\n• Terceira") == [
        "Primeira.",
        "Segunda frase.",
        "Terceira",
    ]
    assert join_list(["a"], "pt") == "a" and join_list(["a", "b", "c"], "en") == "a, b and c"
    assert join_list(["a", "", "b"]) == "a e b"
    assert join_list([]) == ""
    assert cut("curto", 10) == "curto"
    assert cut("uma frase bem longa aqui", 12) == "uma frase…"


def test_sentences_drop_empty_pieces_between_splits() -> None:
    assert sentences("Primeiro.   \nSegundo! Terceiro") == ["Primeiro.", "Segundo!", "Terceiro"]
    assert sentences("") == []


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("- item;", "item"),
        ("1) passo", "passo"),
        ("– travessão", "travessão"),  # noqa: RUF001 (the en dash is a bullet)
        ("sem marcador", "sem marcador"),
    ],
)
def test_clean_item_drops_bullets(line: str, expected: str) -> None:
    assert clean_item(line) == expected
