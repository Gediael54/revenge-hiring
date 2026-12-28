"""The profile's lines in the other language (app.modules.enrichment.translations) and the jobs the engines write with them."""
from pathlib import Path

import pytest
import requests
import yaml

from conftest import CATALOG
from falsos import Resposta, bloquear_rede, perfil_engines, vaga  # noqa: F401
from test_banco import REST, _banco
from test_engines_pipeline import EN_JOB, ENGINES, TEXT_PROFILE, claude  # noqa: F401
from test_main import BancoFalso, _args, _pedido, ambiente  # noqa: F401
from vagas import __main__ as m
from app.modules.enrichment import translations

pytestmark = pytest.mark.usefixtures("bloquear_rede")

ENGLISH = {
    "Engenheira de dados, com Python e Airflow": "Data engineer, with Python and Airflow",
    "Dados": "Data",
    "Python, Airflow, SQL": "Python, Airflow, SQL",
    "Engenheira de dados": "Data engineer",
    "2022 - atual": "2022 - present",
    "Reduziu a carga de 3 h para 20 min com Python": "Reduced the load from 3 h to 20 min with Python",
}


class Store:
    def __init__(self, broken=False):
        self.rows, self.broken = [], broken

    def save_profile_translations(self, rows):
        if self.broken:
            raise requests.HTTPError("the person's line")
        self.rows += rows


def _profile(known=None):
    p = perfil_engines(structured=None, texto=TEXT_PROFILE)
    p.translations = {"en": dict(known)} if known else {}
    return p


@pytest.fixture
def translator(monkeypatch):
    """Claude's answers, from ENGLISH; `wrong` lines come with another number the first `times` times."""
    state = {"asked": [], "wrong": set(), "times": 1}

    def answer(prompt, schema, *, system):
        import json

        assert "Translate each line below to English" in prompt and "resume" in system
        lines = [json.loads(x) for x in prompt.split("Lines:\n")[1].splitlines()]
        state["asked"].append([x["text"] for x in lines])
        bad = state["wrong"] if len(state["asked"]) <= state["times"] else set()
        return {"lines": [{"n": x["n"], "text": "99 lines" if x["text"] in bad else f" {ENGLISH[x['text']]} "}
                          for x in lines] + [{"n": 999, "text": "nobody asked"}]}

    monkeypatch.setattr(translations, "claude_json", answer)
    return state


def test_a_job_in_the_other_language_is_written_without_claude(claude):  # noqa: F811
    english = vaga("Senior AI Engineer", company="Acme", description=EN_JOB)
    d = m.enrich_job(_profile(ENGLISH), english, ENGINES, manual=True).data
    assert claude == {"enrich": [], "write_parts": []}
    assert d["sobre_mim"].startswith("I am a data engineer, with Python and Airflow. At Acme Dados, I reduced the load")
    assert d["curriculo"]["experiencias"][0]["cargo"] == "Data engineer"
    m.enrich_job(_profile(), english, ENGINES, manual=True)  # a line is missing
    assert len(claude["write_parts"]) == 1


def test_the_table_is_read_by_profile_and_language_and_upserted():
    row = {"perfil_id": "p1", "language": "en", "source": "Dados", "text": "Data"}
    b, s = _banco(Resposta([row, {**row, "source": "Remoto", "text": "Remote"}]), Resposta(None))
    assert b.profile_translations() == {"p1": {"en": {"Dados": "Data", "Remoto": "Remote"}}}
    b.save_profile_translations([])
    b.save_profile_translations([row])
    read, write = s.chamadas
    assert read["url"] == write["url"] == f"{REST}/profile_translations"
    assert write["params"] == {"on_conflict": "perfil_id,language,source_hash"} and write["json"] == [row]
    assert write["headers"]["Prefer"].startswith("resolution=ignore-duplicates")  # never over a correction


def test_a_run_translates_before_the_manual_requests(ambiente, monkeypatch, translator, claude):  # noqa: F811
    import vagas.banco

    cfg = yaml.safe_load(Path(ambiente["config"]).read_text(encoding="utf-8"))
    Path(ambiente["config"]).write_text(yaml.safe_dump({**cfg, "ai": ENGINES}, allow_unicode=True), encoding="utf-8")
    banco = BancoFalso(perfis=[{"id": "p1", "nome": "Ana", "perfil": TEXT_PROFILE}],
                       pedidos=[_pedido(1, titulo="Senior AI Engineer", descricao=EN_JOB)])
    store = Store()
    banco.profile_translations = lambda: {"p1": {"en": {"Dados": "Data"}}}
    banco.save_profile_translations = store.save_profile_translations
    monkeypatch.setattr(vagas.banco, "Banco", lambda: banco)
    assert m.main(_args(ambiente, "--so-pedidos")) == 0
    assert len(store.rows) == len(ENGLISH) - 1 and claude["write_parts"] == []
    assert banco.inseridas[0]["sobre_mim"].startswith("I am a data engineer")
