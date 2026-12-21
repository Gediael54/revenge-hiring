"""Re-decides the jobs already stored with the match engine (step 2 of docs/plan.md), so the list on the site
follows the same rules as new jobs. Used by scripts/redecide_jobs.py.

Only jobs the person has not acted on are touched (status Nova or Não aderente). A job that becomes a match
goes back to Nova only if it already has a resume; otherwise it keeps Não aderente and is counted as
"needs_resume" (the site's "Trazer de volta" generates it). Every touched job gets the engine's rule, reason
and score.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from app.modules.rules import Catalog, active_catalog

from .compare import job_from_row
from app.modules.matching import MatchSettings

from .adapters import decide

UNTOUCHED_BY_PERSON = ("Nova", "Não aderente")


@dataclass
class Plan:
    """What re-deciding one profile's jobs would change."""

    updates: list[tuple[int, dict]] = field(default_factory=list)   # (job id, new values)
    to_match: int = 0          # Não aderente -> Nova
    to_not_match: int = 0      # Nova -> Não aderente
    needs_resume: int = 0      # the engine says match, but there is no resume to show
    unchanged: int = 0


def plan(perfil, rows: list[dict], match: MatchSettings | None = None, catalog: Catalog | None = None,
         statuses: tuple[str, ...] = UNTOUCHED_BY_PERSON) -> Plan:
    """`statuses`: the statuses re-decided, a subset of UNTOUCHED_BY_PERSON (("Nova",) leaves the jobs already
    ruled out as they are)."""
    match = match or MatchSettings()
    statuses = tuple(s for s in statuses if s in UNTOUCHED_BY_PERSON)
    catalog = catalog or active_catalog()
    out = Plan()
    for row in rows:
        if row.get("status") not in statuses:
            continue
        d = decide(job_from_row(row), perfil, match=match, catalog=catalog)
        values = {"aderente": d.is_match, "motivo": d.reason, "match_rule": d.rule, "match_score": d.score}
        status = row["status"]
        if d.is_match and status == "Não aderente":
            if row.get("curriculo"):
                status, out.to_match = "Nova", out.to_match + 1
            else:
                out.needs_resume += 1
        elif not d.is_match and status == "Nova":
            status, out.to_not_match = "Não aderente", out.to_not_match + 1
        values["status"] = status
        if all(row.get(k) == v for k, v in values.items()):
            out.unchanged += 1
            continue
        out.updates.append((row["id"], values))
    return out
