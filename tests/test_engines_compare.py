"""Engine vs Claude report (vagas.engines.compare)."""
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
