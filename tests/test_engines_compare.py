"""Engine vs Claude report (vagas.engines.compare)."""
import requests

from falsos import perfil_engines, track_rules
from vagas.engines import MatchSettings
from vagas.engines import compare as cmp


def _row(titulo, aderente, **kw):
    return {"titulo": titulo, "empresa": "Acme", "url": f"https://x.example/{titulo}", "aderente": aderente,
            "motivo": "motivo do Claude", **kw}


def test_job_from_row_reads_the_stored_fields_as_the_description():
    job = cmp.job_from_row(_row("Engenheiro de Dados", True, tipo="Híbrido", requisitos="Python", localizacao="Recife"))
    assert job.titulo == "Engenheiro de Dados" and job.localizacao == "Recife" and job.modalidade == "Híbrido"
    assert job.descricao.splitlines() == ["Modelo de trabalho: Híbrido", "requisitos: Python"]
    bare = cmp.job_from_row({})
    assert bare.titulo == "" and bare.descricao == "" and bare.fonte == ""


def test_compare_counts_agreement_and_splits_the_disagreements():
    rows = [
        _row("Engenheiro de Dados", True, requisitos="Python, SQL"),          # both yes
        _row("Nurse", False),                                                  # both no (track)
        _row("Data Engineer", False, requisitos="Python"),                     # engine yes, Claude no
        _row("React Developer", True, requisitos="React"),                     # engine no, Claude yes
        _row("Engenheiro de Dados", True, match_rule="match"),                 # the engine's own: skipped
    ]
    r = cmp.compare(perfil_engines(cargos="Data Engineer", nao_quero="front-end"), rows, MatchSettings(tracks=track_rules()))
    assert (r.total, r.agree, r.agreement) == (4, 2, 50)
    assert [c.title for c in r.engine_yes_claude_no] == ["Data Engineer"]
    assert [c.title for c in r.engine_no_claude_yes] == ["React Developer"]
    assert r.engine_no_claude_yes[0].claude_reason == "motivo do Claude"


def test_an_empty_report_agrees_fully_and_defaults_apply():
    assert cmp.compare(perfil_engines(), []).agreement == 100


def test_markdown_has_the_table_and_the_cases_by_rule():
    rows = [_row("Data Engineer", False, requisitos="Python")] + [_row(f"React Developer {i}", True) for i in range(3)]
    r = cmp.compare(perfil_engines(cargos="Data Engineer", nao_quero="front-end"), rows, MatchSettings(tracks=track_rules()))
    md = cmp.as_markdown([r, cmp.ProfileReport("Vazio")], limit=2)
    assert "| Maria | 4 | 0% | 1 | 3 |" in md and "| Vazio | 0 | 100% | 0 | 0 |" in md
    assert "## Maria: Motor não, Claude sim (3)" in md and "Regras: unwanted_track 3" in md
    assert "- … e mais 1" in md and "## Vazio" not in md


class _JobsDb:
    """vagas.banco.Banco as compare_stored reads it; the first profile's database has no match_rule column."""

    def __init__(self, jobs):
        self.jobs, self.calls = jobs, []

    def perfis_ativos(self):
        return [{"id": "p1", "nome": "Maria Silva", "cargos": "Data Engineer"},
                {"id": "p2", "nome": "Ana", "cargos": "Data Engineer"}]

    def _get_tudo(self, table, params):
        self.calls.append((table, params["perfil_id"], params["select"].endswith(",match_rule")))
        if params["perfil_id"] == "eq.p1" and params["select"].endswith(",match_rule"):
            raise requests.HTTPError("column vagas.match_rule does not exist")
        return self.jobs


def test_compare_stored_reads_every_active_profile_and_falls_back_without_match_rule():
    db = _JobsDb([_row("Data Engineer", True, requisitos="Python"), _row("Nurse", True)])
    reports = cmp.compare_stored(db, MatchSettings(tracks=track_rules()))
    assert [(r.name, r.total, r.agree) for r in reports] == [("Maria Silva", 2, 1), ("Ana", 2, 1)]
    assert db.calls == [("vagas", "eq.p1", True), ("vagas", "eq.p1", False), ("vagas", "eq.p2", True)]


def test_rule_groups_largest_first_with_a_few_examples():
    rows = [_row(f"React Developer {i}", True) for i in range(4)] + [_row("Nurse", True), _row("Marketing", True)]
    r = cmp.compare(perfil_engines(cargos="Data Engineer", nao_quero="front-end"), rows, MatchSettings(tracks=track_rules()))
    groups = cmp.rule_groups(r.engine_no_claude_yes, examples=3)
    assert [(g.rule, g.count) for g in groups] == [("unwanted_track", 4), ("track", 2)]
    assert groups[0].examples == ["React Developer 0", "React Developer 1", "React Developer 2"]
    assert cmp.rule_groups([]) == []


def test_summary_has_first_names_and_counts_but_no_job_titles():
    rows = [_row("Data Engineer", False, requisitos="Python"), _row("React Developer", True)]
    r = cmp.compare(perfil_engines(cargos="Data Engineer", nao_quero="front-end"), rows, MatchSettings(tracks=track_rules()))
    r.name = "Maria Silva"
    md = cmp.as_summary([r, cmp.ProfileReport("")])
    assert "| Maria | 2 | 0% | 1 | 1 |" in md and "|  | 0 | 100% | 0 | 0 |" in md
    assert "- Maria, motor sim, Claude não: match 1" in md and "- Maria, motor não, Claude sim: unwanted_track 1" in md
    assert "Silva" not in md and "React Developer" not in md and "Acme" not in md
    assert cmp.first_name(None) == ""
