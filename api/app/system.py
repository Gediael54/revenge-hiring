"""Endpoints that belong to no business module: liveness and the caller's identity."""

from fastapi import APIRouter
from pydantic import BaseModel

from app.shared.auth import CurrentUser

router = APIRouter(tags=["system"])


class Health(BaseModel):
    status: str


class Me(BaseModel):
    id: str


@router.get("/health")
def health() -> Health:
    """Liveness check, no auth and no database."""
    return Health(status="ok")


@router.get("/me")
def me(user: CurrentUser) -> Me:
    """The id of the user the bearer token belongs to."""
    return Me(id=user.id)
