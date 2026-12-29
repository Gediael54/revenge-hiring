"""Dublês usados pelos testes de unidade: nada aqui fala com rede, banco ou com o `claude`.

Fica fora do conftest.py de propósito: assim a trava de rede não vale para tests/integracao.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
import requests

from app.modules.collection.sources.job_ad import DIRECT, JobAd


class Resposta:
    """Imita o pedaço de requests.Response que o código usa."""

    def __init__(self, dados=None, status_code: int = 200, text: str = ""):
        self._dados = dados
        self.status_code = status_code
        self.text = text

    def json(self):
        return self._dados

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")


@pytest.fixture
def bloquear_rede(monkeypatch):
    """Qualquer tentativa de sair para a rede ou chamar um processo derruba o teste."""

    def proibido(*a, **kw):
        raise AssertionError(f"teste tentou sair do processo: {a[:2]!r}")

    monkeypatch.setattr(requests.Session, "request", proibido)
    monkeypatch.setattr(subprocess, "run", proibido)


def falso_get_json(respostas: dict, chamadas: list | None = None):
    """get_json que devolve respostas[url] (ou chama respostas(url, kw) se for função) e anota as chamadas."""

    def _get_json(url, **kw):
        if chamadas is not None:
            chamadas.append((url, kw))
        if callable(respostas):
            return respostas(url, kw)
        return respostas.get(url)

    return _get_json


def vaga(title="Engenheiro de Dados", company="X", url="https://x.example/1", source="Greenhouse (x)", **kw) -> JobAd:
    kw.setdefault("location", "Brazil")
    return JobAd(source, kw.pop("source_type", DIRECT), title, company, url, **kw)


ESTRUTURADO = Path(__file__).parent / "fixtures" / "engines" / "perfil_estruturado.json"
PREF_ENGINES = {
    "cargos": "Engenheiro de Dados, AI Engineer, Desenvolvedor Python backend",
    "nao_quero": "front-end, mobile, QA, Analista de Dados/BI focado em dashboards e Power BI",
    "modalidades": ["Remoto"],
    "salario_minimo": 8000,
}


def perfil_estruturado() -> dict:
    """Structured "Meu Perfil" used by the engine tests (a fresh copy each time)."""
    return json.loads(ESTRUTURADO.read_text(encoding="utf-8"))


def perfil_engines(structured="padrao", texto="perfil em texto", **pref):
    """SearchProfile with the structured profile and lenient filters, for the engine tests."""
    from app.modules.collection.job_filter import JobFilter
    from app.modules.enrichment import SearchProfile

    return SearchProfile("p1", "Maria", texto, {**PREF_ENGINES, **pref},
                  JobFilter({"incluir": ".", "excluir": "^$", "localizacao_ok": "."}),
                  structured=perfil_estruturado() if structured == "padrao" else structured)


def track_rules():
    """A small, synthetic set of track rules for unit tests (the real ones are data, tested in
    tests/integracao/test_track_rules.py against the database)."""
    from app.modules.rules import TrackRules

    tracks = [
        {"id": "other", "label": "Other", "catalog_area": None, "is_fallback": True},
        {"id": "front", "label": "Front", "catalog_area": None, "is_fallback": False},
        {"id": "full", "label": "Full", "catalog_area": None, "is_fallback": False},
        {"id": "data", "label": "Data", "catalog_area": "engenharia_de_dados", "is_fallback": False},
        {"id": "ai", "label": "AI", "catalog_area": "ia_agentes_llm", "is_fallback": False},
        {"id": "bi", "label": "BI", "catalog_area": None, "is_fallback": False},
        {"id": "back", "label": "Back", "catalog_area": "backend", "is_fallback": False},
    ]
    rules = [
        {"track_id": "other", "position": 10, "kind": "title", "exclusive": True, "pattern": r"marketing|nurse"},
        {"track_id": "full", "position": 20, "kind": "title", "pattern": r"full[\s-]?stack"},
        {"track_id": "front", "position": 30, "kind": "title", "pattern": r"front[\s-]?end|\breact\b"},
        {"track_id": "data", "position": 40, "kind": "title", "pattern": r"data engineer|engenh\w* de dados"},
        {"track_id": "ai", "position": 50, "kind": "title", "pattern": r"\bai\b|\bia\b"},
        {"track_id": "bi", "position": 60, "kind": "title", "pattern": r"\bbi\b|analytics|analista de dados"},
        {"track_id": "back", "position": 70, "kind": "title", "pattern": r"back[\s-]?end|developer|desenvolvedor|software engineer"},
        {"track_id": "bi", "position": 900, "kind": "generic", "pattern": r"dados|\bdata\b"},
    ]
    neighbors = [{"track_id": "full", "neighbor_id": "back"},
                 {"track_id": "ai", "neighbor_id": "data", "closeness": "related"}]
    promotions = [{"from_track_id": "front", "to_track_id": "full", "pattern": r"\bjava\b|python"}]
    settings = [{"key": "tech_role_pattern", "value": r"analista de dados|developer"},
                {"key": "related_penalty", "value": "15"}]
    return TrackRules.from_rows(tracks, rules, neighbors, promotions, settings)


class LeitorDoCatalogo:
    """vagas.banco.Banco as --seco and --so-coletar use it: they only read the catalog."""

    lidos = 0

    def catalog(self):
        from conftest import CATALOG
        self.lidos += 1
        return CATALOG


def label_rules() -> dict[str, list[dict]]:
    """The rule tables of the job labels (Banco.label_rules): the seeded catalog and list rules, small track rules."""
    import importlib.util
    import json
    from pathlib import Path

    from app.modules.jobs import LABEL_TABLES

    api_tests = Path(__file__).parents[1] / "api" / "tests"
    # by path: "tests" is this suite's folder too
    spec = importlib.util.spec_from_file_location("listing_seed", api_tests / "listing_seed.py")
    seed = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(seed)
    tables = {
        **json.loads((api_tests / "fixtures" / "catalog_rows.json").read_text(encoding="utf-8")),
        **seed.seeded_listing_rows(),
        "tracks": [{"id": "other", "label": "Other", "catalog_area": None, "is_fallback": True}],
        "track_settings": [{"key": "tech_role_pattern", "value": "developer"}, {"key": "related_penalty", "value": "15"}],
    }
    return {t: tables.get(t, []) for t in LABEL_TABLES}
