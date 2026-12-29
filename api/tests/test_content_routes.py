"""The "Publicações do LinkedIn" endpoints over an in-memory PostgREST."""

from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.modules.content import review
from tests.fake_postgrest import FakePostgrest

NOW = "2026-12-20"
RULES = [
    {
        "id": "q",
        "position": 1,
        "kind": "ends_with_question",
        "params": {},
        "label": "Pergunta",
        "active": True,
        "applies_to": ["single"],
    }
]
TRANSITIONS = [
    {"from_status": "approved", "to_status": "published", "position": 30, "label": "Marcar como publicada"},
    {"from_status": "draft", "to_status": "rejected", "position": 20, "label": "Descartar"},
    {"from_status": "draft", "to_status": "approved", "position": 10, "label": "Aprovar"},
]


def _post(post_id: int, **fields: object) -> dict[str, Any]:
    return {
        "id": post_id,
        "perfil_id": "p",
        "created_on": "2026-12-10",
        "topic_label": "Airflow",
        "title": "Título",
        "subtitle": "Sub",
        "body": "Texto?",
        "rule_results": [],
        "status": "draft",
        "status_changed_at": None,
        "published_on": None,
        "image_path": "p/x.png",
        "image_claimed_at": "2026-12-10T00:00:00Z",
        "format": "single",
        "carousel": None,
        "tip_id": None,
        "publication_title": None,
        **fields,
    }


def _numbers(metric_id: int, post_id: int, day: str, likes: int) -> dict[str, Any]:
    return {
        "id": metric_id,
        "post_id": post_id,
        "measured_on": day,
        "likes": likes,
        "comments": 0,
        "views": 9,
    }


@pytest.fixture(autouse=True)
def _a_fixed_day(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(review, "today", lambda: NOW)


@pytest.fixture
def db_tables() -> dict[str, list[dict[str, Any]]]:
    return {
        "posts": [
            _post(1),
            _post(2, created_on="2026-12-11", status="approved"),
            _post(3, created_on="2026-12-12", status="published", published_on="2026-12-13"),
            _post(4, status="rejected"),
            _post(5, status="rejected", status_changed_at="2026-12-14T00:00:00Z"),
            _post(6, created_on="2026-12-13", format="carousel", carousel={"slides": [{}, {}]}),
        ],
        "post_metrics": [_numbers(1, 3, "2026-12-15", 7), _numbers(2, 3, "2026-12-14", 2)],
        "post_rules": [dict(r) for r in RULES],
        "post_transitions": [dict(t) for t in TRANSITIONS],
        "image_settings": [{"width": 1080, "height": 1350}],
        "profiles": [{"id": "p", "carousel_style": "diagrama"}],
    }


def _row(wire: FakePostgrest, post_id: int) -> dict[str, Any]:
    return next(p for p in wire.tables["posts"] if p["id"] == post_id)


# ------------------------------------------------------------------ reading
def test_the_list_newest_first_with_the_last_numbers_and_the_counts(api: TestClient) -> None:
    page = api.get("/posts?limit=3").json()
    assert [(p["id"], p["slides"]) for p in page["posts"]] == [(6, 2), (3, 0), (2, 0)]
    assert [p["latest"] and p["latest"]["likes"] for p in page["posts"]] == [None, 7, None]
    assert (page["total"], page["rejected"], page["discarded"]) == (4, 1, 1)


def test_a_list_without_published_posts_reads_no_numbers(api: TestClient, wire: FakePostgrest) -> None:
    wire.tables["posts"] = [_post(1, format="carousel")]
    assert api.get("/posts").json()["posts"][0]["slides"] == 0
    assert ("GET", "post_metrics") not in wire.calls


def test_one_post_with_all_its_screen_shows(api: TestClient) -> None:
    page = api.get("/posts/3").json()
    assert page["post"]["title"] == "Título"
    assert page["image_size"] == {"width": 1080, "height": 1350}
    assert page["moves"] == []
    assert [m["measured_on"] for m in page["metrics"]] == ["2026-12-15", "2026-12-14"]
    assert (page["today"], page["limits"]["body"], page["carousel_style"]) == (NOW, 3000, "diagrama")
    assert [m["label"] for m in api.get("/posts/1").json()["moves"]] == ["Aprovar", "Descartar"]


def test_missing_settings_are_null(api: TestClient, wire: FakePostgrest) -> None:
    wire.tables["image_settings"] = []
    wire.tables["profiles"] = []
    page = api.get("/posts/1").json()
    assert (page["image_size"], page["carousel_style"]) == (None, None)


def test_a_post_that_does_not_exist(api: TestClient) -> None:
    for answer in (api.get("/posts/99"), api.put("/posts/99/title", json={"title": "T"})):
        assert (answer.status_code, answer.json()["detail"]) == (404, "Publicação não encontrada.")


# ------------------------------------------------------------------ text
def test_checking_a_text_saves_nothing(api: TestClient, wire: FakePostgrest) -> None:
    answer = api.post("/posts/1/check", json={"body": "Sem pergunta"}).json()
    assert answer == {"results": [{"id": "q", "label": "Pergunta", "passed": False}]}
    assert _row(wire, 1)["body"] == "Texto?"


def test_saving_the_text_cleans_it_checks_it_and_asks_a_new_image(
    api: TestClient, wire: FakePostgrest
) -> None:
    typed = {"title": " Novo \n título ", "subtitle": "Sub", "body": "Um\r\ndois \n"}
    saved = api.put("/posts/1/text", json=typed).json()
    assert saved["text"] == {"title": "Novo título", "subtitle": "Sub", "body": "Um\ndois"}
    assert saved["results"] == [{"id": "q", "label": "Pergunta", "passed": False}]
    assert saved["image_reset"] is True
    row = _row(wire, 1)
    assert (row["title"], row["image_path"], row["image_claimed_at"]) == ("Novo título", None, None)
    assert row["rule_results"] == saved["results"]


@pytest.mark.parametrize(
    ("post_id", "title"),
    [(1, "Título"), (6, "Outro")],  # the same title; a carousel, whose slides do not show it
)
def test_the_image_stays(api: TestClient, wire: FakePostgrest, post_id: int, title: str) -> None:
    typed = {"title": title, "subtitle": "Sub", "body": "Novo?"}
    assert api.put(f"/posts/{post_id}/text", json=typed).json()["image_reset"] is False
    assert _row(wire, post_id)["image_path"] == "p/x.png"


@pytest.mark.parametrize(
    ("post_id", "change", "message"),
    [
        (2, {}, "Só um rascunho pode ser editado. Volte a publicação para rascunho antes."),
        (1, {"title": "  "}, "O título precisa ter de 1 a 120 caracteres."),
        (1, {"title": "x" * 121}, "O título precisa ter de 1 a 120 caracteres."),
        (1, {"subtitle": "x" * 121}, "O subtítulo pode ter até 120 caracteres."),
        (1, {"body": " \n"}, "O texto precisa ter de 1 a 3000 caracteres (limite do LinkedIn)."),
        (1, {"body": "x" * 3001}, "O texto precisa ter de 1 a 3000 caracteres (limite do LinkedIn)."),
    ],
)
def test_texts_refused(api: TestClient, post_id: int, change: dict[str, str], message: str) -> None:
    typed = {"title": "T", "subtitle": "", "body": "B", **change}
    answer = api.put(f"/posts/{post_id}/text", json=typed)
    assert (answer.status_code, answer.json()["detail"]) == (422, message)


def test_the_publication_title(api: TestClient, wire: FakePostgrest) -> None:
    assert api.put("/posts/6/title", json={"title": " Meu \n título "}).json() == {"title": "Meu título"}
    assert _row(wire, 6)["publication_title"] == "Meu título"
    for title in (" ", "x" * 121):
        answer = api.put("/posts/6/title", json={"title": title})
        assert answer.json()["detail"] == "O título precisa ter de 1 a 120 caracteres."


# ------------------------------------------------------------------ status
def test_moving_along_the_transitions(api: TestClient, wire: FakePostgrest) -> None:
    assert api.patch("/posts/1/status", json={"to": "approved"}).json() == {"ok": True}
    assert _row(wire, 1)["status"] == "approved"
    assert api.patch("/posts/2/status", json={"to": "published", "published_on": NOW}).json() == {"ok": True}
    assert (_row(wire, 2)["status"], _row(wire, 2)["published_on"]) == ("published", NOW)


@pytest.mark.parametrize(
    ("post_id", "move", "message"),
    [
        (3, {"to": "draft"}, "Não dá para passar de “Publicada” para “Rascunho”."),
        (1, {"to": "nope"}, "Não dá para passar de “Rascunho” para “nope”."),
        (2, {"to": "published"}, f"Informe o dia em que publicou, entre 2026-12-11 e {NOW}."),
        (
            2,
            {"to": "published", "published_on": "2026-12-10"},
            f"Informe o dia em que publicou, entre 2026-12-11 e {NOW}.",
        ),
        (
            2,
            {"to": "published", "published_on": "2026-12-32"},
            f"Informe o dia em que publicou, entre 2026-12-11 e {NOW}.",
        ),
    ],
)
def test_moves_refused(api: TestClient, post_id: int, move: dict[str, str], message: str) -> None:
    answer = api.patch(f"/posts/{post_id}/status", json=move)
    assert (answer.status_code, answer.json()["detail"]) == (422, message)


# ------------------------------------------------------------------ numbers
TYPED = {"measured_on": "2026-12-16", "likes": "12", "comments": " 3 ", "views": "1.450"}


def test_a_new_day_is_added_and_the_same_day_corrected(api: TestClient, wire: FakePostgrest) -> None:
    assert api.put("/posts/3/metrics", json=TYPED).json() == {"ok": True}
    assert api.put("/posts/3/metrics", json={**TYPED, "likes": "13"}).json() == {"ok": True}
    rows = [m for m in wire.tables["post_metrics"] if m["measured_on"] == "2026-12-16"]
    assert rows == [
        {"post_id": 3, "measured_on": "2026-12-16", "likes": 13, "comments": 3, "views": 1450},
    ]


@pytest.mark.parametrize(
    ("post_id", "change", "message"),
    [
        (2, {}, "Marque a publicação como publicada antes de informar os números."),
        (
            3,
            {"measured_on": "2026-12-12"},
            f"O dia da medição precisa estar entre 2026-12-13 e {NOW}.",
        ),
        (3, {"likes": "-1"}, "Informe curtidas como um número inteiro de 0 a 10.000.000."),
        (3, {"comments": "10000001"}, "Informe comentários como um número inteiro de 0 a 10.000.000."),
        (3, {"views": "9" * 10}, "Informe visualizações como um número inteiro de 0 a 1.000.000.000."),
    ],
)
def test_numbers_refused(api: TestClient, post_id: int, change: dict[str, str], message: str) -> None:
    answer = api.put(f"/posts/{post_id}/metrics", json={**TYPED, **change})
    assert (answer.status_code, answer.json()["detail"]) == (422, message)


def test_removing_a_measurement(api: TestClient, wire: FakePostgrest) -> None:
    assert api.delete("/posts/3/metrics/1").json() == {"ok": True}
    assert [m["id"] for m in wire.tables["post_metrics"]] == [2]
    assert api.delete("/posts/3/metrics/1").status_code == 404


def test_the_day_is_brazils(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.undo()
    assert review.today(datetime(2026, 12, 18, 2, 59, tzinfo=UTC)) == "2026-12-17"
    assert review.today(datetime(2026, 12, 18, 3, 0, tzinfo=UTC)) == "2026-12-18"
    assert len(review.today()) == 10
