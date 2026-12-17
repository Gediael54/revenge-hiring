"""Every way a token can be wrong ends in 401 "Invalid token"."""

import pytest
from fastapi.testclient import TestClient

from tests.conftest import TokenFactory


@pytest.mark.parametrize(
    ("case", "token_args"),
    [
        ("wrong secret", {"secret": "another-secret-" + "y" * 64}),
        ("expired", {"exp": 1}),
        ("anon key audience", {"aud": "anon"}),
        ("no audience", {"aud": None}),
        ("no expiry", {"exp": None}),
        ("no subject", {"sub": None}),
        ("empty subject", {"sub": ""}),
        ("other algorithm", {"algorithm": "HS512"}),
    ],
)
def test_invalid_tokens_are_401(
    client: TestClient, make_token: TokenFactory, case: str, token_args: dict[str, object]
) -> None:
    response = client.get("/me", headers={"Authorization": f"Bearer {make_token(**token_args)}"})
    assert response.status_code == 401, case
    assert response.json() == {"detail": "Invalid token"}
    assert response.headers["www-authenticate"] == "Bearer"


def test_garbage_token_is_401(client: TestClient) -> None:
    response = client.get("/me", headers={"Authorization": "Bearer not-a-jwt"})
    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid token"}


def test_unsigned_token_is_401(client: TestClient, make_token: TokenFactory) -> None:
    header, body, _ = make_token().split(".")
    response = client.get("/me", headers={"Authorization": f"Bearer {header}.{body}."})
    assert response.status_code == 401
