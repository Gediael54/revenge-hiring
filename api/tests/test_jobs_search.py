"""The search box as a database query (app.modules.jobs.search): the same as the site's databaseQuery for
every recorded input (tests/fixtures/search_query_parity.json)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from app.modules.jobs import search_query

CASES = json.loads(
    (Path(__file__).parent / "fixtures" / "search_query_parity.json").read_text(encoding="utf-8")
)


@pytest.mark.parametrize("case", CASES, ids=[str(i) for i in range(len(CASES))])
def test_same_query_as_the_site(case: dict[str, Any]) -> None:
    assert search_query(case["args"][0]) == case["output"]
