"""Engine vs Claude over the stored jobs."""

from typing import Any

from app.modules.enrichment import compare as cmp
from app.modules.matching import MatchSettings
from tests.enrichment_samples import search_profile, track_rules


def _row(titulo: str, aderente: bool, **kw: object) -> dict[str, Any]:
    return {
        "titulo": titulo,
        "empresa": "Acme",
        "url": f"https://x.example/{titulo}",
        "aderente": aderente,
        "motivo": "motivo do Claude",
        **kw,
    }


def test_job_from_row_reads_the_stored_fields_as_the_description() -> None:
    job = cmp.job_from_row(
        _row("Engenheiro de Dados", True, tipo="Híbrido", requisitos="Python", localizacao="Recife")
    )
    assert job.title == "Engenheiro de Dados" and job.location == "Recife" and job.work_mode == "Híbrido"
    assert job.description.splitlines() == ["Modelo de trabalho: Híbrido", "requisitos: Python"]
    bare = cmp.job_from_row({})
    assert bare.title == "" and bare.description == "" and bare.source == ""


def test_compare_counts_agreement_and_splits_the_disagreements() -> None:
    rows = [
        _row("Engenheiro de Dados", True, requisitos="Python, SQL"),  # both yes
        _row("Nurse", False),  # both no (track)
        _row("Data Engineer", False, requisitos="Python"),  # engine yes, Claude no
        _row("React Developer", True, requisitos="React"),  # engine no, Claude yes
        _row("Engenheiro de Dados", True, match_rule="match"),  # the engine's own: skipped
    ]
    r = cmp.compare(
        search_profile(cargos="Data Engineer", nao_quero="front-end"),
        rows,
        MatchSettings(tracks=track_rules()),
    )
    assert (r.total, r.agree, r.agreement) == (4, 2, 50)
    assert [c.title for c in r.engine_yes_claude_no] == ["Data Engineer"]
    assert [c.title for c in r.engine_no_claude_yes] == ["React Developer"]
    assert r.engine_no_claude_yes[0].claude_reason == "motivo do Claude"


def test_an_empty_report_agrees_fully_and_defaults_apply() -> None:
    assert cmp.compare(search_profile(), []).agreement == 100


def test_markdown_has_the_table_and_the_cases_by_rule() -> None:
    rows = [_row("Data Engineer", False, requisitos="Python")] + [
        _row(f"React Developer {i}", True) for i in range(3)
    ]
    r = cmp.compare(
        search_profile(cargos="Data Engineer", nao_quero="front-end"),
        rows,
        MatchSettings(tracks=track_rules()),
    )
    md = cmp.as_markdown([r, cmp.ProfileReport("Vazio")], limit=2)
    assert "| Maria | 4 | 0% | 1 | 3 |" in md and "| Vazio | 0 | 100% | 0 | 0 |" in md
    assert "## Maria: Motor não, Claude sim (3)" in md and "Regras: unwanted_track 3" in md
    assert "- … e mais 1" in md and "## Vazio" not in md


class _JobsDb:
    """The robot's database as compare_stored reads it."""

    def __init__(self, jobs: list[dict[str, Any]]) -> None:
        self.jobs = jobs
        self.calls: list[tuple[str, str]] = []

    def active_profiles(self) -> list[dict[str, Any]]:
        return [
            {"id": "p1", "nome": "Maria Silva", "cargos": "Data Engineer"},
            {"id": "p2", "nome": "Ana", "cargos": "Data Engineer"},
        ]

    def profile_jobs(self, profile_id: str, columns: str) -> list[dict[str, Any]]:
        self.calls.append((profile_id, columns))
        return self.jobs


def test_compare_stored_reads_every_active_profile() -> None:
    db = _JobsDb([_row("Data Engineer", True, requisitos="Python"), _row("Nurse", True)])
    reports = cmp.compare_stored(db, MatchSettings(tracks=track_rules()))
    assert [(r.name, r.total, r.agree) for r in reports] == [("Maria Silva", 2, 1), ("Ana", 2, 1)]
    assert db.calls == [("p1", cmp.COLUMNS), ("p2", cmp.COLUMNS)]


def test_rule_groups_largest_first_with_a_few_examples() -> None:
    rows = [_row(f"React Developer {i}", True) for i in range(4)] + [
        _row("Nurse", True),
        _row("Marketing", True),
    ]
    r = cmp.compare(
        search_profile(cargos="Data Engineer", nao_quero="front-end"),
        rows,
        MatchSettings(tracks=track_rules()),
    )
    groups = cmp.rule_groups(r.engine_no_claude_yes, examples=3)
    assert [(g.rule, g.count) for g in groups] == [("unwanted_track", 4), ("track", 2)]
    assert groups[0].examples == ["React Developer 0", "React Developer 1", "React Developer 2"]
    assert cmp.rule_groups([]) == []


def test_summary_has_profile_codes_and_counts_but_no_job_titles() -> None:
    rows = [_row("Data Engineer", False, requisitos="Python"), _row("React Developer", True)]
    r = cmp.compare(
        search_profile(cargos="Data Engineer", nao_quero="front-end"),
        rows,
        MatchSettings(tracks=track_rules()),
    )
    r.name, r.label = "Maria Silva", "1a2b3c4d"
    md = cmp.as_summary([r, cmp.ProfileReport("")])
    assert "| 1a2b3c4d | 2 | 0% | 1 | 1 |" in md and "|  | 0 | 100% | 0 | 0 |" in md
    assert (
        "- 1a2b3c4d, motor sim, Claude não: match 1" in md
        and "- 1a2b3c4d, motor não, Claude sim: unwanted_track 1" in md
    )
    assert "Maria" not in md and "React Developer" not in md and "Acme" not in md
