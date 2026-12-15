"""The track algorithm, over a small synthetic rule set (tests/falsos.py). The real rules are data and are
checked against the database in tests/integracao/test_track_rules.py."""
import pytest

from falsos import track_rules
from vagas.engines import tracks as tr
from vagas.engines.catalog import default_catalog

R = track_rules()
CAT = default_catalog()


@pytest.mark.parametrize("title,track", [
    ("Senior Data Engineer", "Data"),
    ("Engenheiro(a) de Dados", "Data"),           # "(a)" is removed before matching
    ("Full-stack Engineer", "Full"),
    ("React Developer (Java)", "Front"),           # the title without its notes decides first
    ("Front-end Java Developer", "Full"),          # a promotion: front-end plus Java is full stack
    ("AI Marketing Specialist", "Other"),          # an exclusive track wins over AI
    ("Marketing Developer", "Back"),               # ...unless the title names a tech role
    ("Gerente de Negócios", None),
])
def test_title_track(title, track):
    assert tr.title_track(title, R) == track


def test_job_track_falls_back_to_the_stack_then_generic_rules_then_the_fallback():
    assert tr.job_track("Data Engineer", "", CAT, R) == "Data"
    assert tr.job_track("Especialista I", "Airflow, Spark, dbt e Databricks", CAT, R) == "Data"
    assert tr.job_track("Especialista em Dados", "comunicação", CAT, R) == "BI"
    assert tr.job_track("Especialista II", "comunicação", CAT, R) == "Other"


def test_a_title_can_name_several_tracks():
    assert tr.job_tracks("Software Engineer (AI)", "", CAT, R) == {"Back", "AI"}
    assert tr.job_tracks("AI Marketing Specialist", "", CAT, R) == {"Other"}
    assert tr.job_tracks("Front-end Java Developer", "", CAT, R) == {"Full", "Back"}   # front gave way to full
    assert tr.job_tracks("Especialista II", "comunicação", CAT, R) == {"Other"}


def test_profile_tracks_from_roles_and_search_terms():
    assert tr.profile_tracks("Analista de Dados, Engenheiro de Dados; AI Engineer e funções correlatas", None, R) == {
        "BI", "Data", "AI"}
    assert tr.profile_tracks("", ["data engineer"], R) == {"Data"}
    assert tr.profile_tracks("", None, R) == set()


def test_serves_with_neighbors():
    assert tr.serves({"Full"}, {"Back"}, R)
    assert tr.serves({"Data", "AI"}, {"AI"}, R)
    assert not tr.serves({"Full"}, {"Data"}, R)


def test_rules_without_settings_never_treat_a_title_as_a_tech_role():
    rules = tr.TrackRules.from_rows(
        [{"id": "other", "label": "Other", "is_fallback": True}],
        [{"track_id": "other", "position": 1, "exclusive": True, "pattern": "sales"}], [], [], [])
    assert tr.title_track("Sales Developer", rules) == "Other"
    assert rules.generic_rules == [] and rules.neighbors == {} and rules.area_track == {}
