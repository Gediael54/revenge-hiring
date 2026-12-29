"""The jobs endpoints the site's server calls (BFF): the account's job list (searched, filtered, sorted,
counted and paged here) and one job, each job with its labels; and the changes a person makes to a job
(status, notes, edited resume). The database is read and written as the signed-in user, so RLS shows and
changes each person's own jobs only."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from datetime import UTC, datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from app.modules.resumes import complete, drop_empty
from app.shared.auth import CurrentUser
from app.shared.db import CHECK_VIOLATION, Database, DatabaseError, UserDatabase

from .filters import (
    ACTIVE,
    FACETS,
    PUBLISHED,
    Job,
    JobFilters,
    Selection,
    Sort,
    fold,
    names_in,
    select,
    sort_jobs,
)
from .labels import LABEL_COLUMNS, LABEL_TABLES, Labeler, LabelerCache, get_labeler_cache
from .search import MAX_SEARCH_CHARS, search_query
from .sentence import SEARCH_WORDS, read_sentence

router = APIRouter(prefix="/jobs", tags=["jobs"])

# what the list shows of each job, besides its labels
CARD_COLUMNS = (
    "id",
    "coletada_em",
    "url",
    "titulo",
    "empresa",
    "tipo",
    "localizacao",
    "senioridade",
    "salario",
    "contrato",
    "frente",
    "origem",
    "status",
    "aderente",
    "motivo",
    "match_rule",
    "match_score",
)
STORED_LABELS = "job_labels(version,labels)"
# the database answers at most 1,000 rows a read (max_rows in supabase/config.toml), whatever the limit asked:
# the list is read in pages, at the same time
PAGE_ROWS = 1000
MAX_JOBS = 5000
NO_PROFILE = "Sua conta ainda não tem perfil. Peça a quem administra o site para conferir o seu acesso."


def get_labeler(db: UserDatabase, cache: Annotated[LabelerCache, Depends(get_labeler_cache)]) -> Labeler:
    return cache.get(lambda: db.select_many({t: {"select": "*"} for t in (*LABEL_TABLES, SEARCH_WORDS)}))


CurrentLabeler = Annotated[Labeler, Depends(get_labeler)]


def _profile(db: Database, user_id: str) -> dict[str, Any]:
    rows = db.select("profiles", {"select": "id,active", "owner_id": f"eq.{user_id}", "limit": "1"})
    if not rows:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NO_PROFILE)
    return rows[0]


class ListQuery(BaseModel):
    """What the list shows. Every filter is a list of the options marked (values of ``JobList.options``)."""

    q: str = ""
    status: str = ACTIVE
    track: list[str] = []
    stack: list[str] = []
    level: list[str] = []
    work_mode: list[str] = []
    salary_band: list[str] = []
    contract: list[str] = []
    benefit: list[str] = []
    company: list[str] = []
    company_mode: Literal["only", "hide"] = "only"
    platform: list[str] = []
    published: int | None = Field(None, ge=0)
    sort: Sort = "recent"
    limit: int | None = Field(None, ge=1, le=MAX_JOBS)


class Option(BaseModel):
    value: str
    label: str
    count: int


class JobList(BaseModel):
    active: bool
    last_run: dict[str, Any] | None
    jobs: list[dict[str, Any]]
    total: int  # jobs that pass the filters; ``jobs`` has the first ``limit`` of them
    page_size: int
    status_counts: dict[str, int]  # over every job the search found, whatever the filters
    options: dict[str, list[Option]]


Rows = list[dict[str, Any]]


def _read_jobs(
    db: Database, query: Mapping[str, str], columns: Iterable[str], **others: Mapping[str, str]
) -> tuple[Rows, dict[str, Rows]]:
    """Every page of the jobs, and the ``others`` ({table: query}), read at the same time."""
    pages = [f"vagas#{at}" for at in range(0, MAX_JOBS, PAGE_ROWS)]
    read = {**query, "select": ",".join(columns), "limit": str(PAGE_ROWS)}
    rows = db.select_many({**{p: {**read, "offset": p.split("#")[1]} for p in pages}, **others})
    return [job for page in pages for job in rows.pop(page)], rows


def _labeled_jobs(
    db: Database, labeler: Labeler, profile_id: str, q: str
) -> tuple[list[Job], dict[str, Any] | None]:
    """The profile's jobs the search box's words find, and the robot's last run. The labels are the stored
    ones, or, when some job has none of the current rules (before the robot's next run), computed here, which
    needs the long texts."""
    query = {"perfil_id": f"eq.{profile_id}", "order": "coletada_em.desc,id.desc"}
    words = search_query(q)
    if words:
        query["search"] = f"wfts(portuguese).{words}"
    # the requirements are most of the list's weight: read only when the search looks into them
    columns = (*CARD_COLUMNS, *(["requisitos"] if q else []))
    jobs, others = _read_jobs(
        db,
        query,
        (*columns, STORED_LABELS),
        robot_runs={
            "select": "started_at,new_jobs,ruled_out,failed",
            "profile_id": f"eq.{profile_id}",
            "order": "started_at.desc",
            "limit": "1",
        },
    )
    last_run = next(iter(others["robot_runs"]), None)
    if all(labeler.is_current(j["job_labels"]) for j in jobs):
        return [{**j, **j["job_labels"]["labels"]} for j in jobs], last_run
    whole, _ = _read_jobs(db, query, dict.fromkeys((*CARD_COLUMNS, *LABEL_COLUMNS)))
    return [{**j, **labeler.labels(j)} for j in whole], last_run


def _options(labeler: Labeler, jobs: Sequence[Job], found: Selection) -> dict[str, list[Option]]:
    """Every filter's options: the fixed ones in the tables' order, the others from the jobs."""
    seen = {j["track"] for j in jobs}
    names = {
        "track": [t for t in labeler.track_options if t in seen],
        **labeler.listing.options(),
        **{facet: names_in(jobs, facet) for facet in ("stack", "company", "platform")},
    }
    options = {
        facet: [Option(value=n, label=n, count=found.counts[facet][fold(n)]) for n in names[facet]]
        for facet in FACETS
        if facet != "benefit"
    }
    options["benefit"] = [
        Option(value=key, label=name, count=found.counts["benefit"][fold(key)])
        for key, name in labeler.benefit_names.items()
    ]
    # the windows in days ("0": any date); the site words them
    options[PUBLISHED] = [
        Option(value=str(d), label=str(d), count=found.counts[PUBLISHED][str(d)])
        for d in (0, *labeler.listing.published_days)
    ]
    return options


@router.get("")
def list_jobs(
    user: CurrentUser, db: UserDatabase, labeler: CurrentLabeler, query: Annotated[ListQuery, Query()]
) -> JobList:
    """The account's jobs that pass the search box and the filters, sorted, the first ``limit`` of them; with
    each filter's options and counts, the jobs of each status and the robot's last run."""
    profile = _profile(db, user.id)
    asked = read_sentence(query.q[:MAX_SEARCH_CHARS].strip(), labeler.search_words)
    jobs, last_run = _labeled_jobs(db, labeler, profile["id"], asked.query)
    filters = JobFilters(
        status=query.status,
        chosen={facet: getattr(query, facet) for facet in FACETS},
        hide_companies=query.company_mode == "hide",
        published=query.published,
        text=asked.matcher(),
    )
    found = select(jobs, filters, labeler.listing, datetime.now(UTC))
    page_size = labeler.listing.jobs_per_page
    shown = sort_jobs(found.jobs, query.sort, labeler.listing)[: query.limit or page_size]
    hidden = {"job_labels", "requisitos", "beneficios", "plano_saude"}
    return JobList(
        active=bool(profile.get("active")),
        last_run=last_run,
        jobs=[{k: v for k, v in j.items() if k not in hidden} for j in shown],
        total=len(found.jobs),
        page_size=page_size,
        status_counts=Counter(j["status"] for j in jobs),
        options=_options(labeler, jobs, found),
    )


class OneJob(BaseModel):
    job: dict[str, Any]
    has_profile: bool  # without one there is nothing to write a resume from


@router.get("/{job_id}")
def get_job(job_id: int, user: CurrentUser, db: UserDatabase, labeler: CurrentLabeler) -> OneJob:
    """One job with all its columns and its labels (the job page); its resumes with every field filled."""
    found = db.select_many(
        {
            "vagas": {"select": "*", "id": f"eq.{job_id}", "limit": "1"},
            "profiles": {"select": "id", "owner_id": f"eq.{user.id}", "limit": "1"},
        }
    )
    if not found["vagas"]:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    job = found["vagas"][0]
    resumes = {c: complete(job[c]) if job.get(c) else None for c in ("curriculo", "curriculo_editado")}
    return OneJob(job={**job, **resumes, **labeler.labels(job)}, has_profile=bool(found["profiles"]))


class JobChanges(BaseModel):
    """What the job page changes; only the fields sent are saved. ``resume: null`` restores the robot's."""

    status: str = ""
    notes: str = ""
    resume: dict[str, Any] | None = None


class Saved(BaseModel):
    """``resume``: the edited resume as it was stored, when one was sent."""

    message: str
    resume: dict[str, Any] | None = None


NOT_FOUND = "Vaga não encontrada."


def _notes_limit(db: Database) -> int:
    rows = db.select("job_list_settings", {"select": "value", "key": "eq.max_notes_chars"})
    return int(rows[0]["value"])


@router.patch("/{job_id}", response_model_exclude_none=True)
def change_job(job_id: int, body: JobChanges, db: UserDatabase) -> Saved:
    """Saves the status (the database's check says which are valid), the notes (cut at ``max_notes_chars``)
    or the edited resume (every field present, empty items dropped)."""
    sent = body.model_fields_set
    values: dict[str, Any] = {}
    messages: list[str] = []
    if "status" in sent:
        values["status"] = body.status
        messages.append("Status atualizado.")
    if "notes" in sent:
        values["notas"] = body.notes[: _notes_limit(db)]
        messages.append("Notas salvas.")
    if "resume" in sent:
        values["curriculo_editado"] = drop_empty(complete(body.resume)) if body.resume else None
        messages.append("Currículo salvo." if body.resume else "Currículo original restaurado.")
    if not values:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Nada para salvar.")
    try:
        rows = db.update("vagas", values, {"id": f"eq.{job_id}", "select": "id"})
    except DatabaseError as e:
        if e.code == CHECK_VIOLATION:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Status inválido.") from e
        raise
    if not rows:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    return Saved(message=" ".join(messages), resume=values.get("curriculo_editado"))
