"""Engine vs Claude: re-decides, with the engine only, jobs Claude already decided, and lists where they differ.

Used by scripts/compare_with_claude.py (step 2 of docs/plan.md): every disagreement is either a rule to fix or a
case where the engine is right; when none is left, ai.triage and ai.enrichment can be turned off.

A stored job has no full description, only the fields Claude extracted (activities, requirements, benefits,
salary...); the engine reads those as the description, which is close to, but not the same as, what it gets live.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..modelos import PORTAL_DIRETO, Vaga
from .catalog import Catalog, default_catalog
from .scoring import MatchDecision, MatchSettings, decide

# stored columns that make up the description the engine reads
_TEXT_COLUMNS = ("atividades", "requisitos", "beneficios", "salario", "contrato", "plano_saude", "senioridade")


@dataclass(frozen=True)
class Disagreement:
    title: str
    company: str
    url: str
    claude_reason: str
    engine: MatchDecision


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
            by_rule: dict[str, int] = {}
            for c in cases:
                by_rule[c.engine.rule] = by_rule.get(c.engine.rule, 0) + 1
            md.append("Regras: " + ", ".join(f"{k} {n}" for k, n in sorted(by_rule.items(), key=lambda x: -x[1])))
            for c in cases[:limit]:
                md.append(f"- {c.title} ({c.company}) — motor: {c.engine.reason} — Claude: {c.claude_reason}")
            if len(cases) > limit:
                md.append(f"- … e mais {len(cases) - limit}")
    return "\n".join(md) + "\n"
