#!/usr/bin/env python3
"""Engine vs Claude on the jobs already stored: agreement per profile and the list of disagreements (markdown).

    python scripts/compare_with_claude.py --jobs-env .env.producao [--out report.md]

The jobs and profiles come from the database named in --jobs-env (read only); the track rules from the database
in the environment (SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY), so rules not yet deployed can be measured against
production jobs. The report names people and companies: keep it out of the repository.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from vagas.banco import Banco  # noqa: E402
from vagas.engines import MatchSettings  # noqa: E402
from vagas.engines.compare import as_markdown, compare  # noqa: E402
from vagas.perfis import Perfil  # noqa: E402

COLUMNS = ("perfil_id,titulo,empresa,url,origem,tipo_fonte,tipo,localizacao,atividades,requisitos,beneficios,"
           "salario,contrato,plano_saude,senioridade,aderente,motivo")


def read_env(path: str) -> dict[str, str]:
    values = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            values[k.strip()] = v.strip().strip('"').strip("'")
    return values


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--jobs-env", required=True, help="env file of the database with the jobs (read only)")
    ap.add_argument("--out", help="write the report here instead of stdout")
    ap.add_argument("--threshold", type=int, default=MatchSettings().threshold)
    args = ap.parse_args()

    env = read_env(args.jobs_env)
    jobs_db = Banco(env["SUPABASE_URL"], env["SUPABASE_SERVICE_ROLE_KEY"])
    match = MatchSettings(threshold=args.threshold, tracks=Banco().track_rules())
    reports = []
    for row in jobs_db.perfis_ativos():
        perfil = Perfil.do_banco(row, {"incluir": ".", "excluir": "^$", "localizacao_ok": "."})
        where = {"perfil_id": f"eq.{perfil.id}"}
        try:
            jobs = jobs_db._get_tudo("vagas", {**where, "select": COLUMNS + ",match_rule"})
        except requests.HTTPError:   # a database before step 2 has no match_rule: every job there is Claude's
            jobs = jobs_db._get_tudo("vagas", {**where, "select": COLUMNS})
        reports.append(compare(perfil, jobs, match))
    text = as_markdown(reports)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
