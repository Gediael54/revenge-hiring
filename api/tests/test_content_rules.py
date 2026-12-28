"""The post rules on the table's rows (tests/fixtures/post_rules.json: the rows and 33 texts)."""

import json
from pathlib import Path
from typing import Any

import pytest

from app.modules.content import PostRule, rules

CASES = json.loads((Path(__file__).parent / "fixtures" / "post_rules.json").read_text(encoding="utf-8"))
ROWS = CASES["rows"]


@pytest.mark.parametrize("case", CASES["cases"], ids=lambda c: c["name"])
def test_case(case: dict[str, Any]) -> None:
    results = rules.check(case["text"], case["topic"], rules.load(ROWS, case["draft"]))
    assert [r.id for r in results] == case["checked"]
    assert [r.id for r in results if not r.passed] == case["failed"]


def test_rules_come_in_order_without_the_inactive_ones() -> None:
    row: dict[str, Any] = {"kind": "no_links", "label": "L", "params": None}
    rows = [
        {**row, "id": "b", "position": 2},
        {**row, "id": "off", "position": 3, "active": False},
        {**row, "id": "tip", "position": 4, "applies_to": ["tip"]},
        {**row, "id": "a", "position": 1},
    ]
    assert [r.id for r in rules.load(rows, "single")] == ["a", "b"]
    assert [r.id for r in rules.load(rows)] == ["a", "b", "tip"]


def test_an_unknown_kind_is_an_error() -> None:
    with pytest.raises(ValueError, match="unknown post rule kind: nope"):
        rules.check("x", "y", [PostRule("x", "nope", {}, "X")])


@pytest.mark.parametrize(
    ("post", "kind"),
    [
        ({"format": "single", "tip_id": "t"}, "single"),
        ({"format": "carousel", "tip_id": None}, "story"),
        ({"format": "carousel", "tip_id": "t"}, "tip"),
    ],
)
def test_the_kind_of_draft(post: dict[str, Any], kind: str) -> None:
    assert rules.draft_kind(post) == kind


def test_checking_again_keeps_the_results_of_the_slides_after_the_texts() -> None:
    slides = {"id": "slide_count", "label": "Quadros", "passed": True}
    old = {"id": "no_links", "label": "Antigo", "passed": True}
    post = {"format": "carousel", "tip_id": None, "topic_label": "Airflow", "rule_results": [slides, old]}
    results = rules.recheck(post, "Airflow em https://x.com", ROWS)
    assert results[-1] == slides
    assert [r["id"] for r in results].count("no_links") == 1
    assert not next(r for r in results if r["id"] == "no_links")["passed"]
