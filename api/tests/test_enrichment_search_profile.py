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
        "name": "Ana",
        "text": "Sou engenheira de dados",
        "roles": "Eng. de Dados",
        "unwanted": "vendas",
        "work_modes": ["Remoto"],
        "min_salary": 8000,
        "desired_benefits": "VR",
        "search_terms": ["dbt"],
        "max_jobs_per_day": "12",
        "include_words": [],
        "exclude_words": [],
    }
    base.update(kw)
    return base


def test_a_row_gives_the_accepted_cities_and_the_declared_groups() -> None:
    p = SearchProfile.from_row(_row(accepted_cities=["Recife"], affirmative_groups=["women"]), FILTER)
    assert p.preferences["accepted_cities"] == ["Recife"] and p.preferences["affirmative_groups"] == ["women"]


def test_without_words_the_default_filter_counts() -> None:
    p = SearchProfile.from_row(_row(), FILTER)
    assert (p.id, p.name, p.text) == ("p1", "Ana", "Sou engenheira de dados")
    assert p.preferences == {
        "roles": "Eng. de Dados",
        "unwanted": "vendas",
        "work_modes": ["Remoto"],
        "min_salary": 8000,
        "desired_benefits": "VR",
        "accepted_cities": [],
        "affirmative_groups": [],
    }
    assert p.search_terms == ["dbt"] and p.max_jobs == 12
    assert p.job_filter.include.pattern == "(dados)" and p.job_filter.exclude.pattern == "(estagio)"
    assert p.job_filter.work_modes == {"Remoto"}


def test_the_profiles_words_replace_the_default_and_the_config_stays() -> None:
    cfg = dict(FILTER)
    p = SearchProfile.from_row(_row(include_words=["golang"], exclude_words=["júnior"]), cfg)
    assert p.job_filter.title_ok(job_ad("Dev Golang"))
    assert not p.job_filter.title_ok(job_ad("Engenheiro de Dados"))  # "dados" no longer counts
    assert not p.job_filter.title_ok(job_ad("Dev Golang Júnior"))
    assert cfg == FILTER


def test_missing_fields_have_a_default() -> None:
    p = SearchProfile.from_row({"id": "p2", "name": "Bia"}, FILTER)
    assert p.text == "" and p.search_terms == [] and p.max_jobs == 30
    assert p.preferences["work_modes"] == [] and p.preferences["min_salary"] == 0
    assert p.job_filter.work_modes == set()


def test_a_file_uses_the_preferences_of_the_config() -> None:
    cfg: dict[str, Any] = {
        "filtro": FILTER,
        "preferencias": {"work_modes": ["Híbrido"], "roles": "x"},
        "max_vagas_por_execucao": 5,
    }
    p = SearchProfile.from_config("texto", cfg)
    assert (p.id, p.name, p.text, p.max_jobs) == ("local", "local", "texto", 5)
    assert p.preferences is cfg["preferencias"]
    assert p.job_filter.work_modes == {"Híbrido"}


def test_a_file_without_preferences() -> None:
    p = SearchProfile.from_config("", {"filtro": FILTER})
    assert p.preferences == {} and p.max_jobs == 60 and p.job_filter.work_modes == set()
