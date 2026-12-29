"""The day's posts from the robot's side: the entry point (python -m vagas.content) and what the database is asked."""
import runpy
from datetime import date

import pytest

from falsos import LeitorDoCatalogo, Resposta, bloquear_rede  # noqa: F401
from test_banco import REST, _banco
import vagas.banco
from app.modules.content.drafting import job
from vagas.content import __main__ as entry

pytestmark = pytest.mark.usefixtures("bloquear_rede")

ROWS = [{"id": "x", "position": 1}]


def test_main_runs_against_the_database(monkeypatch):
    seen = []
    banco = LeitorDoCatalogo()
    monkeypatch.setattr(vagas.banco, "Banco", lambda: banco)
    monkeypatch.setattr(job, "run", lambda b: seen.append(b) or 3)
    assert entry.main() == 0 and seen == [banco] and banco.lidos == 1


@pytest.mark.filterwarnings("ignore:.*found in sys.modules")
def test_module_entry_point(monkeypatch):
    monkeypatch.setattr(vagas.banco, "Banco", LeitorDoCatalogo)
    monkeypatch.setattr(job, "run", lambda b: 0)
    with pytest.raises(SystemExit) as e:
        runpy.run_module("vagas.content", run_name="__main__")
    assert e.value.code == 0


# ---------------------------------------------------------------- database access
def test_banco_post_queries():
    b, s = _banco(Resposta([{"daily_drafts_enabled": False}]), Resposta(ROWS), Resposta([{"id": 1}]),
                  Resposta([]), Resposta([{"id": 7}]), Resposta([{"topic_key": "python"}]), Resposta(None))
    day = date(2026, 12, 16)
    assert b.post_settings() == {"daily_drafts_enabled": False}
    assert b.post_rules() == ROWS
    assert b.has_post("p1", day) is True
    assert b.has_post("p1", day) is False
    assert b.recent_matching_jobs("p1", day) == [{"id": 7}]
    assert b.recent_topics("p1", day) == {"python"}
    b.insert_post({"perfil_id": "p1"})
    urls = [(c["metodo"], c["url"]) for c in s.chamadas]
    assert urls[0] == ("GET", f"{REST}/post_settings") and urls[-1] == ("POST", f"{REST}/posts")
    assert s.chamadas[2]["params"]["created_on"] == "eq.2026-12-16"
    assert s.chamadas[4]["params"] == {"perfil_id": "eq.p1", "aderente": "eq.true", "coletada_em": "gte.2026-12-16",
                                       "select": "id,url,atividades,requisitos,competencias_vaga"}
    assert s.chamadas[-1]["json"] == {"perfil_id": "p1"}


def test_banco_reads_carousel_rules():
    b, s = _banco(Resposta(ROWS))
    assert b.carousel_rules() == ROWS
    assert s.chamadas[0]["url"] == f"{REST}/carousel_rules" and s.chamadas[0]["params"]["order"] == "position"


def test_banco_reads_the_tip_tables():
    rows = [{"x": 1}]
    b, s = _banco(*[Resposta(rows) for _ in range(6)], Resposta([{"tip_id": "a"}, {"tip_id": "b"}]))
    assert b.doc_sources() == rows and b.tips() == rows and b.carousel_templates() == rows
    assert b.tip_rules() == rows and b.problem_phrases() == rows and b.content_focus() == rows
    assert b.used_tips("p1") == {"a", "b"}
    tables = [c["url"].rsplit("/", 1)[1] for c in s.chamadas]
    assert tables == ["doc_sources", "tips", "carousel_templates", "tip_rules", "problem_phrases", "content_focus",
                      "posts"]
    assert s.chamadas[-1]["params"] == {"perfil_id": "eq.p1", "tip_id": "not.is.null", "select": "tip_id"}
    assert s.chamadas[0]["url"] == f"{REST}/doc_sources"
