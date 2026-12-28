"""The repository's config/fontes.yaml: its filters, its base of sites and what it leaves to Claude."""

import yaml

from app.modules.collection import JobAd, JobFilter
from app.modules.collection.base_sites import base_sites
from app.robot.daily_run import CONFIG
from app.robot.processing import AiSettings, match_threshold
from tests.robot_samples import CATALOG, ad

CFG = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))


def _ad(
    title: str, place: str = "Brazil", source: str = "Greenhouse (x)", days: int = 1, mode: str = ""
) -> JobAd:
    job = ad(title, source=source, days=days)
    job.location, job.work_mode = place, mode
    return job


def test_the_filter() -> None:
    f = JobFilter(CFG["filtro"])
    assert f.accepts(_ad("Senior Data Engineer"))
    assert f.accepts(_ad("AI Engineer - Agents & MCP"))
    assert f.accepts(_ad("Engenheiro de Agentes de IA"))
    assert not f.accepts(_ad("Agente Stone - Consultor(a) Comercial Externo"))
    assert f.accepts(_ad("Engenheiro de Inteligência Artificial Pleno - Setor Marketing", source="Gupy"))
    assert f.accepts(_ad("Product Designer, AI"))  # in the area (AI): the decision comes later
    assert not f.accepts(_ad("Vendedor Interno"))
    assert not f.accepts(_ad("Estágio em Dados", source="Gupy"))
    assert not f.accepts(_ad("Data Engineer", place="Berlin, Germany"))
    assert f.accepts(_ad("Data Engineer", place="Berlin", source="LinkedIn Vagas"))
    # how recent a job is belongs to the collection window (app.modules.collection.daily), not to the filter
    assert f.accepts(_ad("Data Engineer", days=30)) and not f.is_recent(_ad("Data Engineer", days=30))


def test_the_filter_with_the_configured_work_modes() -> None:
    f = JobFilter(CFG["filtro"], CFG["preferencias"]["modalidades"])
    assert f.accepts(_ad("Desenvolvedor Python Pleno", source="Gupy"))
    assert f.accepts(_ad("Senior Applied AI Engineer - Sales Agents"))
    # the quick filter only stops what is clearly outside: BI and front-end are decided later
    assert f.accepts(_ad("Analista de BI Sênior", source="Gupy"))
    assert f.accepts(_ad("Desenvolvedor Front-end React", source="Gupy"))
    assert not f.accepts(_ad("Recepcionista", source="Gupy"))
    assert f.accepts(_ad("Engenheiro de Dados", source="Gupy", mode="Remoto"))
    assert not f.accepts(_ad("Engenheiro de Dados", source="Gupy", mode="Híbrido"))
    assert f.accepts(_ad("Engenheiro de Dados", source="Gupy"))


def test_the_base_of_sites_is_covered() -> None:
    base = base_sites(CFG)
    assert len(base) > 100
    assert all(site["url"].startswith("https://") and site["empresa"] for site in base)


def test_the_default_areas_are_in_the_catalog() -> None:
    assert CFG["areas_padrao"] and set(CFG["areas_padrao"]) <= set(CATALOG.areas)


def test_claude_only_writes_what_the_engines_cannot() -> None:
    """The engines decide and read the job's fields (2026-12-21) and write the resume and the "Sobre Mim"
    (2026-12-23); Claude writes only the jobs of the fallback."""
    assert AiSettings.from_config(CFG) == AiSettings(
        decision=False, triage=False, enrichment=False, about_me=False, resume=False, fallback=True
    )
    assert match_threshold(CFG) == 25
