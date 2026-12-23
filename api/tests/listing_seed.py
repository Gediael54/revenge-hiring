"""The job list's rules as the migration seeds them (job_label_rules, salary_bands, job_list_settings)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

MIGRATIONS = Path(__file__).parents[2] / "supabase" / "migrations"
MIGRATION = MIGRATIONS / "20261221150000_job_list_rules.sql"
# later migrations that change the seeded work modes: (label, position, pattern or None to keep it)
WORK_MODE_ORDER = MIGRATIONS / "20261221160000_work_mode_order.sql"
# later migrations that add settings
MORE_SETTINGS = (
    MIGRATIONS / "20261221170000_job_notes_limit.sql",
    MIGRATIONS / "20261223150000_job_labels_and_list_settings.sql",
)
SEARCH_WORDS = MIGRATIONS / "20261223190000_search_words.sql"
_TEXT = r"'((?:[^']|'')*)'"
_LABEL = re.compile(rf"\('(\w+)', (\d+), {_TEXT}, (null|'\w+'), {_TEXT}\)")
_BAND = re.compile(rf"\((\d+), {_TEXT}, (\d+|null)\)")
_SETTING = re.compile(rf"\('(\w+)', {_TEXT}\)")
_UPDATE = re.compile(
    rf"set position = (\d+)(?:, pattern = {_TEXT})?\s+where facet = 'work_mode' and label = '([^']+)'"
)


def _text(s: str) -> str:
    return s.replace("''", "'")


def _updated(
    facet: str, label: str, position: int, pattern: str, updates: dict[str, tuple[int, str | None]]
) -> tuple[int, str]:
    if facet != "work_mode" or label not in updates:
        return position, pattern
    new_position, new_pattern = updates[label]
    return new_position, new_pattern or pattern


def seeded_listing_rows() -> dict[str, list[dict[str, Any]]]:
    sql = MIGRATION.read_text(encoding="utf-8")
    labels_sql, rest = sql.split("insert into public.salary_bands")
    bands_sql, settings_sql = rest.split("insert into public.job_list_settings")
    labels_sql = labels_sql.split("insert into public.job_label_rules")[1]
    updates = {
        label: (int(p), _text(pattern) if pattern else None)
        for p, pattern, label in _UPDATE.findall(WORK_MODE_ORDER.read_text(encoding="utf-8"))
    }
    settings_sql += "".join(m.read_text(encoding="utf-8").split("values")[-1] for m in MORE_SETTINGS)
    return {
        "job_label_rules": [
            {
                "facet": f,
                "position": int(p),
                "label": _text(label),
                "key": None if key == "null" else key.strip("'"),
                "pattern": _text(pattern),
            }
            for f, p, label, key, pattern in _LABEL.findall(labels_sql)
            for p, pattern in [_updated(f, label, int(p), pattern, updates)]
        ],
        "salary_bands": [
            {"position": int(p), "label": _text(label), "max_monthly": None if m == "null" else int(m)}
            for p, label, m in _BAND.findall(bands_sql)
        ],
        "job_list_settings": [{"key": k, "value": _text(v)} for k, v in _SETTING.findall(settings_sql)],
    }


def seeded_search_words() -> list[dict[str, Any]]:
    """The table search_words, ordered by word."""
    sql = SEARCH_WORDS.read_text(encoding="utf-8")
    _, filler, rest = sql.split("insert into public.search_words", 2)
    words = " ".join("".join(re.findall(r"'([^']*)'", filler.split("string_to_array(")[1])[:2]).split())
    rows = [(w, "filler", None) for w in words.split(" ")]
    rows += [
        (w, m, label or None) for w, m, label in re.findall(r"\('([^']+)', '(\w+)'(?:, '([^']+)')?\)", rest)
    ]
    return [{"word": w, "meaning": m, "label": label} for w, m, label in sorted(rows)]
