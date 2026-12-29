"""Jobs a person adds by hand (BFF): a link or the pasted text of a job seen outside the robot's sources. The
robot turns each request into a job; until then it can be cancelled."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from app.shared.auth import CurrentUser
from app.shared.db import CHECK_VIOLATION, DatabaseError, UserDatabase
from app.shared.urls import NOT_HTTP, is_http_url

from .robot import Robot

router = APIRouter(prefix="/job-requests", tags=["jobs"])

LISTED = 50
PENDING = "Pendente"
NO_PROFILE = "Sua conta ainda não tem perfil."
# the database's check (table job_requests) is the rule: a link, or a description of at least 50 characters
TOO_SHORT = "Cole o link da vaga ou a descrição completa (pelo menos 50 caracteres)."
STARTED = "Vaga enviada. O robô já começou: em alguns minutos o currículo e o Sobre Mim aparecem aqui."
WAITING = "Vaga enviada. O robô gera o currículo e o Sobre Mim na próxima execução."


class JobRequests(BaseModel):
    has_profile: bool
    requests: list[dict[str, Any]]


@router.get("")
def list_requests(user: CurrentUser, db: UserDatabase) -> JobRequests:
    """The newest requests of the account, and whether it can add one."""
    rows = db.select_many(
        {
            "profiles": {"select": "id", "owner_id": f"eq.{user.id}", "limit": "1"},
            "job_requests": {
                "select": "id,url,title,company,status,error,job_id,created_at",
                "order": "created_at.desc",
                "limit": str(LISTED),
            },
        }
    )
    return JobRequests(has_profile=bool(rows["profiles"]), requests=rows["job_requests"])


class NewRequest(BaseModel):
    """The form as typed."""

    url: str = ""
    title: str = ""
    company: str = ""
    description: str = ""
    notes: str = ""


class Done(BaseModel):
    message: str


@router.post("")
def add_request(body: NewRequest, user: CurrentUser, db: UserDatabase, robot: Robot) -> Done:
    url = body.url.strip()
    if url and not is_http_url(url):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, NOT_HTTP)
    profiles = db.select("profiles", {"select": "id", "owner_id": f"eq.{user.id}", "limit": "1"})
    if not profiles:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NO_PROFILE)
    row = {
        "profile_id": profiles[0]["id"],
        "url": url,
        "title": body.title.strip(),
        "company": body.company.strip(),
        "description": body.description.strip(),
        "notes": body.notes.strip(),
    }
    try:
        db.insert("job_requests", row)
    except DatabaseError as e:
        if e.code == CHECK_VIOLATION:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, TOO_SHORT) from e
        raise
    return Done(message=STARTED if robot() else WAITING)


@router.delete("/{request_id}")
def cancel_request(request_id: int, db: UserDatabase) -> Done:
    """Cancels a request the robot has not read yet."""
    if not db.delete("job_requests", {"id": f"eq.{request_id}", "status": f"eq.{PENDING}"}):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Pedido não encontrado ou já processado.")
    return Done(message="Pedido cancelado.")
