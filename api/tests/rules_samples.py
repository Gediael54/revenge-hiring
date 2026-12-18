"""Small, synthetic rules for the unit tests of the rules module. The real rules are data: the robot's
integration tests (tests/integracao/test_track_rules.py) check them against the database."""

from app.modules.rules import Catalog, Row, TrackRules


def track_rules() -> TrackRules:
    tracks: list[Row] = [
        {"id": "other", "label": "Other", "catalog_area": None, "is_fallback": True},
        {"id": "front", "label": "Front", "catalog_area": None, "is_fallback": False},
        {"id": "full", "label": "Full", "catalog_area": None, "is_fallback": False},
        {"id": "data", "label": "Data", "catalog_area": "engenharia_de_dados", "is_fallback": False},
        {"id": "ai", "label": "AI", "catalog_area": "ia_agentes_llm", "is_fallback": False},
        {"id": "bi", "label": "BI", "catalog_area": None, "is_fallback": False},
        {"id": "back", "label": "Back", "catalog_area": "backend", "is_fallback": False},
    ]
    rules: list[Row] = [
        {
            "track_id": "other",
            "position": 10,
            "kind": "title",
            "exclusive": True,
            "pattern": r"marketing|nurse",
        },
        {"track_id": "full", "position": 20, "kind": "title", "pattern": r"full[\s-]?stack"},
        {"track_id": "front", "position": 30, "kind": "title", "pattern": r"front[\s-]?end|\breact\b"},
        {"track_id": "data", "position": 40, "kind": "title", "pattern": r"data engineer|engenh\w* de dados"},
        {"track_id": "ai", "position": 50, "kind": "title", "pattern": r"\bai\b|\bia\b"},
        {"track_id": "bi", "position": 60, "kind": "title", "pattern": r"\bbi\b|analytics|analista de dados"},
        {
            "track_id": "back",
            "position": 70,
            "kind": "title",
            "pattern": r"back[\s-]?end|developer|desenvolvedor|software engineer",
        },
        {"track_id": "bi", "position": 900, "kind": "generic", "pattern": r"dados|\bdata\b"},
    ]
    neighbors: list[Row] = [
        {"track_id": "full", "neighbor_id": "back"},
        {"track_id": "ai", "neighbor_id": "data", "closeness": "related"},
    ]
    promotions: list[Row] = [{"from_track_id": "front", "to_track_id": "full", "pattern": r"\bjava\b|python"}]
    settings: list[Row] = [
        {"key": "tech_role_pattern", "value": r"analista de dados|developer"},
        {"key": "related_penalty", "value": "15"},
    ]
    return TrackRules.from_rows(tracks, rules, neighbors, promotions, settings)


def catalog() -> Catalog:
    return Catalog.build(
        {
            "backend": {
                "titulos": ["Desenvolvedor Backend", "Backend Developer"],
                "palavras_chave": ["Go", "gRPC", "RabbitMQ", "Python", "SQL"],
            },
            "engenharia_de_dados": {
                "titulos": ["Engenheiro de Dados", "Data Engineer"],
                "palavras_chave": ["Airflow", "Spark", "dbt", "Databricks", "Python", "SQL"],
            },
            "ia_agentes_llm": {
                "titulos": ["AI Engineer"],
                "palavras_chave": ["LangChain", "RAG", "embeddings", "agentes de IA", "LangGraph"],
            },
        }
    )
