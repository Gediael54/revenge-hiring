"""Engine vs Claude: re-decides, with the engine only, jobs Claude already decided, and lists where they differ.

Used by scripts/compare_with_claude.py (step 2 of docs/plan.md): every disagreement is either a rule to fix or a
case where the engine is right; when none is left, ai.triage and ai.enrichment can be turned off.

A stored job has no full description, only the fields Claude extracted (activities, requirements, benefits,
salary...); the engine reads those as the description, which is close to, but not the same as, what it gets live.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import requests

from ..modelos import PORTAL_DIRETO, Vaga
from ..perfis import Perfil
from app.modules.rules import Catalog
from .catalog import default_catalog
from app.modules.matching import MatchDecision, MatchSettings

from .adapters import decide

# stored columns that make up the description the engine reads
_TEXT_COLUMNS = ("atividades", "requisitos", "beneficios", "salario", "contrato", "plano_saude", "senioridade")
# what compare_stored reads from table vagas
COLUMNS = ("perfil_id,titulo,empresa,url,origem,tipo_fonte,tipo,localizacao,atividades,requisitos,beneficios,"
           "salario,contrato,plano_saude,senioridade,aderente,motivo")
# a profile row as the robot reads it, without the collection filters (every stored job is compared)
_NO_FILTER = {"incluir": ".", "excluir": "^$", "localizacao_ok": "."}


@dataclass(frozen=True)
class Disagreement:
    title: str
    company: str
    url: str
    claude_reason: str
    engine: MatchDecision


@dataclass(frozen=True)
class RuleGroup:
    """Disagreements the same engine rule caused, with a few job titles as examples."""
    rule: str
    count: int
    examples: list[str]


@dataclass
class ProfileReport:
    name: str
    total: int = 0
    agree: int = 0
    engine_yes_claude_no: list[Disagreement] = field(default_factory=list)
    engine_no_claude_yes: list[Disagreement] = field(default_factory=list)

    @property
    def agreement(self) -> int:
        """Percent of jobs both decided the same way (100 when there is nothing to compare)."""
        return round(100 * self.agree / self.total) if self.total else 100


def job_from_row(row: dict) -> Vaga:
    """A stored job (table vagas) as the engine reads a job from a source."""
    lines = [f"{c}: {row[c]}" for c in _TEXT_COLUMNS if row.get(c)]
    modality = row.get("tipo") or ""
    if modality:
        lines.insert(0, f"Modelo de trabalho: {modality}")
    return Vaga(row.get("origem") or "", row.get("tipo_fonte") or PORTAL_DIRETO, row.get("titulo") or "",
                row.get("empresa") or "", row.get("url") or "", localizacao=row.get("localizacao") or "",
                modalidade=modality, descricao="\n".join(lines))


def claude_decided(row: dict) -> bool:
    """Rows Claude decided: no engine rule stored (the column is missing in databases before step 2)."""
    return not row.get("match_rule")


def compare(perfil, rows: list[dict], match: MatchSettings | None = None,
            catalog: Catalog | None = None) -> ProfileReport:
    match = match or MatchSettings()
    catalog = catalog or default_catalog()
    report = ProfileReport(perfil.nome)
    for row in rows:
        if not claude_decided(row):
            continue
        claude = bool(row.get("aderente"))
        engine = decide(job_from_row(row), perfil, threshold=match.threshold, catalog=catalog, tracks=match.tracks)
        report.total += 1
        if engine.is_match == claude:
            report.agree += 1
            continue
        case = Disagreement(row.get("titulo") or "", row.get("empresa") or "", row.get("url") or "",
                            row.get("motivo") or "", engine)
        (report.engine_yes_claude_no if engine.is_match else report.engine_no_claude_yes).append(case)
    return report


def compare_stored(db, match: MatchSettings | None = None, catalog: Catalog | None = None) -> list[ProfileReport]:
    """compare() for every active profile over its stored jobs; db is a vagas.banco.Banco (only read)."""
    reports = []
    for row in db.perfis_ativos():
        perfil = Perfil.do_banco(row, _NO_FILTER)
        where = {"perfil_id": f"eq.{perfil.id}"}
        try:
            jobs = db._get_tudo("vagas", {**where, "select": COLUMNS + ",match_rule"})
        except requests.HTTPError:   # a database before step 2 has no match_rule: every job there is Claude's
            jobs = db._get_tudo("vagas", {**where, "select": COLUMNS})
        reports.append(compare(perfil, jobs, match, catalog))
    return reports


def rule_groups(cases: list[Disagreement], examples: int = 5) -> list[RuleGroup]:
    """The disagreements by the engine rule that decided them, largest group first (ties by rule name)."""
    by_rule: dict[str, list[str]] = {}
    for c in cases:
        by_rule.setdefault(c.engine.rule, []).append(c.title)
    groups = [RuleGroup(rule, len(titles), titles[:examples]) for rule, titles in by_rule.items()]
    return sorted(groups, key=lambda g: (-g.count, g.rule))


def first_name(name: str) -> str:
    return (name or "").split(" ")[0]


def as_markdown(reports: list[ProfileReport], limit: int = 40) -> str:
    """The agreement table, then, per profile, the disagreements grouped by the engine rule."""
    md = ["| Perfil | Vagas | Concordância | Motor sim, Claude não | Motor não, Claude sim |", "|---|---|---|---|---|"]
    md += [f"| {r.name} | {r.total} | {r.agreement}% | {len(r.engine_yes_claude_no)} | {len(r.engine_no_claude_yes)} |"
           for r in reports]
    for r in reports:
        for heading, cases in (("Motor sim, Claude não", r.engine_yes_claude_no),
                               ("Motor não, Claude sim", r.engine_no_claude_yes)):
            if not cases:
                continue
            md += ["", f"## {r.name}: {heading} ({len(cases)})"]
            md.append("Regras: " + ", ".join(f"{g.rule} {g.count}" for g in rule_groups(cases)))
            for c in cases[:limit]:
                md.append(f"- {c.title} ({c.company}) — motor: {c.engine.reason} — Claude: {c.claude_reason}")
            if len(cases) > limit:
                md.append(f"- … e mais {len(cases) - limit}")
    return "\n".join(md) + "\n"


def as_summary(reports: list[ProfileReport]) -> str:
    """The agreement table and the disagreement counts by rule, for the CI run summary: first names only, no job
    titles or companies."""
    md = ["### Motor x Claude (passo 2)", "",
          "| Perfil | Vagas | Concordância | Motor sim, Claude não | Motor não, Claude sim |", "|---|---|---|---|---|"]
    for r in reports:
        md.append(f"| {first_name(r.name)} | {r.total} | {r.agreement}% | {len(r.engine_yes_claude_no)} "
                  f"| {len(r.engine_no_claude_yes)} |")
    md.append("")
    for r in reports:
        for heading, cases in (("motor sim, Claude não", r.engine_yes_claude_no),
                               ("motor não, Claude sim", r.engine_no_claude_yes)):
            if cases:
                rules = ", ".join(f"{g.rule} {g.count}" for g in rule_groups(cases))
                md.append(f"- {first_name(r.name)}, {heading}: {rules}")
    return "\n".join(md) + "\n"
