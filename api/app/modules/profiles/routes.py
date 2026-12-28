"""The profile endpoints the site's server calls (BFF): Minha base (raw text and whole resumes), the
interview's questions and answers, and the "Meu perfil" form. The site passes what the person typed, as typed;
every rule (limits, which engine reads the text, what is saved) is here. A message for the person comes as a
422 ``detail``, in Portuguese."""

from __future__ import annotations

import re
from typing import Any

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from app.shared.auth import CurrentUser
from app.shared.db import Database, UserDatabase

from . import store
from .base import to_text
from .document import is_document, read_document
from .form import WORK_MODES, FormError, ProfileForm, read_form, read_sections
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

NO_PROFILE = "Perfil não encontrado."
MAX_TEXT = 20000
ANSWER_MARK = re.compile(r"^\[#.+?\s+\w+\]")  # names a story id or "exp:<name>", and a name has spaces


def _say(message: str, code: int = status.HTTP_422_UNPROCESSABLE_CONTENT) -> HTTPException:
    return HTTPException(code, message)


def _profile(db: Database, user_id: str) -> dict[str, Any]:
    row = store.load_profile(db, user_id)
    if row is None:
        raise _say(NO_PROFILE, status.HTTP_404_NOT_FOUND)
    return row


class MyProfile(BaseModel):
    """``profile``: the row, its sections always filled in (read from the text on an old profile)."""

    profile: dict[str, Any]
    work_modes: list[str]
    affirmative_groups: list[dict[str, Any]]


@router.get("/me")
def my_profile(user: CurrentUser, db: UserDatabase) -> MyProfile:
    """The account's only profile and the options its form offers."""
    row, groups = store.load_form(db, user.id)
    if row is None:
        raise _say(NO_PROFILE, status.HTTP_404_NOT_FOUND)
    return MyProfile(
        profile={**row, "perfil_estruturado": profile_state(row).base},
        work_modes=list(WORK_MODES),
        affirmative_groups=groups,
    )


class Saved(BaseModel):
    message: str


@router.put("/me")
def save_my_profile(body: ProfileForm, user: CurrentUser, db: UserDatabase) -> Saved:
    try:
        columns = read_form(body)
    except FormError as e:
        raise _say(str(e)) from e
    if not store.save_form(db, user.id, columns):
        raise _say(NO_PROFILE, status.HTTP_404_NOT_FOUND)
    return Saved(message="Perfil salvo.")


class Sections(BaseModel):
    sections: str


class ProfileText(BaseModel):
    text: str


@router.post("/text")
def profile_text(body: Sections, user: CurrentUser) -> ProfileText:
    """The text the robot reads for these sections, before they are saved."""
    try:
        return ProfileText(text=to_text(read_sections(body.sections)))
    except FormError as e:
        raise _say(str(e)) from e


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


class Entries(BaseModel):
    entries: list[dict[str, Any]]


@router.get("/entries")
def list_entries(user: CurrentUser, db: UserDatabase) -> Entries:
    """The texts already sent to Minha base, newest first."""
    return Entries(entries=store.load_entries(db))


@router.delete("/entries/{entry_id}")
def delete_entry(entry_id: int, user: CurrentUser, db: UserDatabase) -> Saved:
    """Deletes the kept text; what it added to the profile stays."""
    if not store.delete_entry(db, entry_id):
        raise _say("Texto não encontrado.", status.HTTP_404_NOT_FOUND)
    return Saved(message="Texto apagado.")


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
