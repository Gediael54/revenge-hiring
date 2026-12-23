"""The version that says whether stored labels are still good, and the rules kept between requests."""

from __future__ import annotations

import json
from typing import Any

from app.modules.jobs import LABEL_TABLES, Labeler
from app.modules.jobs.labels import LabelerCache, get_labeler_cache
from tests.conftest import CATALOG_ROWS, FakeClock
from tests.listing_seed import seeded_listing_rows
from tests.rules_samples import track_rows


def rule_tables() -> dict[str, list[dict[str, Any]]]:
    rows = {
        **json.loads(CATALOG_ROWS.read_text(encoding="utf-8")),
        **{t: [dict(r) for r in found] for t, found in track_rows().items()},
        **seeded_listing_rows(),
    }
    return {t: rows[t] for t in LABEL_TABLES}


def test_the_version_changes_with_a_rule_and_not_with_the_order_of_the_rows() -> None:
    version = Labeler(rule_tables()).version
    backwards = {t: rows[::-1] for t, rows in rule_tables().items()}
    assert Labeler(backwards).version == version
    changed = rule_tables()
    changed["salary_bands"][0]["max_monthly"] = 6000
    assert Labeler(changed).version != version


def test_only_labels_of_the_current_rules_are_good() -> None:
    labeler = Labeler(rule_tables())
    assert labeler.is_current({"version": labeler.version, "labels": {}})
    assert not labeler.is_current({"version": "older", "labels": {}})
    assert not labeler.is_current(None)


def test_the_rules_are_read_again_after_the_ttl() -> None:
    clock, reads = FakeClock(), []

    def read() -> dict[str, list[dict[str, Any]]]:
        reads.append(clock.now)
        return rule_tables()

    cache = LabelerCache(ttl=300, clock=clock)
    first = cache.get(read)
    clock.now += 299
    assert cache.get(read) is first
    clock.now += 1
    assert cache.get(read) is not first
    assert len(reads) == 2
    assert get_labeler_cache() is get_labeler_cache()  # one for the whole process
