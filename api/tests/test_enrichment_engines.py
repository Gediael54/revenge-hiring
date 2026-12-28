"""A collected job through the deterministic engines, whole."""

from datetime import date

import pytest

from app.modules.enrichment import SCHEMA
from app.modules.enrichment.engines import (
    MissingBase,
    enrich_without_ai,
    extract_fields,
    job_skills_for,
    needs_claude,
    use_catalog,
)
from app.modules.rules import Catalog, active_catalog
from tests.engine_samples import CATALOG, PT_JOB
from tests.enrichment_samples import job_ad, search_profile

DATA_JOB = job_ad("Engenheiro(a) de Dados Pleno", PT_JOB)


def test_the_full_contract() -> None:
    data = enrich_without_ai(DATA_JOB, search_profile(), today=date(2026, 12, 15)).data
    assert set(SCHEMA["required"]) <= set(data)
    assert data["aderente"] is True and data["vaga_aberta"] is True and data["motivo"].startswith("Nota ")
    assert data["curriculo"]["nome"] == "Maria Exemplo" and "SaúdeTech" not in data["sobre_mim"]


def test_something_to_write_from_is_required() -> None:
    with pytest.raises(MissingBase, match="p1"):
        enrich_without_ai(DATA_JOB, search_profile(structured=None))
    with pytest.raises(MissingBase):
        enrich_without_ai(DATA_JOB, search_profile(structured={"contatos": {"nome": "Só nome"}}))


def test_a_job_that_does_not_match() -> None:
    e = enrich_without_ai(job_ad("Desenvolvedor Front-end", "Requisitos:\n- React"), search_profile())
    assert e.data["aderente"] is False and e.data["match_rule"] == "unwanted_title"


def test_claude_is_needed_for_another_language_or_too_little_text() -> None:
    profile = search_profile()
    assert not needs_claude(DATA_JOB, profile, extract_fields(DATA_JOB).as_contract())
    assert needs_claude(DATA_JOB, profile, {"idioma": "en"})
    assert needs_claude(job_ad("Engenheiro de Dados", "Vaga de dados com Python."), profile, {"idioma": "pt"})


def test_the_jobs_skills_say_which_the_profile_has() -> None:
    skills = enrich_without_ai(DATA_JOB, search_profile()).data["competencias_vaga"]
    assert skills[0] == {"nome": "Python", "tem": True} and {"nome": "Delta Lake", "tem": False} in skills


def test_the_jobs_skills_come_from_the_text_of_a_text_only_profile() -> None:
    skills = job_skills_for(DATA_JOB, search_profile(structured=None, text="Trabalho com Airflow"))
    assert {"nome": "Airflow", "tem": True} in skills and {"nome": "Python", "tem": False} in skills


def test_the_catalog_read_is_the_one_installed() -> None:
    class Db:
        def catalog(self) -> Catalog:
            return CATALOG

    assert use_catalog(Db()) is CATALOG and active_catalog() is CATALOG
