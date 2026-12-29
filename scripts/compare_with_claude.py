#!/usr/bin/env python3
"""Engine vs Claude on the jobs already stored: agreement per profile and the list of disagreements (markdown).

    python scripts/compare_with_claude.py [--jobs-env .env.producao] [--rules-json rules.json] [--out report.md]
    python scripts/compare_with_claude.py --summary "$GITHUB_STEP_SUMMARY"     # CI: agreement table only

Only reads. The jobs and profiles come from the database named in --jobs-env, or from the environment
(SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY) without it. The track rules come from the environment's database, or
from --rules-json (an object with the rows of the five track tables, as PostgREST returns them), so rules not yet
deployed can be measured against production jobs. The full report names people and companies: keep it out of the
repository; the summary has only profile codes and counts. With --summary the script never fails: a database
without the track tables yet gets a line saying so.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from vagas.banco import Banco  # noqa: E402
from app.modules.enrichment.engines import use_catalog  # noqa: E402
from app.modules.matching import MatchSettings  # noqa: E402
from app.modules.enrichment.compare import as_markdown, as_summary, compare_stored  # noqa: E402
from app.modules.rules import TrackRules  # noqa: E402

TRACK_TABLES = ("tracks", "track_rules", "track_neighbors", "track_promotions", "track_settings")


def read_env(path: str) -> dict[str, str]:
    values = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            values[k.strip()] = v.strip().strip('"').strip("'")
    return values


def run(args) -> str:
    """The report: the full one, or the summary."""
    if args.jobs_env:
        env = read_env(args.jobs_env)
        jobs_db = Banco(env["SUPABASE_URL"], env["SUPABASE_SERVICE_ROLE_KEY"])
    else:
        jobs_db = Banco()
    # the catalog lives with the rules: in the environment's database
    use_catalog(Banco())
    if args.rules_json:
        data = json.loads(Path(args.rules_json).read_text(encoding="utf-8"))
        rules = TrackRules.from_rows(*(data.get(t) or [] for t in TRACK_TABLES))
    else:
        rules = Banco().track_rules()
    # who may apply (affirmative groups, places) comes from the same database as the rules
    eligibility = Banco().eligibility()
    reports = compare_stored(jobs_db, MatchSettings(threshold=args.threshold, tracks=rules, eligibility=eligibility))
    return as_summary(reports) if args.summary else as_markdown(reports)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--jobs-env", help="env file of the database with the jobs (default: the environment)")
    ap.add_argument("--rules-json", help="track rules from this file instead of the environment's database")
    ap.add_argument("--out", help="write the report here instead of stdout")
    ap.add_argument("--summary", help="append the agreement table (no job titles) to this file, e.g. "
                                      "$GITHUB_STEP_SUMMARY; never fails")
    ap.add_argument("--threshold", type=int, default=MatchSettings().threshold)
    args = ap.parse_args()

    if not args.summary:
        text = run(args)
        if args.out:
            Path(args.out).write_text(text, encoding="utf-8")
        else:
            sys.stdout.write(text)
        return 0
    try:
        text = run(args)
    except Exception as e:  # noqa: BLE001 - a report must never fail the robot's run
        status = getattr(getattr(e, "response", None), "status_code", None)
        why = f"{type(e).__name__} {status}" if status else type(e).__name__
        text = (f"### Motor x Claude (passo 2)\n\nComparação não rodou ({why}): as tabelas de frentes "
                "(migrations do passo 1 e 2) já estão neste banco?\n")
    with open(args.summary, "a", encoding="utf-8") as f:
        f.write(text)
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
