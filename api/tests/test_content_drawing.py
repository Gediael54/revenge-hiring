"""What the site reads and writes to draw a post's image."""

from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.modules.content import drawing
from tests.fake_postgrest import FakePostgrest

NOW = datetime(2026, 12, 16, 11, 0, tzinfo=UTC)
STAMP = NOW.isoformat()


@pytest.fixture(autouse=True)
def _a_fixed_time(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(drawing, "_now", lambda: NOW)


@pytest.fixture
def db_tables() -> dict[str, list[dict[str, Any]]]:
    return {
        "posts": [{"id": 1, "perfil_id": "p", "image_path": None, "image_claimed_at": None}],
        "image_settings": [{"source": "code", "model_id": "b"}],
        "image_models": [{"id": "a"}, {"id": "b", "price_usd": 0.04}],
        "image_checks": [{"id": "second", "position": 2}, {"id": "first", "position": 1}],
        "profiles": [{"id": "p", "carousel_style": None}, {"id": "other", "carousel_style": None}],
    }


def test_the_post_the_settings_with_their_model_and_the_checks(api: TestClient) -> None:
    found = api.get("/posts/1/drawing").json()
    assert (found["post"]["id"], found["settings"]["source"]) == (1, "code")
    assert found["model"] == {"id": "b", "price_usd": 0.04}
    assert [c["id"] for c in found["checks"]] == ["first", "second"]
    assert api.get("/posts/9/drawing").status_code == 404


@pytest.mark.parametrize(
    ("row", "claimed"),
    [
        ({}, True),
        ({"image_claimed_at": "2026-12-16T10:57:59+00:00"}, True),  # abandoned
        ({"image_claimed_at": "2026-12-16T10:59:00+00:00"}, False),  # being drawn
        ({"image_path": "p/x.png"}, False),
    ],
)
def test_only_one_request_draws(
    api: TestClient, wire: FakePostgrest, row: dict[str, str], claimed: bool
) -> None:
    post = wire.tables["posts"][0]
    post.update(row)
    assert api.post("/posts/1/image/claim").json() == {"claimed": claimed}
    assert (post["image_claimed_at"] == STAMP) is claimed


def test_saving_the_image_frees_the_claim(api: TestClient, wire: FakePostgrest) -> None:
    post = wire.tables["posts"][0]
    post["image_claimed_at"] = STAMP
    assert api.put("/posts/1/image", json={"image_error": "sem rede"}).json() == {"ok": True}
    assert (post["image_error"], post["image_claimed_at"], post["image_path"]) == ("sem rede", None, None)
    assert "image_created_at" not in post
    api.put("/posts/1/image", json={"image_path": "p/1.png", "image_error": ""})
    assert (post["image_path"], post["image_error"], post["image_created_at"]) == ("p/1.png", "", STAMP)


def test_the_sets_the_cover_and_the_profiles_style(api: TestClient, wire: FakePostgrest) -> None:
    sets = {"rabisco": {"slide_paths": ["p/1.png", "p/2.png"]}}
    assert api.put("/posts/1/image-sets", json={"sets": sets, "style": "rabisco"}).json() == {"ok": True}
    post = wire.tables["posts"][0]
    assert (post["image_sets"], post["image_style"], post["image_path"]) == (sets, "rabisco", "p/1.png")
    assert [p["carousel_style"] for p in wire.tables["profiles"]] == ["rabisco", None]
    api.put("/posts/1/image-sets", json={"sets": {}, "style": "diagrama"})
    assert post["image_path"] is None


def test_the_clock_is_utc(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.undo()
    assert drawing._now().tzinfo is UTC
