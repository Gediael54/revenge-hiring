"""Who may apply (app.modules.matching.eligibility) and the two rules that use it: affirmative and city."""

from app.modules.matching import EligibilityRules
from app.modules.matching.eligibility import mentions_city
from app.modules.profiles import ProfileView

from .engine_samples import decide, eligibility_rules, job, profile

RULES = eligibility_rules()


def test_groups_follow_the_table_order() -> None:
    assert [g.id for g in RULES.groups] == ["women", "disability"]


def test_a_title_reserves_the_job_for_the_groups_it_names() -> None:
    assert [g.id for g in RULES.reserved_for("Data Engineer - Vaga exclusiva para PCD")] == ["disability"]
    both = RULES.reserved_for("Dev | Afirmativa para Mulheres e PcDs")
    assert [g.id for g in both] == ["women", "disability"]
    assert RULES.reserved_for("Engenheiro de Dados") == []


def test_a_title_that_only_prefers_a_group_reserves_nothing() -> None:
    assert RULES.reserved_for("Coordenação de Engenharia (Preferencialmente para mulheres)") == []


def test_a_location_names_a_place_unless_it_is_only_country_or_remote_words() -> None:
    assert RULES.names_a_place("São Paulo, SP")
    assert not RULES.names_a_place("Brasil (Remoto)")
    assert not RULES.names_a_place("  ")


def test_without_settings_nothing_is_preferred_and_every_location_is_a_place() -> None:
    bare = EligibilityRules.from_rows([], [])
    assert bare.reserved_for("Vaga para mulheres (preferencial)") == []
    assert bare.names_a_place("Brasil")
    assert EligibilityRules().groups == ()


def test_a_city_is_a_whole_word_accents_and_case_ignored() -> None:
    assert mentions_city("Híbrido em SAO PAULO/SP", "São Paulo")
    assert not mentions_city("São Paulo, SP", "Paulo Afonso")
    assert not mentions_city("Recife", "  ")


# ---------------- the affirmative rule ----------------


def test_a_job_reserved_for_a_group_the_profile_did_not_declare_is_out() -> None:
    d = decide(job("Engenheiro de Dados - Vaga exclusiva para PcD"), profile(), eligibility=RULES)
    assert not d.is_match and d.rule == "affirmative"
    assert d.reason == "Vaga reservada para Pessoas com deficiência (PcD), grupo que o perfil não declarou."


def test_a_declared_group_passes_and_one_of_several_is_enough() -> None:
    pcd = profile({"grupos_afirmativos": ["disability"]})
    only = job("Engenheiro de Dados - Vaga exclusiva para PcD")
    assert decide(only, pcd, eligibility=RULES).rule != "affirmative"
    either = job("Engenheiro de Dados | Afirmativa para mulheres e PcD")
    assert decide(either, pcd, eligibility=RULES).rule != "affirmative"


def test_without_eligibility_rules_affirmative_and_city_are_skipped() -> None:
    reserved = job("Engenheiro de Dados - Vaga para mulheres", location="Recife, PE", work_mode="Presencial")
    p = profile({"modalidades": ["Presencial"], "cidades_aceitas": ["Caruaru"]})
    assert decide(reserved, p).rule not in {"affirmative", "city"}


# ---------------- the city rule ----------------

ON_SITE = profile(
    {"modalidades": ["Remoto", "Híbrido", "Presencial"], "cidades_aceitas": ["Recife", " ", "Caruaru"]}
)


def test_an_on_site_job_outside_the_accepted_cities_is_out() -> None:
    sp = job("Engenheiro de Dados", location="São Paulo, SP", work_mode="Híbrido")
    d = decide(sp, ON_SITE, eligibility=RULES)
    assert not d.is_match and d.rule == "city"
    assert d.reason == "Trabalho híbrido em São Paulo, SP, fora das cidades aceitas (Recife, Caruaru)."


def test_an_accepted_city_in_the_location_or_the_title_passes() -> None:
    here = job("Engenheiro de Dados", location="Recife/PE, presencial", work_mode="Presencial")
    assert decide(here, ON_SITE, eligibility=RULES).rule != "city"
    title = "Engenheiro de Dados | Híbrido | Caruaru ou Recife"
    titled = job(title, location="Pernambuco", work_mode="Híbrido")
    assert decide(titled, ON_SITE, eligibility=RULES).rule != "city"


def test_the_city_rule_needs_a_place_an_on_site_mode_and_a_city_list() -> None:
    def rule(location: str, mode: str, p: ProfileView = ON_SITE) -> str:
        posting = job("Engenheiro de Dados", location=location, work_mode=mode)
        return decide(posting, p, eligibility=RULES).rule

    assert rule("Brasil (Remoto)", "Híbrido") != "city"  # no place named
    assert rule("São Paulo, SP", "Remoto") != "city"  # remote work
    assert rule("São Paulo, SP", "") != "city"  # mode not stated
    open_list = profile({"modalidades": ["Presencial"], "cidades_aceitas": []})
    assert rule("São Paulo, SP", "Presencial", open_list) != "city"  # the profile accepts any city
