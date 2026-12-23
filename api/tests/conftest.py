"""Shared fixtures: an app with fixed settings, a JWKS served without network, and a factory of Supabase-like
tokens (HS256 like the local Supabase, ES256/RS256 like production)."""

import json
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from fastapi.testclient import TestClient
from jwt.algorithms import ECAlgorithm, RSAAlgorithm
from pydantic import HttpUrl, SecretStr

from app.main import create_app
from app.modules.jobs.labels import LabelerCache, get_labeler_cache
from app.modules.rules import Catalog, install
from app.shared.auth import get_jwks
from app.shared.db import Database, get_database
from app.shared.jwks import JwksCache, JwksUnavailableError
from app.shared.settings import Settings, get_settings

CATALOG_ROWS = Path(__file__).parent / "fixtures" / "catalog_rows.json"


# the catalog of the seed migration (supabase/migrations/20261218100000_catalog_tables.sql), installed
# before any test module is imported; the robot's integration tests check this snapshot against the database
CATALOG = Catalog.from_rows(json.loads(CATALOG_ROWS.read_text(encoding="utf-8")))
install(CATALOG)


SECRET = "test-secret-" + "x" * 64  # long enough for HS512 too, so PyJWT raises no key warning
USER_ID = "00000000-0000-0000-0000-000000000001"
SUPABASE_URL = "http://127.0.0.1:54321"

# The project's current signing key (what production uses), and keys that are not in its JWKS.
EC_KEY = ec.generate_private_key(ec.SECP256R1())
EC_KID = "ec-key-1"
RSA_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
RSA_KID = "rsa-key-1"
OTHER_EC_KEY = ec.generate_private_key(ec.SECP256R1())

TokenFactory = Callable[..., str]


def public_jwk(private_key: ec.EllipticCurvePrivateKey | rsa.RSAPrivateKey, kid: str) -> dict[str, Any]:
    """The public half as a JWK, the way Supabase publishes it."""
    if isinstance(private_key, ec.EllipticCurvePrivateKey):
        jwk = ECAlgorithm.to_jwk(private_key.public_key(), as_dict=True)
        jwk["alg"] = "ES256"
    else:
        jwk = RSAAlgorithm.to_jwk(private_key.public_key(), as_dict=True)
        jwk["alg"] = "RS256"
    return {**jwk, "kid": kid, "use": "sig", "key_ops": ["verify"]}


class FakeFetch:
    """Stands in for the HTTP fetch of the JWKS: serves ``document`` (or raises ``error``), counts calls."""

    def __init__(self) -> None:
        self.document: dict[str, Any] = {"keys": [public_jwk(EC_KEY, EC_KID), public_jwk(RSA_KEY, RSA_KID)]}
        self.error: JwksUnavailableError | None = None
        self.calls = 0

    def __call__(self) -> dict[str, Any]:
        self.calls += 1
        if self.error is not None:
            raise self.error
        return self.document


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def settings() -> Settings:
    return Settings(supabase_url=HttpUrl(SUPABASE_URL), supabase_jwt_secret=SecretStr(SECRET))


@pytest.fixture
def fetch() -> FakeFetch:
    return FakeFetch()


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def jwks(fetch: FakeFetch, clock: FakeClock) -> JwksCache:
    return JwksCache(fetch, ttl_seconds=600, min_refresh_interval_seconds=10, clock=clock)


@pytest.fixture
def client(settings: Settings, jwks: JwksCache) -> Iterator[TestClient]:
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_jwks] = lambda: jwks
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def make_token() -> TokenFactory:
    """Builds a token the way Supabase Auth does. ``key``/``algorithm``/``headers`` choose the signature
    (HS256 with the local secret by default); keyword arguments replace or remove (None) claims."""

    def build(
        key: str | ec.EllipticCurvePrivateKey | rsa.RSAPrivateKey = SECRET,
        algorithm: str = "HS256",
        headers: dict[str, Any] | None = None,
        **overrides: object,
    ) -> str:
        claims: dict[str, object] = {
            "sub": USER_ID,
            "role": "authenticated",
            "aud": "authenticated",
            "exp": int(time.time()) + 3600,
        }
        claims.update(overrides)
        claims = {name: value for name, value in claims.items() if value is not None}
        return jwt.encode(claims, key, algorithm=algorithm, headers=headers)

    return build


# ------------------------------------------------------------------ endpoints that read the database
@pytest.fixture
def wire(db_tables: dict[str, list[dict[str, Any]]]) -> Any:  # noqa: ANN401 - tests.fake_postgrest.FakePostgrest
    """An in-memory PostgREST over the test module's ``db_tables`` fixture."""
    from tests.fake_postgrest import FakePostgrest  # noqa: PLC0415 - it imports this module's constants

    return FakePostgrest(db_tables)


@pytest.fixture
def api(settings: Settings, jwks: JwksCache, wire: Any, make_token: TokenFactory) -> Iterator[TestClient]:  # noqa: ANN401
    """The app with a signed-in user whose database calls go to ``wire``."""
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_jwks] = lambda: jwks
    database = Database("http://db", "anon", "token", wire)
    app.dependency_overrides[get_database] = lambda: database
    labelers = LabelerCache()  # one per test: the rule rows of one test are not the next one's
    app.dependency_overrides[get_labeler_cache] = lambda: labelers
    with TestClient(app, headers={"Authorization": f"Bearer {make_token()}"}) as client:
        yield client
