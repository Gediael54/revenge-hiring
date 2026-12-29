"""The search profile, from the database's row or from a file."""

import re
from typing import Any

from app.modules.enrichment.search_profile import SearchProfile, words_pattern
from tests.enrichment_samples import job_ad

FILTER = {"incluir": "(dados)", "excluir": "(estagio)", "localizacao_ok": "(brasil|brazil)", "dias_max": 7}


def test_no_word_no_pattern() -> None:
    assert words_pattern([]) == ""
    assert words_pattern(["", "  ", None]) == ""


def test_whole_words_and_special_characters() -> None:
    r = re.compile(words_pattern([" python ", "back-end", "c++"]), re.I)
    assert r.search("Dev PYTHON Pleno")
    assert r.search("Desenvolvedor Back-End")
    assert r.search("Programador C++ sênior")
    assert not r.search("pythonista")  # never a piece of a word
    assert not r.search("xback-end")
    assert not r.search("backend")


def _row(**kw: object) -> dict[str, Any]:
    base: dict[str, Any] = {
        "id": "p1",
        "nome": "Ana",
        "perfil": "Sou engenheira de dados",
        "cargos": "Eng. de Dados",
        "nao_quero": "vendas",
        "modalidades": ["Remoto"],
        "salario_minimo": 8000,
        "beneficios_desejados": "VR",
        "termos_busca": ["dbt"],
        "max_vagas_dia": "12",
        "palavras_incluir": [],
        "palavras_excluir": [],
    }
    base.update(kw)
    return base


def test_a_row_gives_the_accepted_cities_and_the_declared_groups() -> None:
    p = SearchProfile.from_row(_row(cidades_aceitas=["Recife"], grupos_afirmativos=["women"]), FILTER)
    assert p.preferences["cidades_aceitas"] == ["Recife"] and p.preferences["grupos_afirmativos"] == ["women"]


def test_without_words_the_default_filter_counts() -> None:
    p = SearchProfile.from_row(_row(), FILTER)
    assert (p.id, p.name, p.text) == ("p1", "Ana", "Sou engenheira de dados")
    assert p.preferences == {
        "cargos": "Eng. de Dados",
        "nao_quero": "vendas",
        "modalidades": ["Remoto"],
        "salario_minimo": 8000,
        "beneficios_desejados": "VR",
        "cidades_aceitas": [],
        "grupos_afirmativos": [],
    }
    assert p.search_terms == ["dbt"] and p.max_jobs == 12
    assert p.job_filter.include.pattern == "(dados)" and p.job_filter.exclude.pattern == "(estagio)"
    assert p.job_filter.work_modes == {"Remoto"}


def test_the_profiles_words_replace_the_default_and_the_config_stays() -> None:
    cfg = dict(FILTER)
    p = SearchProfile.from_row(_row(palavras_incluir=["golang"], palavras_excluir=["júnior"]), cfg)
    assert p.job_filter.title_ok(job_ad("Dev Golang"))
    assert not p.job_filter.title_ok(job_ad("Engenheiro de Dados"))  # "dados" no longer counts
    assert not p.job_filter.title_ok(job_ad("Dev Golang Júnior"))
    assert cfg == FILTER


def test_missing_fields_have_a_default() -> None:
    p = SearchProfile.from_row({"id": "p2", "nome": "Bia"}, FILTER)
    assert p.text == "" and p.search_terms == [] and p.max_jobs == 30
    assert p.preferences["modalidades"] == [] and p.preferences["salario_minimo"] == 0
    assert p.job_filter.work_modes == set()


def test_a_file_uses_the_preferences_of_the_config() -> None:
    cfg: dict[str, Any] = {
        "filtro": FILTER,
        "preferencias": {"modalidades": ["Híbrido"], "cargos": "x"},
        "max_vagas_por_execucao": 5,
    }
    p = SearchProfile.from_config("texto", cfg)
    assert (p.id, p.name, p.text, p.max_jobs) == ("local", "local", "texto", 5)
    assert p.preferences is cfg["preferencias"]
    assert p.job_filter.work_modes == {"Híbrido"}


def test_a_file_without_preferences() -> None:
    p = SearchProfile.from_config("", {"filtro": FILTER})
    assert p.preferences == {} and p.max_jobs == 60 and p.job_filter.work_modes == set()
