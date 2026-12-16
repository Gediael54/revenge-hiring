import pytest

from vagas.engines import frentes as fr
from vagas.engines.catalog import default_catalog


@pytest.mark.parametrize("titulo,frente", [
    ("Desenvolvedor Fullstack Java/Angular Senior", "Full Stack"),
    ("Desenvolvedor Java Angular Pleno", "Full Stack"),
    ("Desenvolvedor Front-end React Native Sr", "Mobile"),
    ("Consultor Salesforce Marketing Cloud", "Outras áreas"),
    ("Desenvolvedor ServiceNow Sênior", "ERP e Plataformas (SAP, ServiceNow…)"),
    ("Engenheiro(a) de Dados AWS – Sênior", "Engenharia de Dados"),
    ("Desenvolvedor(a) Java/.NET (foco em SRE)", "Backend"),
    ("Gerente de Negócios PJ", None),
])
def test_frente_do_titulo_matches_the_site(titulo, frente):
    # the same cases as web/tests/frentes.test.ts: both read config/frentes.yaml
    assert fr.frente_do_titulo(titulo) == frente


def test_vague_title_takes_the_area_of_the_stack_or_outras():
    cat = default_catalog()
    assert fr.frente_da_vaga("Especialista I", "Airflow, Spark, dbt e Databricks", cat) == "Engenharia de Dados"
    assert fr.frente_da_vaga("Especialista II", "comunicação", cat) == fr.outras()
    assert fr.frente_da_vaga("Cientista de Dados", "", cat) == "Ciência de Dados e ML"


def test_a_title_can_name_several_frentes():
    cat = default_catalog()
    assert fr.frentes_da_vaga("Tech Lead | AI Security", "", cat) == {"Segurança", "IA e Agentes"}
    assert fr.frentes_da_vaga("Senior Full-stack Engineer (Java/React)", "", cat) >= {"Full Stack"}
    assert "Front-end" not in fr.frentes_da_vaga("Senior Full-stack Engineer (Java/React)", "", cat)


def test_frentes_do_perfil_from_roles_and_search_terms():
    assert fr.frentes_do_perfil("Analista de Dados, Engenheiro de Dados; AI Engineer e funções correlatas") == {
        "Análise de Dados e BI", "Engenharia de Dados", "IA e Agentes"}
    assert fr.frentes_do_perfil("", ["analytics engineer"]) == {"Analytics Engineering"}
    assert fr.frentes_do_perfil("") == set()


def test_serve_with_neighbors():
    assert fr.serve({"Full Stack"}, {"Backend"})
    assert fr.serve({"Analytics Engineering"}, {"Engenharia de Dados"})
    assert not fr.serve({"Full Stack"}, {"Engenharia de Dados"})


def test_vague_title_with_a_single_stack_term_does_not_take_its_area():
    assert fr.frente_da_vaga("Especialista III", "Airflow", default_catalog()) == fr.outras()
