"""Shared fixtures: an app with fixed settings and a factory of Supabase-like tokens."""

import time
from collections.abc import Callable, Iterator

import jwt
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.main import create_app
from app.shared.settings import Settings, get_settings

SECRET = "test-secret-" + "x" * 64  # long enough for HS512 too, so PyJWT raises no key warning
USER_ID = "00000000-0000-0000-0000-000000000001"

TokenFactory = Callable[..., str]


@pytest.fixture
def settings() -> Settings:
    return Settings(supabase_jwt_secret=SecretStr(SECRET))


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def make_token() -> TokenFactory:
    """Builds a token the way Supabase Auth does; keyword arguments replace or remove (None) claims."""

    def build(secret: str = SECRET, algorithm: str = "HS256", **overrides: object) -> str:
        claims: dict[str, object] = {
            "sub": USER_ID,
            "role": "authenticated",
            "aud": "authenticated",
            "exp": int(time.time()) + 3600,
        }
        claims.update(overrides)
        claims = {key: value for key, value in claims.items() if value is not None}
        return jwt.encode(claims, secret, algorithm=algorithm)

    return build
