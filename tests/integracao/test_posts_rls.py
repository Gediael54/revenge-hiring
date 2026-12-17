"""Posts: a person reads only their own profile's posts and may fill in the image columns (editing the text and the\nstatus is in test_posts_edit_approve_rls.py)."""
from __future__ import annotations

from test_rls import DONO, OUTRO, PERFIL_DONO, Cliente, pytestmark, semear  # noqa: F401


def test_each_person_reads_only_their_posts():
    titles = {p["title"] for p in Cliente(DONO).get("posts", select="title").json()}
    assert titles == {"Carga de 12 h para 11 min", "Rascunho reprovado"}
    assert {p["title"] for p in Cliente(OUTRO).get("posts", select="title").json()} == {"Post do Outro"}
    anon = Cliente(None).get("posts", select="title")
    assert anon.status_code in (401, 403) or anon.json() == []


def test_owner_fills_the_image_but_not_the_robot_columns():
    dono = Cliente(DONO)
    r = dono.patch("posts", {"title": "eq.Carga de 12 h para 11 min"}, {"image_claimed_at": "2026-12-16T11:00:00Z"})
    assert r.status_code == 200 and len(r.json()) == 1
    assert dono.patch("posts", {"title": "eq.Carga de 12 h para 11 min"}, {"topic_label": "outro"}).status_code in (401, 403)
    # someone else's post is invisible, so nothing changes
    assert dono.patch("posts", {"title": "eq.Post do Outro"}, {"image_error": "x"}).json() == []


def test_people_do_not_create_posts_or_change_settings():
    dono = Cliente(DONO)
    r = dono.post("posts", {"perfil_id": PERFIL_DONO, "topic_key": "x", "topic_label": "X", "title": "t", "body": "b"})
    assert r.status_code in (401, 403)
    assert len(dono.get("post_rules", select="id").json()) == 8
    assert dono.get("image_settings", select="source").json() == [{"source": "code"}]
    assert dono.patch("image_settings", {"id": "eq.true"}, {"source": "ai"}).status_code in (401, 403)
    assert dono.patch("post_settings", {"id": "eq.true"}, {"daily_drafts_enabled": True}).status_code in (401, 403)


def test_owner_fills_the_carousel_files_and_reads_its_rules():
    dono = Cliente(DONO)
    r = dono.patch("posts", {"title": "eq.Carga de 12 h para 11 min"},
                   {"slide_paths": [f"{PERFIL_DONO}/1-a-1.png"], "pdf_path": f"{PERFIL_DONO}/1-a.pdf"})
    assert r.status_code == 200 and len(r.json()) == 1
    # the script is the robot's: people do not change it
    assert dono.patch("posts", {"title": "eq.Carga de 12 h para 11 min"},
                      {"carousel": {"metaphor": "x", "slides": []}}).status_code in (401, 403)
    assert len(dono.get("carousel_rules", select="id").json()) == 9
    assert dono.patch("post_settings", {"id": "eq.true"}, {"carousel_weekdays": [1]}).status_code in (401, 403)


def test_people_read_the_tip_tables_but_do_not_change_them():
    dono = Cliente(DONO)
    counts = {"doc_sources": 8, "tips": 11, "carousel_templates": 9, "tip_rules": 15, "problem_phrases": 15,
              "content_focus": 1}
    for table, n in counts.items():
        assert len(dono.get(table, select="*").json()) == n, table
    assert dono.patch("tips", {"id": "eq.airflow-pools"}, {"active": False}).status_code in (401, 403)
    assert dono.post("tip_rules", {"id": "x", "position": 1, "kind": "one_subject", "label": "x"}).status_code in (401, 403)
    anon = Cliente(None).get("tips", select="id")
    assert anon.status_code in (401, 403) or anon.json() == []
