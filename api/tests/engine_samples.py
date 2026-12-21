"""Shared samples for the engine tests (jobs, profiles, matching): the real catalog, a job and a profile built
the way the robot builds them, and the decision with that catalog.

The catalog is the one tests/conftest.py installs (the seed of the catalog tables)."""

import json
from pathlib import Path
from typing import Any

from app.modules import matching
from app.modules.jobs import JobPosting
from app.modules.profiles import ProfileView
from app.modules.rules import TrackRules, active_catalog

FIXTURES = Path(__file__).parent / "fixtures" / "engines"
PT_JOB = (FIXTURES / "vaga_pt_dados.txt").read_text(encoding="utf-8")
EN_JOB = (FIXTURES / "vaga_en_ai.txt").read_text(encoding="utf-8")

CATALOG = active_catalog()

# the stored preferences of the sample profile (keys as the "perfis" table stores them)
PREFERENCES: dict[str, Any] = {
    "cargos": "Engenheiro de Dados, AI Engineer, Desenvolvedor Python backend",
    "nao_quero": "front-end, mobile, QA, Analista de Dados/BI focado em dashboards e Power BI",
    "modalidades": ["Remoto"],
    "salario_minimo": 8000,
}
DEFAULT = "default"


def structured_profile() -> dict[str, Any]:
    """The sample structured profile (a fresh copy each time)."""
    data: dict[str, Any] = json.loads((FIXTURES / "perfil_estruturado.json").read_text(encoding="utf-8"))
    return data


def job(title: str = "Engenheiro de Dados", description: str = "", **fields: Any) -> JobPosting:  # noqa: ANN401
    """A job as a source gives it; the company defaults to "Acme" and the location to "Brazil"."""
    fields.setdefault("company", "Acme")
    fields.setdefault("location", "Brazil")
    return JobPosting(title=title, description=description, **fields)


def profile(
    preferences: dict[str, Any] | None = None,
    structured: dict[str, Any] | str | None = DEFAULT,  # DEFAULT: the sample structured profile
    text: str = "perfil em texto",
) -> ProfileView:
    """The sample profile; `preferences` overrides some of PREFERENCES; structured=None is a text-only one."""
    return ProfileView(
        preferences={**PREFERENCES, **(preferences or {})},
        structured=structured_profile() if isinstance(structured, str) else structured,
        text=text,
    )


def score_of(d: matching.MatchDecision) -> int:
    """The engine always scores (only Claude's decisions have no score)."""
    assert d.score is not None
    return d.score


def decide(
    posting: JobPosting,
    view: ProfileView,
    threshold: int = matching.DEFAULT_THRESHOLD,
    tracks: TrackRules | None = None,
    eligibility: matching.EligibilityRules | None = None,
) -> matching.MatchDecision:
    settings = matching.MatchSettings(threshold=threshold, tracks=tracks, eligibility=eligibility)
    return matching.decide(posting, view, CATALOG, settings)


def eligibility_rules() -> matching.EligibilityRules:
    """A small set of the rows in affirmative_groups and match_settings."""
    return matching.EligibilityRules.from_rows(
        [
            {"id": "disability", "position": 30, "label": "Pessoas com deficiência (PcD)", "pattern": r"pcd"},
            {"id": "women", "position": 10, "label": "Mulheres", "pattern": r"\bmulher(es)?\b"},
        ],
        [
            {"key": "affirmative_preference_pattern", "value": "preferencial"},
            {"key": "placeless_location_pattern", "value": r"(brasil|brazil|remoto|[ ,()-])*"},
        ],
    )


def score_job(
    posting: JobPosting,
    view: ProfileView,
    threshold: int = matching.DEFAULT_THRESHOLD,
    tracks: TrackRules | None = None,
) -> tuple[bool, int, str]:
    d = decide(posting, view, threshold, tracks)
    return d.is_match, score_of(d), d.reason
