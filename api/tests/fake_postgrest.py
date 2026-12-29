"""An in-memory PostgREST for the route tests: the real ``Database`` runs over it, so the queries the
routes send are the ones checked. Only what the routes use: eq/neq/in/is/lt filters and "or" of them
(``relatorio->>key`` too), order (one or more columns), limit, a plain stand-in for the full-text search, the
check of ``vagas.status`` (as the migration declares it) and a database that is down."""

from __future__ import annotations

import json
import re
import urllib.parse
from collections.abc import Mapping
from functools import partial
from pathlib import Path
from typing import Any

from app.modules.jobs.listing import plain
from app.shared.db import Database

MIGRATIONS = Path(__file__).parents[2] / "supabase" / "migrations"
MAX_ROWS = 1000  # what the real one answers at most, whatever the limit asked (supabase/config.toml)


def seeded_question_rows() -> list[dict[str, Any]]:
    """interview_questions as the migrations seed it."""
    s = "'((?:[^']|'')*)'"
    row = re.compile(rf"\('(\w+)', (\d+), {s},\s*{s},\s*{s}\)")
    out = []
    for name in ("20261217140000_interview_questions.sql", "20261221110000_city_and_affirmative_rules.sql"):
        for m in row.finditer((MIGRATIONS / name).read_text(encoding="utf-8")):
            gap, priority, label, template, hint = m.groups()
            out.append(
                {
                    "gap": gap,
                    "priority": int(priority),
                    "label": label.replace("''", "'"),
                    "template": template.replace("''", "'"),
                    "hint": hint.replace("''", "'"),
                    "enabled": True,
                }
            )
    return out


def seeded_job_statuses() -> set[str]:
    """The statuses ``vagas_status_check`` accepts (its latest definition)."""
    sql = (MIGRATIONS / "20261215180000_arquivar.sql").read_text(encoding="utf-8")
    found = re.search(r"check \(status in \(([^)]*)\)\)", sql)
    assert found
    return set(re.findall(r"'([^']*)'", found.group(1)))


def _value(row: Mapping[str, Any], column: str) -> Any:  # noqa: ANN401 - a cell
    if "->>" in column:
        name, field = column.split("->>")
        cell = row.get(name) or {}
        found = cell.get(field)
        return str(found).lower() if isinstance(found, bool) else found
    return row.get(column)


def _matches(row: Mapping[str, Any], filters: Mapping[str, str]) -> bool:
    for column, condition in filters.items():
        if column == "or":
            parts = [c.split(".", 1) for c in condition.strip("()").split(",")]
            if not any(_matches(row, {name: rest}) for name, rest in parts):
                return False
            continue
        op, _, wanted = condition.partition(".")
        wanted = wanted.strip('"')  # quoted inside an "or"
        cell = _value(row, column)
        text = str(cell).lower() if isinstance(cell, bool) else str(cell)
        if (op == "eq" and text != wanted) or (op == "neq" and text == wanted):
            return False
        if (op == "is" and cell is not None) or (op == "lt" and (cell is None or not text < wanted)):
            return False
        if op == "in" and text not in wanted.strip("()").split(","):
            return False
    return True


def _sort_key(column: str, row: Mapping[str, Any]) -> tuple[bool, Any]:
    cell = row.get(column)
    return (cell is None, cell if isinstance(cell, int | float) else str(cell))


def _refused(table: str, row: Mapping[str, Any], rows: list[dict[str, Any]]) -> str | None:
    """Postgres' code when a check or unique constraint of the migrations refuses the new row."""
    if table == "job_requests" and not row["url"] and len(row["description"]) < 50:
        return "23514"
    if table == "career_sites" and len(row["company"]) > 80:
        return "23514"
    if table == "career_sites" and any(r["url"] == row["url"] for r in rows):
        return "23505"
    return None


class FakePostgrest:
    def __init__(self, tables: dict[str, list[dict[str, Any]]]) -> None:
        self.tables = tables
        self.calls: list[tuple[str, str]] = []
        self.statuses = seeded_job_statuses()
        self.down = False

    def _cell(self, row: Mapping[str, Any], column: str) -> Any:  # noqa: ANN401 - a cell
        """A column, or a job's row of another table ("job_labels(version,labels)": null when it has none)."""
        table, _, embedded = column.partition("(")
        if not embedded:
            return row.get(column)
        fields = embedded.rstrip(")").split(",")
        found = next((r for r in self.tables.get(table, []) if r["job_id"] == row["id"]), None)
        return found and {f: found[f] for f in fields}

    def __call__(  # noqa: PLR0911 - one answer per method
        self, method: str, url: str, headers: Mapping[str, str], body: bytes | None
    ) -> tuple[int, bytes]:
        parsed = urllib.parse.urlparse(url)
        table = parsed.path.rsplit("/", 1)[-1]
        query = dict(urllib.parse.parse_qsl(parsed.query))
        self.calls.append((method, table))
        if self.down:
            return 503, b"upstream unavailable"
        rows = self.tables.setdefault(table, [])
        if method == "POST":
            row = json.loads(body or b"{}")
            refused = _refused(table, row, rows)
            if refused:
                return 409, json.dumps({"code": refused}).encode()
            rows.append(row)
            return 201, b""
        special = {k: query.pop(k) for k in ("select", "order", "limit", "offset", "search") if k in query}
        found = [r for r in rows if _matches(r, query)]
        if "search" in special:  # full-text search: every word in the title, the company or the requirements
            words = special["search"].split(".", 1)[1].lower().split()
            found = [
                r
                for r in found
                if all(
                    w in plain(f"{r.get('titulo')} {r.get('empresa')} {r.get('requisitos')}") for w in words
                )
            ]
        if method == "DELETE":
            rows[:] = [r for r in rows if r not in found]
            return 200, json.dumps(found).encode()
        if method == "PATCH":
            values = json.loads(body or b"{}")
            if table == "vagas" and "status" in values and values["status"] not in self.statuses:
                return 400, json.dumps({"code": "23514", "message": "violates vagas_status_check"}).encode()
            for r in found:
                r.update(values)
            return 200, json.dumps(found).encode()
        for part in reversed(special.get("order", "").split(",") if "order" in special else []):
            column, _, direction = part.partition(".")
            found.sort(key=partial(_sort_key, column), reverse=direction == "desc")
        found = found[int(special.get("offset", 0)) :]
        found = found[: min(int(special.get("limit", MAX_ROWS)), MAX_ROWS)]
        columns = special.get("select", "*")
        if columns != "*":
            wanted = re.findall(r"[^,(]+(?:\([^)]*\))?", columns)
            found = [{c.split("(")[0]: self._cell(r, c) for c in wanted} for r in found]
        return 200, json.dumps(found).encode()


def fake_database(tables: dict[str, list[dict[str, Any]]]) -> tuple[Database, FakePostgrest]:
    wire = FakePostgrest(tables)
    return Database("http://db", "anon", "token", wire), wire
