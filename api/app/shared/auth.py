"""Authentication: the caller is the Supabase user whose access token comes in the Authorization header."""

from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict

from app.shared.settings import Settings, get_settings

# Supabase signs user tokens with the project's JWT secret (HMAC-SHA256).
ALGORITHM = "HS256"
REQUIRED_CLAIMS = ["exp", "sub", "aud"]

_bearer = HTTPBearer(auto_error=False)


class AuthenticatedUser(BaseModel):
    """The signed-in user. The token is kept so database calls can run as this user, under RLS."""

    model_config = ConfigDict(frozen=True)

    id: str
    access_token: str


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthenticatedUser:
    """FastAPI dependency: verifies the bearer token and returns its user, or answers 401."""
    if credentials is None:
        raise _unauthorized("Not authenticated")
    token = credentials.credentials
    try:
        claims = jwt.decode(
            token,
            settings.supabase_jwt_secret.get_secret_value(),
            algorithms=[ALGORITHM],
            audience=settings.supabase_jwt_audience,
            options={"require": REQUIRED_CLAIMS},
        )
    except jwt.PyJWTError as error:
        raise _unauthorized("Invalid token") from error
    subject = claims["sub"]
    if not subject:
        raise _unauthorized("Invalid token")
    return AuthenticatedUser(id=subject, access_token=token)


CurrentUser = Annotated[AuthenticatedUser, Depends(get_current_user)]
