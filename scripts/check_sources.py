"""Checks every career site the robot covers and records the result on the "Sites de carreira" screen.

    SUPABASE_URL=… SUPABASE_SERVICE_ROLE_KEY=… python scripts/check_sources.py           # check and save
    python scripts/check_sources.py --dry-run                                            # only print
"""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from app.modules.collection import health  # noqa: E402
from app.modules.collection.base_sites import base_sites  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="print only, do not write to the database")
    args = ap.parse_args()
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    cfg = yaml.safe_load((ROOT / "config" / "fontes.yaml").read_text(encoding="utf-8"))

    banco = None
    extra: list[dict] = []
    if not args.dry_run:
        from vagas.banco import Banco

        banco = Banco()
        base_urls = {s["url"] for s in base_sites(cfg)}
        extra = [s for s in banco.sites_carreira() if s["url"] not in base_urls]

    results = health.check_all(cfg, extra)
    for r in sorted(results, key=lambda x: (x["last_error"] is None, x["url"])):
        status = f"ERRO: {r['last_error']}" if r["last_error"] else f"{r['last_found_count'] if r['last_found_count'] is not None else 'ok'}"
        print(f"{status:>45}  {r['url']}")
    ok = sum(1 for r in results if not r["last_error"])
    print(f"\n{ok} de {len(results)} fontes OK")
    if banco:
        banco.record_site_status(results)
        print("resultado gravado na tela Sites de carreira")
    return 0


if __name__ == "__main__":
    sys.exit(main())
