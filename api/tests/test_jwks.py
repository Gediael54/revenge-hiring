"""The JWKS cache (TTL, refetch on unknown kid) and its HTTP fetch, with urlopen replaced: no network."""

import io
import json
import urllib.error
import urllib.request
from typing import Any

import pytest
from pydantic import HttpUrl

from app.shared import auth
from app.shared import jwks as jwks_module
from app.shared.auth import get_jwks
from app.shared.jwks import JwksCache, JwksUnavailableError, UnknownKeyError, http_fetch
from app.shared.settings import Settings
from tests.conftest import EC_KEY, EC_KID, FakeClock, FakeFetch, public_jwk

# --- Cache ------------------------------------------------------------------------------------------------


def test_nothing_is_fetched_before_the_first_key_is_needed(fetch: FakeFetch, jwks: JwksCache) -> None:
    assert fetch.calls == 0
    assert jwks.get(EC_KID).key_id == EC_KID
    assert fetch.calls == 1


def test_keys_are_fetched_again_after_the_ttl(fetch: FakeFetch, clock: FakeClock, jwks: JwksCache) -> None:
    jwks.get(EC_KID)
    clock.now += 599
    jwks.get(EC_KID)
    assert fetch.calls == 1
    clock.now += 1
    jwks.get(EC_KID)
    assert fetch.calls == 2


def test_a_key_removed_from_the_set_stops_working_after_the_ttl(
    fetch: FakeFetch, clock: FakeClock, jwks: JwksCache
) -> None:
    jwks.get(EC_KID)
    fetch.document = {"keys": [public_jwk(EC_KEY, "ec-key-2")]}
    clock.now += 600
    with pytest.raises(UnknownKeyError):
        jwks.get(EC_KID)
    assert fetch.calls == 2  # the TTL refetch counts: no second fetch for the same lookup


def test_unknown_kid_refetches_only_past_the_minimum_interval(
    fetch: FakeFetch, clock: FakeClock, jwks: JwksCache
) -> None:
    jwks.get(EC_KID)
    clock.now += 9
    with pytest.raises(UnknownKeyError):
        jwks.get("made-up")
    assert fetch.calls == 1
    clock.now += 1
    with pytest.raises(UnknownKeyError):
        jwks.get("made-up")
    assert fetch.calls == 2


def test_keys_without_kid_are_ignored(fetch: FakeFetch, jwks: JwksCache) -> None:
    jwk = public_jwk(EC_KEY, EC_KID)
    del jwk["kid"]
    fetch.document = {"keys": [jwk]}
    with pytest.raises(UnknownKeyError):
        jwks.get(EC_KID)


@pytest.mark.parametrize("document", [{}, {"keys": []}, {"keys": "x"}, {"keys": [{"kty": "nope"}]}])
def test_unusable_key_set_is_unavailable(fetch: FakeFetch, jwks: JwksCache, document: dict[str, Any]) -> None:
    fetch.document = document
    with pytest.raises(JwksUnavailableError, match="unusable JWKS"):
        jwks.get(EC_KID)


def test_a_failed_fetch_is_retried_on_the_next_request(fetch: FakeFetch, jwks: JwksCache) -> None:
    fetch.error = JwksUnavailableError("down")
    with pytest.raises(JwksUnavailableError):
        jwks.get(EC_KID)
    fetch.error = None
    assert jwks.get(EC_KID).key_id == EC_KID
    assert fetch.calls == 2


# --- HTTP fetch -------------------------------------------------------------------------------------------

URL = "https://project.supabase.co/auth/v1/.well-known/jwks.json"


class FakeResponse(io.BytesIO):
    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()


def fake_urlopen(
    monkeypatch: pytest.MonkeyPatch, answer: bytes | OSError
) -> list[tuple[urllib.request.Request, float]]:
    seen: list[tuple[urllib.request.Request, float]] = []

    def urlopen(request: urllib.request.Request, timeout: float) -> FakeResponse:
        seen.append((request, timeout))
        if isinstance(answer, OSError):
            raise answer
        return FakeResponse(answer)

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    return seen


def test_fetch_gets_the_url_with_a_short_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    document = {"keys": [public_jwk(EC_KEY, EC_KID)]}
    seen = fake_urlopen(monkeypatch, json.dumps(document).encode())
    assert http_fetch(URL)() == document
    [(request, timeout)] = seen
    assert request.full_url == URL
    assert request.get_method() == "GET"
    assert timeout == jwks_module.FETCH_TIMEOUT_SECONDS <= 5


@pytest.mark.parametrize(
    ("answer", "message"),
    [
        (urllib.error.URLError("connection refused"), "failed"),
        (TimeoutError("timed out"), "failed"),
        (b"<html>", "did not answer JSON"),
        (b"[1, 2]", "did not answer a JSON object"),
        (b"{" + b" " * jwks_module.MAX_RESPONSE_BYTES + b"}", "more than"),
    ],
)
def test_fetch_failures_are_unavailable(
    monkeypatch: pytest.MonkeyPatch, answer: bytes | OSError, message: str
) -> None:
    fake_urlopen(monkeypatch, answer)
    with pytest.raises(JwksUnavailableError, match=message):
        http_fetch(URL)()


# --- Dependency -------------------------------------------------------------------------------------------


def make_settings(url: str, ttl: float = 600) -> Settings:
    return Settings(supabase_url=HttpUrl(url), supabase_jwks_ttl_seconds=ttl)


def test_one_cache_per_project_for_the_whole_process(monkeypatch: pytest.MonkeyPatch) -> None:
    auth._jwks_cache.cache_clear()
    seen = fake_urlopen(monkeypatch, json.dumps({"keys": [public_jwk(EC_KEY, EC_KID)]}).encode())
    cache = get_jwks(make_settings("https://project.supabase.co"))
    assert get_jwks(make_settings("https://project.supabase.co/")) is cache
    assert get_jwks(make_settings("https://other.supabase.co")) is not cache
    cache.get(EC_KID)
    assert [request.full_url for request, _ in seen] == [URL]


def test_settings_build_the_jwks_url() -> None:
    assert make_settings("https://project.supabase.co").jwks_url == URL
    assert (
        make_settings("http://127.0.0.1:54321/").jwks_url
        == "http://127.0.0.1:54321/auth/v1/.well-known/jwks.json"
    )
