"""The catalog of areas: vocabulary, title areas, tracks by keywords and the labels shown in resumes."""

from app.modules.rules import MIXED, Catalog, normalize_title

from .rules_samples import catalog


def test_normalize_title() -> None:
    assert normalize_title("Engenheiro(a) de Dados [Sr]") == "engenheiro de dados"
    assert normalize_title("Desenvolvedor/a C# .NET") == "desenvolvedor c# .net"
    assert normalize_title("") == ""


def test_catalog_built_from_a_small_dict() -> None:
    cat = Catalog.build(
        {
            "backend": {"titulos": ["Desenvolvedor(a) Backend"], "palavras_chave": ["Go", "Python"]},
            "engenharia_de_dados": {
                "titulos": ["Engenheiro/a de Dados"],
                "palavras_chave": ["Airflow", "Python"],
            },
            "nova_area": {"titulos": ["Cargo Novo"], "palavras_chave": ["Coisa"]},
        }
    )
    assert cat.title_area("Desenvolvedora Backend Pleno") is None  # gender variants must be in the catalog
    assert cat.title_area("Desenvolvedor Backend Sr") == "backend"
    assert cat.title_area("Engenheiro de Dados") == "engenharia_de_dados"
    assert "python" not in cat.track_keywords["Backend"]  # a shared keyword does not tell tracks apart
    assert cat.vocabulary["python"] == "Python"
    assert cat.track_of("Cargo Novo", "") == MIXED
    assert cat.label("Cargo Novo", MIXED, "en") == "Software & Data Engineering"
    assert cat.label("Desenvolvedor Backend", "Backend", "pt") == "Desenvolvimento Backend"
    assert cat.label("Outro cargo", "Engenharia de Dados", "en") == "Data Engineering"


def test_catalog_skips_titles_that_normalize_to_nothing_and_areas_without_lists() -> None:
    cat = Catalog.build(
        {"backend": {"titulos": ["(a)", "Desenvolvedor Backend"], "palavras_chave": ["Go"]}, "vazia": {}}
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
    assert cat.track_of("Vaga", "Airflow") == "Engenharia de Dados"  # one track, no runner-up
    mixed = "Airflow, Spark, Databricks, dbt, LangChain, RAG, embeddings, agentes de IA, LangGraph"
    assert cat.track_of("Vaga", mixed) == MIXED
    assert cat.track_of("Data Engineer", "Airflow, Spark, LangChain") == "Engenharia de Dados"
