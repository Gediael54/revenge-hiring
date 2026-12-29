"""The search terms of the sources that search by keyword: the config's, plus the ones of the catalog's areas
and of the profiles."""

from __future__ import annotations

import logging
from collections.abc import Iterable, Mapping
from typing import Any

from app.modules.rules import Catalog

log = logging.getLogger(__name__)

BY_SOURCE = ("linkedin", "gupy", "solides")
SHARED = ("workday_termos", "termos_portais")


def with_terms(cfg: dict[str, Any], extras: Iterable[str]) -> dict[str, Any]:
    """A copy of ``cfg`` with ``extras`` at the end of the lists of terms. "AI engineer" and "ai engineer" are
    the same term: the first one stays."""
    extras = list(extras)
    if not extras:
        return cfg

    def merged(terms: Iterable[str]) -> list[str]:
        seen: dict[str, str] = {}
        for t in [*terms, *extras]:
            seen.setdefault(t.casefold(), t)
        return list(seen.values())

    by_source: Mapping[str, Any] = {
        s: {**cfg[s], "termos": merged(cfg[s].get("termos", []))} for s in BY_SOURCE if s in cfg
    }
    return {**cfg, **by_source, **{k: merged(cfg.get(k, [])) for k in SHARED}}


def with_area_terms(cfg: dict[str, Any], catalog: Catalog) -> dict[str, Any]:
    """The terms of the areas in cfg["areas_padrao"]; an area the catalog lacks is skipped with a warning."""
    areas = cfg.get("areas_padrao") or []
    for area in areas:
        if area not in catalog.areas:
            log.warning("area not in the catalog: %s", area)
    return with_terms(cfg, catalog.search_terms(areas)) if areas else cfg
