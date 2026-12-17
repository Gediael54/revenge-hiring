"""Token verification: ES256/RS256 against the project's JWKS, HS256 only with the local secret, nothing else.

Every way a token can be wrong ends in 401 "Invalid token"; a JWKS that cannot be fetched ends in 503."""

import base64
import hashlib
import hmac
import json
import time
from typing import Any

import httpx2
import pytest
from cryptography.hazmat.primitives import serialization
from fastapi.testclient import TestClient
from pydantic import HttpUrl

from app.shared.jwks import JwksUnavailableError
from app.shared.settings import Settings
from tests.conftest import (
    EC_KEY,
    EC_KID,
    OTHER_EC_KEY,
    RSA_KEY,
    RSA_KID,
    SECRET,
    SUPABASE_URL,
    USER_ID,
    FakeClock,
    FakeFetch,
    TokenFactory,
    public_jwk,
)

ES256: dict[str, Any] = {"key": EC_KEY, "algorithm": "ES256", "headers": {"kid": EC_KID}}
RS256: dict[str, Any] = {"key": RSA_KEY, "algorithm": "RS256", "headers": {"kid": RSA_KID}}


def call_me(client: TestClient, token: str) -> httpx2.Response:
    return client.get("/me", headers={"Authorization": f"Bearer {token}"})


def assert_invalid(response: httpx2.Response) -> None:
    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid token"}
    assert response.headers["www-authenticate"] == "Bearer"


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def forge_hs256(header: dict[str, Any], claims: dict[str, Any], key: bytes) -> str:
    """An HS256 token built by hand, as an attacker would (PyJWT refuses to sign HS256 with a public key)."""
    signing_input = f"{b64url(json.dumps(header).encode())}.{b64url(json.dumps(claims).encode())}"
    signature = hmac.new(key, signing_input.encode(), hashlib.sha256).digest()
    return f"{signing_input}.{b64url(signature)}"


def valid_claims() -> dict[str, Any]:
    return {"sub": USER_ID, "aud": "authenticated", "exp": int(time.time()) + 3600}


# --- Asymmetric tokens (production) -----------------------------------------------------------------------


@pytest.mark.parametrize("signing", [ES256, RS256], ids=["ES256", "RS256"])
def test_asymmetric_token_from_the_jwks_is_accepted(
    client: TestClient, make_token: TokenFactory, fetch: FakeFetch, signing: dict[str, Any]
) -> None:
    response = call_me(client, make_token(**signing))
    assert response.status_code == 200
    assert response.json() == {"id": USER_ID}
    assert fetch.calls == 1


def test_keys_are_fetched_once_for_many_requests(
    client: TestClient, make_token: TokenFactory, fetch: FakeFetch
) -> None:
    for _ in range(3):
        assert call_me(client, make_token(**ES256)).status_code == 200
    assert fetch.calls == 1


@pytest.mark.parametrize(
    ("case", "token_args"),
    [
        ("signed by a key not in the JWKS", {**ES256, "key": OTHER_EC_KEY}),
        ("expired", {**ES256, "exp": 1}),
        ("anon key audience", {**ES256, "aud": "anon"}),
        ("no audience", {**ES256, "aud": None}),
        ("no expiry", {**ES256, "exp": None}),
        ("no subject", {**ES256, "sub": None}),
        ("empty subject", {**ES256, "sub": ""}),
        ("no kid", {**ES256, "headers": None}),
        ("empty kid", {**ES256, "headers": {"kid": ""}}),
        # The kid points at a key bound to another algorithm: PyJWT must not verify with the header's alg.
        ("ES256 token naming the RSA key", {**ES256, "headers": {"kid": RSA_KID}}),
        ("RS256 token naming the EC key", {**RS256, "headers": {"kid": EC_KID}}),
        ("algorithm outside the allow-list", {**RS256, "algorithm": "PS256"}),
    ],
)
def test_invalid_asymmetric_tokens_are_401(
    client: TestClient, make_token: TokenFactory, case: str, token_args: dict[str, Any]
) -> None:
    assert_invalid(call_me(client, make_token(**token_args)))


def test_unknown_kid_refetches_and_finds_a_rotated_key(
    client: TestClient, make_token: TokenFactory, fetch: FakeFetch, clock: FakeClock
) -> None:
    assert call_me(client, make_token(**ES256)).status_code == 200
    fetch.document = {"keys": [public_jwk(EC_KEY, EC_KID), public_jwk(OTHER_EC_KEY, "ec-key-2")]}
    clock.now += 11  # past the minimum refresh interval, well within the TTL
    response = call_me(client, make_token(key=OTHER_EC_KEY, algorithm="ES256", headers={"kid": "ec-key-2"}))
    assert response.status_code == 200
    assert fetch.calls == 2


def test_unknown_kid_is_401_after_one_refetch(
    client: TestClient, make_token: TokenFactory, fetch: FakeFetch, clock: FakeClock
) -> None:
    assert call_me(client, make_token(**ES256)).status_code == 200
    clock.now += 11
    assert_invalid(call_me(client, make_token(**{**ES256, "headers": {"kid": "made-up"}})))
    assert fetch.calls == 2


def test_unknown_kids_do_not_hammer_supabase(
    client: TestClient, make_token: TokenFactory, fetch: FakeFetch
) -> None:
    for kid in ["made-up-1", "made-up-2", "made-up-3"]:
        assert_invalid(call_me(client, make_token(**{**ES256, "headers": {"kid": kid}})))
    assert fetch.calls == 1  # the first fetch just happened: no refetch within the minimum interval


def test_jwks_fetch_failure_is_503(client: TestClient, make_token: TokenFactory, fetch: FakeFetch) -> None:
    fetch.error = JwksUnavailableError("timed out")
    response = call_me(client, make_token(**ES256))
    assert response.status_code == 503
    assert response.json() == {"detail": "Authentication temporarily unavailable"}
    assert response.headers["retry-after"] == "5"


def test_unusable_jwks_is_503(client: TestClient, make_token: TokenFactory, fetch: FakeFetch) -> None:
    fetch.document = {"keys": []}
    assert call_me(client, make_token(**ES256)).status_code == 503


# --- Algorithm confusion and unsigned tokens -------------------------------------------------------------


def public_pem() -> bytes:
    return EC_KEY.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )


@pytest.mark.parametrize("hmac_key", [public_pem(), json.dumps(public_jwk(EC_KEY, EC_KID)).encode()])
def test_hs256_token_signed_with_the_public_key_is_401(
    client: TestClient, fetch: FakeFetch, hmac_key: bytes
) -> None:
    token = forge_hs256({"alg": "HS256", "typ": "JWT", "kid": EC_KID}, valid_claims(), hmac_key)
    assert_invalid(call_me(client, token))
    assert fetch.calls == 0  # HS256 never looks at the JWKS


@pytest.mark.parametrize("kid", [7, None, ["ec-key-1"]])
def test_kid_that_is_not_a_string_is_401(client: TestClient, kid: object) -> None:
    header = {"alg": "ES256", "typ": "JWT", "kid": kid}
    token = f"{b64url(json.dumps(header).encode())}.{b64url(json.dumps(valid_claims()).encode())}.c2ln"
    assert_invalid(call_me(client, token))


@pytest.mark.parametrize("header", [{"alg": "none"}, {"alg": "none", "kid": EC_KID}, {"kid": EC_KID}, {}])
def test_unsigned_tokens_are_401(client: TestClient, header: dict[str, Any]) -> None:
    token = f"{b64url(json.dumps(header).encode())}.{b64url(json.dumps(valid_claims()).encode())}."
    assert_invalid(call_me(client, token))


def test_garbage_token_is_401(client: TestClient) -> None:
    assert_invalid(call_me(client, "not-a-jwt"))


# --- HS256 (local Supabase, CI) -----------------------------------------------------------------------------


def test_hs256_token_with_the_local_secret_is_accepted(
    client: TestClient, make_token: TokenFactory, fetch: FakeFetch
) -> None:
    response = call_me(client, make_token())
    assert response.status_code == 200
    assert response.json() == {"id": USER_ID}
    assert fetch.calls == 0


@pytest.mark.parametrize(
    ("case", "token_args"),
    [
        ("wrong secret", {"key": "another-secret-" + "y" * 64}),
        ("expired", {"exp": 1}),
        ("anon key audience", {"aud": "anon"}),
        ("no audience", {"aud": None}),
        ("no expiry", {"exp": None}),
        ("no subject", {"sub": None}),
        ("empty subject", {"sub": ""}),
        ("other algorithm", {"algorithm": "HS512"}),
    ],
)
def test_invalid_hs256_tokens_are_401(
    client: TestClient, make_token: TokenFactory, case: str, token_args: dict[str, object]
) -> None:
    assert_invalid(call_me(client, make_token(**token_args)))


class TestWithoutSecret:
    """Production: only SUPABASE_URL is set, so HS256 is refused whatever it is signed with."""

    @pytest.fixture
    def settings(self) -> Settings:
        return Settings(supabase_url=HttpUrl(SUPABASE_URL))

    def test_hs256_is_401(self, client: TestClient, make_token: TokenFactory) -> None:
        assert_invalid(call_me(client, make_token(key=SECRET)))

    def test_hs256_signed_with_the_public_key_is_401(self, client: TestClient) -> None:
        token = forge_hs256({"alg": "HS256", "typ": "JWT", "kid": EC_KID}, valid_claims(), public_pem())
        assert_invalid(call_me(client, token))

    def test_es256_still_works(self, client: TestClient, make_token: TokenFactory) -> None:
        assert call_me(client, make_token(**ES256)).status_code == 200
