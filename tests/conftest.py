"""The engines' catalog for every robot test: the seed of the catalog tables, the same snapshot the backend's
tests use (api/tests/fixtures/catalog_rows.json); tests/integracao/test_catalog.py checks it against the database.
Installed when this file is imported, before any test module."""
import json
from pathlib import Path

from app.modules.rules import Catalog, install

CATALOG_ROWS = Path(__file__).resolve().parents[1] / "api" / "tests" / "fixtures" / "catalog_rows.json"
CATALOG = Catalog.from_rows(json.loads(CATALOG_ROWS.read_text(encoding="utf-8")))
install(CATALOG)
