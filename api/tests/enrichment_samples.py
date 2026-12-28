"""Samples for the enrichment tests: a collected job, a search profile and a small set of track rules."""

from typing import Any

from app.modules.collection import DIRECT, JobAd, JobFilter
from app.modules.enrichment import SearchProfile
from app.modules.rules import TrackRules
from tests.engine_samples import DEFAULT, PREFERENCES, structured_profile


def job_ad(title: str, description: str = "", company: str = "Acme") -> JobAd:
    return JobAd(
        "Greenhouse (x)",
        DIRECT,
        title,
        company,
        "https://x.example/1",
        location="Brazil",
        description=description,
    )


def search_profile(
    structured: dict[str, Any] | str | None = DEFAULT, text: str = "perfil em texto", **preferences: object
) -> SearchProfile:
    """The sample structured profile with lenient filters; structured=None is a text-only one."""
    return SearchProfile(
        "p1",
        "Maria",
        text,
        {**PREFERENCES, **preferences},
        JobFilter({"incluir": ".", "excluir": "^$", "localizacao_ok": "."}),
        structured=structured_profile() if isinstance(structured, str) else structured,
    )


def track_rules() -> TrackRules:
    """A small, synthetic set of track rules (the real ones are data, checked against the database)."""
    tracks: list[dict[str, Any]] = [
        {"id": "other", "label": "Other", "catalog_area": None, "is_fallback": True},
        {"id": "front", "label": "Front", "catalog_area": None, "is_fallback": False},
        {"id": "full", "label": "Full", "catalog_area": None, "is_fallback": False},
        {"id": "data", "label": "Data", "catalog_area": "engenharia_de_dados", "is_fallback": False},
        {"id": "ai", "label": "AI", "catalog_area": "ia_agentes_llm", "is_fallback": False},
        {"id": "bi", "label": "BI", "catalog_area": None, "is_fallback": False},
        {"id": "back", "label": "Back", "catalog_area": "backend", "is_fallback": False},
    ]
    rules: list[dict[str, Any]] = [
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
    neighbors: list[dict[str, Any]] = [
        {"track_id": "full", "neighbor_id": "back"},
        {"track_id": "ai", "neighbor_id": "data", "closeness": "related"},
    ]
    promotions = [{"from_track_id": "front", "to_track_id": "full", "pattern": r"\bjava\b|python"}]
    settings = [
        {"key": "tech_role_pattern", "value": r"analista de dados|developer"},
        {"key": "related_penalty", "value": "15"},
    ]
    return TrackRules.from_rows(tracks, rules, neighbors, promotions, settings)
