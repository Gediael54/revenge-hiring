"""The catalog: built from the rows of the catalog tables; keywords, title areas, track groups by keywords,
search terms and the labels shown in resumes."""

import json
from pathlib import Path

import pytest

from app.modules.rules import (
    CATALOG_TABLES,
    Catalog,
    TechDictionary,
    Vocabulary,
    VocabularyNotInstalledError,
    active_catalog,
    install,
    key,
    normalize_title,
)
from app.modules.rules import catalog as catalog_module
from app.modules.rules import text as text_module

from .rules_samples import GROUPS, area, build, catalog

MIXED = "Misto"
CATALOG_ROWS = Path(__file__).parent / "fixtures" / "catalog_rows.json"


def test_normalize_title() -> None:
    assert normalize_title("Engenheiro(a) de Dados [Sr]") == "engenheiro de dados"
    assert normalize_title("Desenvolvedor/a C# .NET") == "desenvolvedor c# .net"
    assert normalize_title("") == ""


def test_catalog_of_a_few_areas() -> None:
    cat = build(
        area("backend", "Backend", ("Desenvolvedor(a) Backend",), ("Go", "Python")),
        area("engenharia_de_dados", "Engenharia de Dados", ("Engenheiro/a de Dados",), ("Airflow", "Python")),
        area("nova_area", "Misto", ("Cargo Novo",), ("Coisa",)),
    )
    assert cat.title_area("Desenvolvedora Backend Pleno") is None  # gender variants must be in the catalog
    assert cat.title_area("Desenvolvedor Backend Sr") == "backend"
    assert cat.title_area("Engenheiro de Dados") == "engenharia_de_dados"
    assert "python" not in cat.track_keywords["Backend"]  # a shared keyword does not tell groups apart
    assert cat.keywords["python"] == "Python"
    assert cat.track_of("Cargo Novo", "") == MIXED
    assert cat.label("Cargo Novo", MIXED, "en") == "Nova Area (en)"  # the title's area wins
    assert cat.label("Outro cargo", MIXED, "en") == "Software & Data Engineering"
    assert cat.label("Desenvolvedor Backend", "Backend", "pt") == "Backend"
    assert cat.label("Outro cargo", "Engenharia de Dados", "en") == "Data Engineering"
    assert cat.label("Outro cargo", "grupo desconhecido", "pt") == "Engenharia de Software e Dados"


def test_catalog_skips_titles_that_normalize_to_nothing_and_areas_without_lists() -> None:
    cat = build(
        area("backend", "Backend", ("(a)", "Desenvolvedor Backend"), ("Go",)), area("vazia", "Backend")
    )
    assert [t for t, _ in cat.titles] == [normalize_title("Desenvolvedor Backend")]


def test_title_areas_longest_first_without_repeats() -> None:
    cat = catalog()
    assert cat.title_areas("Data Engineer / Engenheiro de Dados e AI Engineer") == [
        "engenharia_de_dados",
        "ia_agentes_llm",
    ]


def test_track_of() -> None:
    cat = catalog()
    assert cat.track_of("Desenvolvedor Backend Go", "APIs em Go com gRPC e RabbitMQ") == "Backend"
    assert cat.track_of("Vaga de tecnologia", "") == MIXED
    assert cat.track_of("Vaga", "Airflow") == "Engenharia de Dados"  # one group, no runner-up
    mixed = "Airflow, Spark, Databricks, dbt, LangChain, RAG, embeddings, agentes de IA, LangGraph"
    assert cat.track_of("Vaga", mixed) == MIXED
    assert cat.track_of("Data Engineer", "Airflow, Spark, LangChain") == "Engenharia de Dados"


def test_group_of_an_area() -> None:
    cat = catalog()
    assert cat.fallback_group == MIXED
    assert cat.group_of("ia_agentes_llm") == "Agentes de IA"
    assert cat.group_of("area_que_nao_existe") == MIXED


def test_search_terms_in_area_order_without_repeats_case_ignored() -> None:
    cat = catalog()
    assert cat.search_terms(["engenharia_de_dados", "backend", "nao_existe"]) == [
        "engenheiro de dados",
        "Backend Developer",
        "desenvolvedor backend",
    ]
    assert cat.search_terms([]) == []


def test_from_rows_orders_by_position() -> None:
    rows: dict[str, list[dict[str, object]]] = {table: [] for table in CATALOG_TABLES}
    rows["catalog_track_groups"] = [
        {"name": "Misto", "position": 2, "is_fallback": True, "resume_label_pt": "M", "resume_label_en": "M"},
        {
            "name": "Backend",
            "position": 1,
            "is_fallback": False,
            "resume_label_pt": "B",
            "resume_label_en": "B",
        },
    ]
    rows["catalog_areas"] = [
        {
            "id": "b",
            "position": 2,
            "label": "B",
            "track_group": "Backend",
            "resume_label_pt": "b",
            "resume_label_en": "b",
        },
        {
            "id": "a",
            "position": 1,
            "label": "A",
            "track_group": "Backend",
            "resume_label_pt": "a",
            "resume_label_en": "a",
        },
    ]
    rows["catalog_area_keywords"] = [
        {"area_id": "a", "position": 2, "keyword": "Rust"},
        {"area_id": "a", "position": 1, "keyword": "Go"},
    ]
    rows["catalog_area_search_terms"] = [{"area_id": "b", "position": 1, "term": "dev b"}]
    rows["technology_synonyms"] = [
        {"canonical": "golang", "position": 2, "form": "go lang"},
        {"canonical": "golang", "position": 1, "form": "golang"},
    ]
    rows["technology_implications"] = [{"skill": "rust", "implied": "cargo"}]
    rows["technology_case_sensitive"] = [{"term": "go"}]
    cat = Catalog.from_rows(rows)
    assert list(cat.areas) == ["a", "b"]
    assert list(cat.groups) == ["Backend", "Misto"]
    assert cat.areas["a"].keywords == ("Go", "Rust")
    assert cat.areas["b"].keywords == ()
    assert cat.search_terms(["b"]) == ["dev b"]
    assert cat.vocabulary.synonyms == (("golang", "go lang"),)
    assert cat.vocabulary.implies == {"rust": ("cargo",)}
    assert cat.vocabulary.case_sensitive == frozenset({"go"})
    assert cat.vocabulary.key("Go Lang") == "golang"
    assert cat.vocabulary.forms("golang") == ("golang", "go lang")
    assert cat.vocabulary.forms("rust") == ("rust",)


def test_the_catalog_gives_the_dictionary_of_its_tables() -> None:
    rows = json.loads(CATALOG_ROWS.read_text(encoding="utf-8"))
    cat = Catalog.from_rows(rows)
    assert cat.dictionary == TechDictionary.from_rows(rows)
    assert cat.dictionary is cat.dictionary  # built once


def test_the_seed_snapshot_has_every_table() -> None:
    snapshot = Path(__file__).parent / "fixtures" / "catalog_rows.json"
    assert set(json.loads(snapshot.read_text(encoding="utf-8"))) == set(CATALOG_TABLES)


def test_a_catalog_needs_exactly_one_fallback_group() -> None:
    with pytest.raises(ValueError, match="one fallback"):
        Catalog.build([], GROUPS[:1], Vocabulary())
    with pytest.raises(ValueError, match="one fallback"):
        Catalog.build([], [*GROUPS, GROUPS[-1]], Vocabulary())


def test_an_empty_vocabulary_keys_terms_by_their_plain_text() -> None:
    assert Vocabulary().key("Apache Airflow") == "apache airflow"


def test_nothing_is_matched_before_a_catalog_is_installed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(catalog_module, "_installed", [])
    monkeypatch.setattr(text_module, "_installed", [])
    with pytest.raises(VocabularyNotInstalledError):
        active_catalog()
    with pytest.raises(VocabularyNotInstalledError):
        key("Airflow")


def test_install_makes_the_catalog_and_its_vocabulary_active(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(catalog_module, "_installed", [])
    monkeypatch.setattr(text_module, "_installed", [])
    small = Catalog.build([], GROUPS, Vocabulary(synonyms=(("golang", "go lang"),)))
    install(small)
    assert active_catalog() is small
    assert key("Go Lang") == "golang"
