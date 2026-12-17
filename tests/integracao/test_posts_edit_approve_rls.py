"""Posts: the owner edits a draft's text, moves it along post_transitions and types in the numbers after publishing;
nobody else can, and nothing beyond that is writable (migration 20261217130000_posts_edit_approve.sql)."""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

from test_rls import DONO, OUTRO, Cliente, pytestmark, semear  # noqa: F401

DRAFT = {"title": "eq.Carga de 12 h para 11 min"}
OTHER = {"title": "eq.Post do Outro"}
REJECTED = {"title": "eq.Rascunho reprovado"}
TODAY = date.today().isoformat()
DENIED = (401, 403)


def _one(r):
    assert r.status_code == 200, r.text
    assert len(r.json()) == 1, r.text
    return r.json()[0]


def _post_id(cliente, filtro) -> int:
    return cliente.get("posts", select="id", **filtro).json()[0]["id"]


def _publish(dono: Cliente) -> int:
    _one(dono.patch("posts", DRAFT, {"status": "approved"}))
    _one(dono.patch("posts", DRAFT, {"status": "published", "published_on": TODAY}))
    return _post_id(dono, DRAFT)


def test_owner_edits_the_draft_text_and_the_trigger_stamps_it():
    dono = Cliente(DONO)
    row = _one(dono.patch("posts", DRAFT, {"title": "Novo título", "subtitle": "s", "body": "Texto novo",
                                           "rule_results": [{"id": "hook", "label": "Gancho", "passed": True}]}))
    assert row["body"] == "Texto novo" and row["edited_at"] is not None and row["status"] == "draft"


def test_nobody_else_edits_or_approves_the_post():
    outro = Cliente(OUTRO)
    assert outro.patch("posts", DRAFT, {"body": "invasão"}).json() == []
    assert outro.patch("posts", DRAFT, {"status": "approved"}).json() == []
    anon = Cliente(None).patch("posts", DRAFT, {"status": "approved"})
    assert anon.status_code in DENIED or anon.json() == []
    assert Cliente(DONO).get("posts", select="body,status", **DRAFT).json()[0]["status"] == "draft"
    # and the owner does not reach the other person's post
    assert Cliente(DONO).patch("posts", OTHER, {"status": "approved"}).json() == []


def test_status_moves_only_along_post_transitions():
    dono = Cliente(DONO)
    assert len(dono.get("post_transitions", select="from_status,to_status").json()) == 4
    # a draft cannot jump to published, nor a rejected draft come back
    assert dono.patch("posts", DRAFT, {"status": "published", "published_on": TODAY}).status_code in DENIED
    assert dono.patch("posts", REJECTED, {"status": "draft"}).status_code in DENIED
    row = _one(dono.patch("posts", DRAFT, {"status": "approved"}))
    assert row["status_changed_at"] is not None
    # an approved post's text is frozen until it goes back to editing
    assert dono.patch("posts", DRAFT, {"body": "outro"}).status_code in DENIED
    _one(dono.patch("posts", DRAFT, {"status": "draft"}))
    _one(dono.patch("posts", DRAFT, {"status": "approved"}))
    # published needs the date (check constraint), and the date cannot be in the future
    assert dono.patch("posts", DRAFT, {"status": "published"}).status_code == 400
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    assert dono.patch("posts", DRAFT, {"status": "published", "published_on": tomorrow}).status_code == 400
    row = _one(dono.patch("posts", DRAFT, {"status": "published", "published_on": TODAY}))
    assert row["published_on"] == TODAY
    # no way back from published, and a published post is not edited
    assert dono.patch("posts", DRAFT, {"status": "approved", "published_on": None}).status_code in DENIED
    assert dono.patch("posts", DRAFT, {"title": "x"}).status_code in DENIED


def test_people_do_not_change_the_robot_columns_or_the_transitions():
    dono = Cliente(DONO)
    for column, value in {"topic_label": "x", "perfil_id": "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb",
                          "edited_at": "2026-01-01T00:00:00Z", "created_on": "2026-01-01"}.items():
        assert dono.patch("posts", DRAFT, {column: value}).status_code in DENIED, column
    assert dono.post("post_transitions", {"from_status": "rejected", "to_status": "draft", "position": 1,
                                          "label": "x"}).status_code in DENIED
    assert dono.delete("post_transitions", {"from_status": "eq.draft"}).status_code in DENIED


def test_owner_types_in_metrics_only_on_a_published_post():
    dono = Cliente(DONO)
    draft_id = _post_id(dono, DRAFT)
    numbers = {"likes": 12, "comments": 3, "views": 450}
    # still a draft: no numbers
    assert dono.post("post_metrics", {"post_id": draft_id, "measured_on": TODAY, **numbers}).status_code in DENIED
    post_id = _publish(dono)
    r = dono.post("post_metrics", {"post_id": post_id, "measured_on": TODAY, **numbers})
    assert r.status_code == 201, r.text
    # one row per day; the same day is corrected, not duplicated
    assert dono.post("post_metrics", {"post_id": post_id, "measured_on": TODAY, **numbers}).status_code == 409
    row = _one(dono.patch("post_metrics", {"post_id": f"eq.{post_id}"}, {"likes": 20}))
    assert row["likes"] == 20
    # not before it was published, not in the future, never negative
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    assert dono.post("post_metrics", {"post_id": post_id, "measured_on": yesterday, **numbers}).status_code in DENIED
    assert dono.post("post_metrics", {"post_id": post_id, "measured_on": tomorrow, **numbers}).status_code in DENIED
    assert dono.patch("post_metrics", {"post_id": f"eq.{post_id}"}, {"likes": -1}).status_code == 400
    # the measured day and the post are fixed once written
    assert dono.patch("post_metrics", {"post_id": f"eq.{post_id}"}, {"measured_on": yesterday}).status_code in DENIED
    assert dono.patch("post_metrics", {"post_id": f"eq.{post_id}"}, {"post_id": draft_id}).status_code in DENIED

    outro = Cliente(OUTRO)
    assert outro.get("post_metrics", select="id").json() == []
    assert outro.post("post_metrics", {"post_id": post_id, "measured_on": TODAY, **numbers}).status_code in DENIED
    assert outro.patch("post_metrics", {"post_id": f"eq.{post_id}"}, {"likes": 0}).json() == []
    assert outro.delete("post_metrics", {"post_id": f"eq.{post_id}"}).json() == []
    anon = Cliente(None).get("post_metrics", select="id")
    assert anon.status_code in DENIED or anon.json() == []

    assert len(dono.delete("post_metrics", {"post_id": f"eq.{post_id}"}).json()) == 1


def test_the_rule_rows_are_the_ones_both_checks_are_tested_on():
    """tests/fixtures/post_rules/cases.json holds the post_rules rows the robot (tests/test_post_rules_cases.py) and
    the site (web/tests/posts-rules.test.ts) are tested on: they must be the table's rows."""
    fixture = Path(__file__).resolve().parents[1] / "fixtures" / "post_rules" / "cases.json"
    rows = json.loads(fixture.read_text(encoding="utf-8"))["rows"]
    db = Cliente(DONO).get("post_rules", select="id,position,kind,params,label,active,applies_to", order="position")
    assert db.json() == rows


def test_owner_discards_a_draft_and_it_stays_discarded():
    dono = Cliente(DONO)
    row = _one(dono.patch("posts", DRAFT, {"status": "rejected"}))
    # the person's discard is told apart from the robot's rejection by status_changed_at
    assert row["status_changed_at"] is not None
    assert dono.get("posts", select="status_changed_at", **REJECTED).json() == [{"status_changed_at": None}]
    assert dono.patch("posts", DRAFT, {"status": "draft"}).status_code in DENIED
