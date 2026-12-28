"""Authentication: the caller is the Supabase user whose access token comes in the Authorization header.

Supabase signs user tokens with an asymmetric key (ES256, or RS256) published in the project's JWKS; the local
Supabase used in development and CI still signs with the legacy HS256 secret. The token header's ``alg`` picks
the verification, from a fixed allow-list:

- ES256/RS256: the public key with the header's ``kid``, from the JWKS (``jwks.JwksCache``);
- HS256: ``SUPABASE_JWT_SECRET``, and only when it is configured (never in production);
- anything else, ``none`` included: 401.
"""

from functools import lru_cache
from typing import Annotated, Any

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict

from app.shared.jwks import JwksCache, JwksUnavailableError, UnknownKeyError, http_fetch
from app.shared.settings import Settings, get_settings

ASYMMETRIC_ALGORITHMS = frozenset({"ES256", "RS256"})
HMAC_ALGORITHM = "HS256"
REQUIRED_CLAIMS = ["exp", "sub", "aud"]

_bearer = HTTPBearer(auto_error=False)


class AuthenticatedUser(BaseModel):
    """The signed-in user. The token is kept so database calls can run as this user, under RLS."""

    model_config = ConfigDict(frozen=True)

    id: str
    access_token: str
    is_admin: bool = False  # app_metadata.role, which only the project's owner sets; RLS checks it too


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def _keys_unavailable() -> HTTPException:
    # 503, not 401: the token was not judged. A 401 would tell the caller to drop a session that may be valid;
    # a 503 says "retry", and shows up as our outage in monitoring rather than as users with bad tokens.
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Authentication temporarily unavailable",
        headers={"Retry-After": "5"},
    )


@lru_cache(maxsize=4)
def _jwks_cache(url: str, ttl_seconds: float) -> JwksCache:
    return JwksCache(http_fetch(url), ttl_seconds)


def get_jwks(settings: Annotated[Settings, Depends(get_settings)]) -> JwksCache:
    """FastAPI dependency: the process-wide key cache of the configured project (tests override it)."""
    return _jwks_cache(settings.jwks_url, settings.supabase_jwks_ttl_seconds)


def _verification_key(header: dict[str, Any], settings: Settings, jwks: JwksCache) -> tuple[Any, str]:
    """The key and the single algorithm this token may be verified with; raises 401/503 otherwise."""
    algorithm = header.get("alg")
    if algorithm in ASYMMETRIC_ALGORITHMS:
        kid = header.get("kid")
        if not isinstance(kid, str) or not kid:
            raise _unauthorized("Invalid token")
        try:
            # A PyJWK is bound to its own algorithm: PyJWT refuses it for a token whose alg differs.
            return jwks.get(kid), algorithm
        except UnknownKeyError as error:
            raise _unauthorized("Invalid token") from error
        except JwksUnavailableError as error:
            raise _keys_unavailable() from error
    if algorithm == HMAC_ALGORITHM and settings.supabase_jwt_secret is not None:
        return settings.supabase_jwt_secret.get_secret_value(), algorithm
    raise _unauthorized("Invalid token")


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    settings: Annotated[Settings, Depends(get_settings)],
    jwks: Annotated[JwksCache, Depends(get_jwks)],
) -> AuthenticatedUser:
    """FastAPI dependency: verifies the bearer token and returns its user, or answers 401 (503 if the
    project's keys cannot be fetched)."""
    if credentials is None:
        raise _unauthorized("Not authenticated")
    token = credentials.credentials
    try:
        header = jwt.get_unverified_header(token)
    except jwt.PyJWTError as error:
        raise _unauthorized("Invalid token") from error
    key, algorithm = _verification_key(header, settings, jwks)
    try:
        claims = jwt.decode(
            token,
            key,
            algorithms=[algorithm],
            audience=settings.supabase_jwt_audience,
            options={"require": REQUIRED_CLAIMS},
        )
    except jwt.PyJWTError as error:
        raise _unauthorized("Invalid token") from error
    subject = claims["sub"]
    if not subject:
        raise _unauthorized("Invalid token")
    metadata = claims.get("app_metadata")
    is_admin = isinstance(metadata, dict) and metadata.get("role") == "admin"
    return AuthenticatedUser(id=subject, access_token=token, is_admin=is_admin)


CurrentUser = Annotated[AuthenticatedUser, Depends(get_current_user)]
