"""The profile endpoints the site's server calls (BFF): Minha base (raw text and whole resumes), the
interview's questions and answers. The site passes what the person typed, as typed; every rule (limits, which
engine reads the text, what is saved) is here. A message for the person comes as a 422 ``detail``, in
Portuguese."""

from __future__ import annotations

import re
from typing import Any

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from app.shared.auth import CurrentUser
from app.shared.db import Database, UserDatabase

from . import store
from .document import is_document, read_document
from .interview import (
    answer_question,
    build_questions,
    dismissed_keys,
    find_gaps,
    job_demand,
    job_questions,
    parse_question,
    profile_map,
    profile_state,
    summarize,
)
from .organizer import organize

router = APIRouter(prefix="/profiles", tags=["profiles"])

MAX_TEXT = 20000
ANSWER_MARK = re.compile(r"^\[#.+?\s+\w+\]")  # names a story id or "exp:<name>", and a name has spaces


def _say(message: str, code: int = status.HTTP_422_UNPROCESSABLE_CONTENT) -> HTTPException:
    return HTTPException(code, message)


def _profile(db: Database, user_id: str) -> dict[str, Any]:
    row = store.load_profile(db, user_id)
    if row is None:
        raise _say("Perfil não encontrado.", status.HTTP_404_NOT_FOUND)
    return row


class RawText(BaseModel):
    """Minha base's form, as posted: the text, the answer mark of a clicked question, and what the text is
    about ("" = as written, "nova" = a new experience, "exp:<index>" = one of the profile's)."""

    text: str = ""
    answer: str = ""
    target: str = ""
    new_company: str = ""
    new_role: str = ""
    new_period: str = ""


class RawTextResult(BaseModel):
    report: dict[str, Any]


@router.post("/raw-text")
def organize_raw_text(body: RawText, user: CurrentUser, db: UserDatabase) -> RawTextResult:
    """Organizes the text into the profile (a whole resume through the document reader, notes and answers
    through the organizer), saves it and keeps the original text with its report."""
    text = f"{body.answer}{body.text}".strip()
    if not ANSWER_MARK.sub("", text, count=1).strip():
        raise _say("Escreva ou cole algum texto.")
    if len(text) > MAX_TEXT:
        raise _say("Texto grande demais: mande em partes de até 20 mil caracteres.")
    row = _profile(db, user.id)
    base = profile_state(row).base
    dictionary = store.load_dictionary(db)
    if not body.answer and is_document(text):
        profile, report = read_document(text, base, dictionary)
    else:
        experience = int(body.target[4:]) if re.fullmatch(r"exp:[0-9]+", body.target) else None
        new = (
            {"empresa": body.new_company, "cargo": body.new_role, "periodo": body.new_period}
            if body.target == "nova"
            else None
        )
        profile, report = organize(text, base, dictionary, experience=experience, new=new)
    store.save_profile(db, row["id"], profile)
    stored = report.to_json()
    store.save_entry(db, row["id"], text, stored)
    return RawTextResult(report=stored)


class Questions(BaseModel):
    questions: list[dict[str, Any]]
    map: list[dict[str, Any]] | None = None


def _scope_questions(db: Database, user_id: str, scope: str) -> Questions | None:
    """Minha base ("base": the whole profile map) or a job page ("job:<id>": the job's missing
    technologies)."""
    if scope != "base" and not re.fullmatch(r"job:[0-9]+", scope):
        return None
    row = store.load_profile(db, user_id)
    if row is None:
        return None
    state = profile_state(row)
    rows = store.load_question_rows(db)
    dismissed = dismissed_keys(store.load_dismissed(db))
    dictionary = store.load_dictionary(db)
    if scope == "base":
        gaps = find_gaps(state, job_demand(store.load_demand_jobs(db), state.base, dictionary))
        return Questions(questions=build_questions(gaps, rows, dismissed), map=profile_map(gaps, rows))
    job = store.load_job(db, int(scope[4:]))
    if job is None:
        return None
    return Questions(questions=job_questions(job, state, rows, dictionary, dismissed))


@router.get("/interview")
def interview(scope: str, user: CurrentUser, db: UserDatabase) -> Questions:
    """The open questions of a scope, highest priority first."""
    found = _scope_questions(db, user.id, scope)
    if found is None:
        raise _say("Perfil ou vaga não encontrado.", status.HTTP_404_NOT_FOUND)
    return found


class InterviewAnswer(BaseModel):
    """One answer, as posted: the question (the JSON the page got) and the text; ``scope`` asks for the
    scope's questions again, so the next one shows at once."""

    question: str
    text: str = ""
    scope: str = ""


class AnswerResult(BaseModel):
    question: str
    answer: str
    summary: str
    questions: list[dict[str, Any]] | None = None
    map: list[dict[str, Any]] | None = None


@router.post("/interview/answers")
def answer(body: InterviewAnswer, user: CurrentUser, db: UserDatabase) -> AnswerResult:
    """Parses the answer by rules, adds it to the profile without overwriting anything, and keeps it as typed
    with the question it answered."""
    text = body.text.strip()
    question = parse_question(body.question)
    if question is None:
        raise _say("Pergunta inválida: recarregue a página.")
    if not text:
        raise _say("Escreva a sua resposta.")
    if len(text) > MAX_TEXT:
        raise _say("Resposta grande demais: mande em partes de até 20 mil caracteres.")
    row = _profile(db, user.id)
    before = profile_state(row)
    result = answer_question(question, text, before, store.load_dictionary(db))
    if result.state is not before:
        store.save_profile(db, row["id"], result.state.base, result.columns)
    store.save_entry(db, row["id"], text, result.report.to_json())
    fresh = _scope_questions(db, user.id, body.scope) if body.scope else None
    return AnswerResult(
        question=result.report.question,
        answer=text,
        summary=summarize(result.report),
        questions=fresh.questions if fresh else None,
        map=fresh.map if fresh else None,
    )
