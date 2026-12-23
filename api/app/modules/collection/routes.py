"""The career sites endpoints (BFF): the pages the robot visits every day, the robot's own and the ones people
add. The list is shared; each person removes only what they added (RLS)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.shared.auth import CurrentUser
from app.shared.db import CHECK_VIOLATION, UNIQUE_VIOLATION, DatabaseError, UserDatabase
from app.shared.urls import NOT_HTTP, is_http_url

from .career_sites import check_page as check
from .career_sites import find_duplicate, read_page

router = APIRouter(prefix="/career-sites", tags=["collection"])

COLUMNS = "id,empresa,url,criado_por,sistema,da_base,last_checked_at,last_found_count,last_error"
ADDED = "Site adicionado. O robô passa a ler essa página na próxima execução."
ADDED_NO_JOBS = (
    "Site adicionado, mas a página não parece listar vagas. Confira se é a página de vagas (e não a página "
    "inicial). O robô vai tentar ler mesmo assim."
)
# what the database's own checks refuse
REFUSED = {
    UNIQUE_VIOLATION: "Esse site já está na lista.",
    CHECK_VIOLATION: "O nome da empresa é longo demais (até 80 caracteres).",
}


def _say(message: str) -> HTTPException:
    return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, message)


def get_page_reader() -> Callable[[str], str]:
    """FastAPI dependency: how a page is opened (tests override it)."""
    return read_page


class CareerSites(BaseModel):
    sites: list[dict[str, Any]]


@router.get("")
def list_sites(user: CurrentUser, db: UserDatabase) -> CareerSites:
    """Every site, by company; ``mine``: added by this person, who can remove it."""
    rows = db.select("sites_carreira", {"select": COLUMNS, "order": "empresa"})
    return CareerSites(sites=[{"mine": r.pop("criado_por") == user.id, **r} for r in rows])


class NewSite(BaseModel):
    company: str = ""
    url: str = ""


class Done(BaseModel):
    """``warning``: it was saved, but the person should look at it."""

    message: str
    warning: bool = False


@router.post("")
def add_site(
    body: NewSite, db: UserDatabase, read: Annotated[Callable[[str], str], Depends(get_page_reader)]
) -> Done:
    """Adds a page that opens and is not monitored yet; one without signs of jobs is added with a warning."""
    company, url = body.company.strip(), body.url.strip()
    if not company:
        raise _say("Informe a empresa.")
    if not is_http_url(url):
        raise _say(NOT_HTTP)
    tables = db.select_many(
        {"sites_carreira": {"select": "empresa,url,sistema"}, "career_page_signs": {"select": "pattern"}}
    )
    known = find_duplicate(tables["sites_carreira"], company, url)
    if known:
        name = f"{known['empresa']} ({known['sistema']})"
        raise _say(f"Já monitorada: {name}. Não é preciso cadastrar de novo.")
    page = check(url, [s["pattern"] for s in tables["career_page_signs"]], read)
    if page.problem:
        raise _say(f"Não consegui abrir essa página: {page.problem}. Confira o endereço.")
    try:
        db.insert("sites_carreira", {"empresa": company, "url": url})
    except DatabaseError as e:
        if e.code in REFUSED:
            raise _say(REFUSED[e.code]) from e
        raise
    return Done(message=ADDED) if page.lists_jobs else Done(message=ADDED_NO_JOBS, warning=True)


@router.delete("/{site_id}")
def remove_site(site_id: int, db: UserDatabase) -> Done:
    if not db.delete("sites_carreira", {"id": f"eq.{site_id}"}):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Site não encontrado.")
    return Done(message="Site removido.")
