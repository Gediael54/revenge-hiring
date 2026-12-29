"""The terms of the sources that search by keyword."""

import logging
from typing import Any

import pytest

from app.modules.collection.search_terms import with_area_terms, with_terms
from app.modules.rules import Area, Catalog, TrackGroup, vocabulary

GROUPS = [TrackGroup("Dados", ("Dados", "Data")), TrackGroup("Misto", ("Misto", "Mixed"), is_fallback=True)]
CATALOG = Catalog.build(
    [
        Area(
            "dados",
            "Dados",
            "Dados",
            ("Dados", "Data"),
            search_terms=("engenheiro de dados", "data engineer", "airflow"),
        ),
        Area("ia", "IA", "Dados", ("IA", "AI"), search_terms=("AI engineer", "Data Engineer")),
    ],
    GROUPS,
    vocabulary(),
)


def _cfg(**extra: object) -> dict[str, Any]:
    return {
        "linkedin": {"termos": ["python", "Airflow"], "geo_id": 1},
        "gupy": {"empresas": ["x"]},
        "workday_termos": ["data"],
        **extra,
    }


def test_the_areas_terms_are_added_once_and_the_config_stays() -> None:
    cfg = _cfg(areas_padrao=["dados", "ia"])
    merged = with_area_terms(cfg, CATALOG)
    assert merged["linkedin"] == {
        "termos": ["python", "Airflow", "engenheiro de dados", "data engineer", "AI engineer"],
        "geo_id": 1,
    }
    assert merged["gupy"] == {
        "empresas": ["x"],
        "termos": ["engenheiro de dados", "data engineer", "airflow", "AI engineer"],
    }
    assert merged["workday_termos"] == [
        "data",
        "engenheiro de dados",
        "data engineer",
        "airflow",
        "AI engineer",
    ]
    assert merged["termos_portais"] == ["engenheiro de dados", "data engineer", "airflow", "AI engineer"]
    assert "solides" not in merged
    assert cfg["linkedin"]["termos"] == ["python", "Airflow"] and "termos_portais" not in cfg


@pytest.mark.parametrize("cfg", [_cfg(), _cfg(areas_padrao=[]), _cfg(areas_padrao=None)])
def test_without_areas_the_config_is_the_same(cfg: dict[str, Any]) -> None:
    assert with_area_terms(cfg, CATALOG) is cfg


def test_an_unknown_area_is_skipped_with_a_warning(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.WARNING):
        merged = with_area_terms(_cfg(areas_padrao=["fantasia", "ia"]), CATALOG)
    assert merged["termos_portais"] == ["AI engineer", "Data Engineer"]
    assert "fantasia" in caplog.text


def test_no_extra_term_the_same_config() -> None:
    cfg: dict[str, Any] = {"linkedin": {"termos": ["a"]}}
    assert with_terms(cfg, []) is cfg


def test_the_extra_terms_are_added_once_and_the_config_stays() -> None:
    cfg: dict[str, Any] = {
        "linkedin": {"termos": ["dados", "python"], "geo_id": 1},
        "gupy": {"empresas": ["x"]},
        "workday_termos": ["data"],
    }
    merged = with_terms(cfg, ["python", "dbt", "airflow", "dbt"])
    assert merged["linkedin"] == {"termos": ["dados", "python", "dbt", "airflow"], "geo_id": 1}
    assert merged["gupy"] == {"empresas": ["x"], "termos": ["python", "dbt", "airflow"]}
    assert "solides" not in merged  # a source outside the config stays outside
    assert merged["workday_termos"] == ["data", "python", "dbt", "airflow"]
    assert merged["termos_portais"] == ["python", "dbt", "airflow"]
    assert cfg["linkedin"]["termos"] == ["dados", "python"] and "termos_portais" not in cfg
