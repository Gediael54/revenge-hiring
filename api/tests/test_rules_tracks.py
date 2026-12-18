"""The track algorithm over a small synthetic rule set (tests/rules_samples.py)."""

import pytest

from app.modules.rules import TrackRules, job_track, job_tracks, near, profile_tracks, serves, title_track

from .rules_samples import catalog, track_rules

R = track_rules()
CAT = catalog()


@pytest.mark.parametrize(
    ("title", "track"),
    [
        ("Senior Data Engineer", "Data"),
        ("Engenheiro(a) de Dados", "Data"),  # "(a)" is removed before matching
        ("Full-stack Engineer", "Full"),
        ("React Developer (Java)", "Front"),  # the title without its notes decides first
        ("Front-end Java Developer", "Full"),  # a promotion: front-end plus Java is full stack
        ("AI Marketing Specialist", "Other"),  # an exclusive track wins over AI
        ("Marketing Developer", "Back"),  # ...unless the title names a tech role
        ("Gerente de Negócios", None),
    ],
)
def test_title_track(title: str, track: str | None) -> None:
    assert title_track(title, R) == track


def test_job_track_falls_back_to_the_stack_then_generic_rules_then_the_fallback() -> None:
    assert job_track("Data Engineer", "", CAT, R) == "Data"
    assert job_track("Especialista I", "Airflow, Spark, dbt e Databricks", CAT, R) == "Data"
    assert job_track("Especialista em Dados", "comunicação", CAT, R) == "BI"
    assert job_track("Especialista II", "comunicação", CAT, R) == "Other"


def test_a_title_can_name_several_tracks() -> None:
    assert job_tracks("Software Engineer (AI)", "", CAT, R) == {"Back", "AI"}
    assert job_tracks("AI Marketing Specialist", "", CAT, R) == {"Other"}
    assert job_tracks("Front-end Java Developer", "", CAT, R) == {"Full", "Back"}  # front gave way to full
    assert job_tracks("Especialista II", "comunicação", CAT, R) == {"Other"}


def test_profile_tracks_from_roles_and_search_terms() -> None:
    assert profile_tracks(
        "Analista de Dados, Engenheiro de Dados; AI Engineer e funções correlatas", None, R
    ) == {"BI", "Data", "AI"}
    assert profile_tracks("", ["data engineer"], R) == {"Data"}
    assert profile_tracks("", None, R) == set()


def test_serves_with_neighbors() -> None:
    assert serves({"Full"}, {"Back"}, R)
    assert serves({"Data", "AI"}, {"AI"}, R)
    assert not serves({"Full"}, {"Data"}, R)


def test_rules_without_settings_never_treat_a_title_as_a_tech_role() -> None:
    rules = TrackRules.from_rows(
        [{"id": "other", "label": "Other", "is_fallback": True}],
        [{"track_id": "other", "position": 1, "exclusive": True, "pattern": "sales"}],
        [],
        [],
        [],
    )
    assert title_track("Sales Developer", rules) == "Other"
    assert rules.generic_rules == [] and rules.neighbors == {} and rules.area_track == {}


def test_a_related_pair_is_near_but_does_not_serve() -> None:
    assert R.related == {"AI": frozenset({"Data"})} and R.related_penalty == 15
    assert not serves({"AI"}, {"Data"}, R)
    assert near({"AI"}, {"Data"}, R) == {"Data"}
    assert near({"AI", "Data"}, {"Data"}, R) == set()  # it serves: not just near
    assert near({"Front"}, {"Data"}, R) == set()


def test_rules_without_the_penalty_setting_take_nothing_from_a_related_job() -> None:
    rules = TrackRules.from_rows(
        [{"id": "a", "label": "A", "is_fallback": True}, {"id": "b", "label": "B", "is_fallback": False}],
        [],
        [{"track_id": "a", "neighbor_id": "b", "closeness": "related"}],
        [],
        [],
    )
    assert rules.related_penalty == 0 and rules.related == {"A": frozenset({"B"})} and rules.neighbors == {}


def test_one_stack_term_is_not_enough_to_vote_for_a_track() -> None:
    assert job_track("Especialista I", "Airflow", CAT, R) == "Other"
