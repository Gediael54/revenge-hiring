"""The resume endpoints the site's server calls (BFF)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from app.modules.profiles import load_job, load_profile, profile_state
from app.modules.rules import CATALOG_TABLES, Catalog, TechDictionary
from app.shared.auth import CurrentUser
from app.shared.db import UserDatabase

from .stories import build_resume_from_stories, complete, drop_empty

router = APIRouter(prefix="/resumes", tags=["resumes"])


class FromStories(BaseModel):
    job_id: int


class ResumeResult(BaseModel):
    resume: dict[str, Any]


@router.post("/from-stories")
def from_stories(body: FromStories, user: CurrentUser, db: UserDatabase) -> ResumeResult:
    """The job's resume assembled from the stories of Minha base, saved as the job's edited resume (the editor
    and the PDF the robot's resume already uses)."""
    job = load_job(db, body.job_id, "id,titulo,requisitos,atividades,idioma,frente")
    row = load_profile(db, user.id)
    if job is None or row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Vaga ou perfil não encontrado.")
    base = profile_state(row).base
    if not any(e["conquistas"] for e in base["experiencias"]):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Sua base ainda não tem histórias: responda a entrevista na Minha base.",
        )
    rules = db.select_many({t: {"select": "*"} for t in CATALOG_TABLES})
    built = build_resume_from_stories(base, job, TechDictionary.from_rows(rules), Catalog.from_rows(rules))
    resume = drop_empty(complete(built))
    db.update("vagas", {"curriculo_editado": resume}, {"id": f"eq.{body.job_id}"})
    return ResumeResult(resume=resume)
