"""The robot's catalog: the rules module's Catalog (api/app/modules/rules) built from config/nomenclaturas.yaml,
until the areas become tables (docs/plan.md, step 1)."""
from __future__ import annotations

from functools import lru_cache

from app.modules.rules import Catalog

from .. import nomenclaturas


@lru_cache(maxsize=1)
def default_catalog() -> Catalog:
    return Catalog.build(nomenclaturas.carregar())
