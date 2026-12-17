"""The post rules cases shared with the site (web/tests/posts-rules.test.ts reads the same file): the robot's check
(vagas.content.rules) and the site's port (web/lib/posts/rules.ts) must give the same results on the same rows."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from vagas.content import rules

CASES = json.loads((Path(__file__).parent / "fixtures" / "post_rules" / "cases.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("case", CASES["cases"], ids=lambda c: c["name"])
def test_shared_case(case):
    results = rules.check(case["text"], case["topic"], rules.load(CASES["rows"], case["draft"]))
    assert [r.id for r in results] == case["checked"]
    assert [r.id for r in results if not r.passed] == case["failed"]
