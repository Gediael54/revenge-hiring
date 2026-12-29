#!/usr/bin/env python3
"""Re-decides the stored jobs with the match engine. Dry run by default: prints what would change.

    python scripts/redecide_jobs.py             # dry run, database from SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY
    python scripts/redecide_jobs.py --apply     # writes the changes

The track rules come from the same database, so apply the step 2 migrations there first.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from vagas.banco import Banco  # noqa: E402
from app.modules.enrichment import SearchProfile  # noqa: E402
from app.modules.enrichment.engines import use_catalog  # noqa: E402
from app.modules.matching import MatchSettings  # noqa: E402
from app.modules.enrichment.redecide import UNTOUCHED_BY_PERSON, plan  # noqa: E402

COLUMNS = ("id,titulo,empresa,url,origem,tipo_fonte,tipo,localizacao,atividades,requisitos,beneficios,salario,"
           "contrato,plano_saude,senioridade,aderente,motivo,status,match_rule,match_score,curriculo")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--apply", action="store_true", help="write the changes (default: dry run)")
    ap.add_argument("--threshold", type=int, default=MatchSettings().threshold)
    ap.add_argument("--only-new", action="store_true",
                    help="re-decide only the jobs in status Nova (the ones already ruled out stay as they are)")
    args = ap.parse_args()
    db = Banco()
    use_catalog(db)
    match = MatchSettings(threshold=args.threshold, tracks=db.track_rules(), eligibility=db.eligibility())
    for row in db.perfis_ativos():
        perfil = SearchProfile.from_row(row, {"incluir": ".", "excluir": "^$", "localizacao_ok": "."})
        p = plan(perfil, db.vagas_do_perfil(perfil.id, COLUMNS), match,
                 statuses=("Nova",) if args.only_new else UNTOUCHED_BY_PERSON)
        print(f"{perfil.name}: {len(p.updates)} a atualizar · {p.to_match} voltam para Nova · "
              f"{p.to_not_match} viram Não aderente · {p.needs_resume} aderentes sem currículo · {p.unchanged} iguais")
        if args.apply:
            for job_id, values in p.updates:
                db.atualizar_vaga(job_id, values)
    print("aplicado" if args.apply else "simulação: nada foi gravado (use --apply)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
