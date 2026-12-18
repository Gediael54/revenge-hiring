"""Shared samples for the engine tests (jobs, profiles, matching): the real catalog, a job and a profile built
the way the robot builds them, and the decision with that catalog.

The catalog is read from config/nomenclaturas.yaml here, in the tests only: the app itself reads no files (the
areas become tables in docs/plan.md, step 1)."""

import json
from pathlib import Path
from typing import Any

import yaml

from app.modules import matching
from app.modules.jobs import JobPosting
from app.modules.profiles import ProfileView
from app.modules.rules import Catalog, TrackRules

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).parent / "fixtures" / "engines"
PT_JOB = (FIXTURES / "vaga_pt_dados.txt").read_text(encoding="utf-8")
EN_JOB = (FIXTURES / "vaga_en_ai.txt").read_text(encoding="utf-8")

CATALOG = Catalog.build(
    yaml.safe_load((ROOT / "config" / "nomenclaturas.yaml").read_text(encoding="utf-8"))["areas"]
)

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
) -> matching.MatchDecision:
    return matching.decide(posting, view, CATALOG, matching.MatchSettings(threshold=threshold, tracks=tracks))


def score_job(
    posting: JobPosting,
    view: ProfileView,
    threshold: int = matching.DEFAULT_THRESHOLD,
    tracks: TrackRules | None = None,
) -> tuple[bool, int, str]:
    d = decide(posting, view, threshold, tracks)
    return d.is_match, score_of(d), d.reason
