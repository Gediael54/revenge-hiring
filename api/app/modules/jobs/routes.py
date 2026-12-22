"""The jobs endpoints the site's server calls (BFF): the account's job list and one job, each with its labels
(track, technologies, level, work mode, salary band, contract, benefits, company, platform) computed here from
the rule tables; and the changes a person makes to a job (status, notes, edited resume). The database is read
and written as the signed-in user, so RLS shows and changes each person's own jobs only."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from app.modules.profiles import technologies_in
from app.modules.resumes import complete, drop_empty
from app.modules.rules import (
    CATALOG_TABLES,
    DICTIONARY_TABLES,
    Catalog,
    TechDictionary,
    TrackRules,
    install,
    job_track,
    track_options,
)
from app.shared.auth import CurrentUser
from app.shared.db import CHECK_VIOLATION, Database, DatabaseError, UserDatabase

from .listing import LISTING_TABLES, ListingRules
from .search import search_query

router = APIRouter(prefix="/jobs", tags=["jobs"])

LIST_COLUMNS = (
    "id,perfil_id,coletada_em,url,titulo,empresa,tipo,localizacao,senioridade,requisitos,salario,plano_saude,"
    "beneficios,contrato,frente,origem,tipo_fonte,status,aderente,motivo,match_rule,match_score"
)
# the database answers at most 1,000 rows a read (max_rows in supabase/config.toml), whatever the limit asked:
# the list is read in pages, at the same time
PAGE_ROWS = 1000
MAX_JOBS = 5000
TRACK_TABLES = ("tracks", "track_rules", "track_neighbors", "track_promotions", "track_settings")
NO_PROFILE = "Sua conta ainda não tem perfil. Peça a quem administra o site para conferir o seu acesso."


class Labeler:
    """The rule tables read once per request, and what they say about each job."""

    def __init__(self, tables: dict[str, list[dict[str, Any]]]) -> None:
        self.catalog = Catalog.from_rows({t: tables[t] for t in CATALOG_TABLES})
        install(self.catalog)  # the catalog's vocabulary, which job_track's term keys use
        self.dictionary = TechDictionary.from_rows({t: tables[t] for t in DICTIONARY_TABLES})
        self.tracks = TrackRules.from_rows(*(tables[t] for t in TRACK_TABLES))
        self.listing = ListingRules.from_rows({t: tables[t] for t in LISTING_TABLES})
        self.track_options = track_options(tables["tracks"], tables["track_rules"])
        self.benefit_names = {b["key"]: b["label"] for b in self.listing.benefit_labels()}

    def label(self, job: dict[str, Any]) -> dict[str, Any]:
        title, requirements = job.get("titulo") or "", job.get("requisitos") or ""
        benefits = self.listing.benefits(job.get("beneficios"), job.get("plano_saude"))
        return {
            **job,
            # the match engine's track, over the text the job keeps (title and requirements)
            "track": job_track(title, requirements, self.catalog, self.tracks),
            "stack": technologies_in(f"{title}. {requirements}", self.dictionary),
            "levels": self.listing.levels(job.get("senioridade")),
            "work_mode": self.listing.work_mode(job.get("tipo")),
            "salary_band": self.listing.salary_band(job.get("salario")),
            "contracts": self.listing.contracts(job.get("contrato")),
            "benefits": benefits,
            "benefit_labels": [self.benefit_names[b] for b in benefits],
            "company": self.listing.company(job.get("empresa")),
            "platform": self.listing.platform(job.get("origem")),
        }

    def options(self) -> dict[str, Any]:
        return {
            "track": self.track_options,
            **self.listing.options(),
            "benefit": [{"value": b["key"], "label": b["label"]} for b in self.listing.benefit_labels()],
        }


def _rule_queries() -> dict[str, dict[str, str]]:
    return {t: {"select": "*"} for t in (*CATALOG_TABLES, *TRACK_TABLES, *LISTING_TABLES)}


def _profile(db: Database, user_id: str) -> dict[str, Any]:
    rows = db.select("perfis", {"select": "id,ativo", "dono": f"eq.{user_id}", "limit": "1"})
    if not rows:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NO_PROFILE)
    return rows[0]


class JobList(BaseModel):
    active: bool
    last_run: dict[str, Any] | None
    jobs: list[dict[str, Any]]
    options: dict[str, Any]


@router.get("")
def list_jobs(user: CurrentUser, db: UserDatabase, q: str = "") -> JobList:
    """The account's newest jobs (the search box's words through the database's full-text search), each
    with its labels, the filters' options and the robot's last run."""
    profile = _profile(db, user.id)
    jobs_query = {
        "select": LIST_COLUMNS,
        "perfil_id": f"eq.{profile['id']}",
        "order": "coletada_em.desc,id.desc",
        "limit": str(PAGE_ROWS),
    }
    words = search_query(q)
    if words:
        jobs_query["search"] = f"wfts(portuguese).{words}"
    pages = range(0, MAX_JOBS, PAGE_ROWS)
    tables = db.select_many(
        {
            **_rule_queries(),
            **{f"vagas#{at}": {**jobs_query, "offset": str(at)} for at in pages},
            "execucoes": {
                "select": "iniciada_em,novas,descartadas,falhas",
                "perfil_id": f"eq.{profile['id']}",
                "order": "iniciada_em.desc",
                "limit": "1",
            },
        }
    )
    labeler = Labeler(tables)
    return JobList(
        active=bool(profile.get("ativo")),
        last_run=next(iter(tables["execucoes"]), None),
        jobs=[labeler.label(j) for at in pages for j in tables[f"vagas#{at}"]],
        options=labeler.options(),
    )


class OneJob(BaseModel):
    job: dict[str, Any]


@router.get("/{job_id}")
def get_job(job_id: int, user: CurrentUser, db: UserDatabase) -> OneJob:
    """One job with all its columns and its labels (the job page)."""
    tables = db.select_many({**_rule_queries(), "vagas": {"select": "*", "id": f"eq.{job_id}", "limit": "1"}})
    if not tables["vagas"]:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    return OneJob(job=Labeler(tables).label(tables["vagas"][0]))


class JobChanges(BaseModel):
    """What the job page changes; only the fields sent are saved. ``resume: null`` restores the robot's."""

    status: str = ""
    notes: str = ""
    resume: dict[str, Any] | None = None


class Saved(BaseModel):
    message: str


NOT_FOUND = "Vaga não encontrada."


def _notes_limit(db: Database) -> int:
    rows = db.select("job_list_settings", {"select": "value", "key": "eq.max_notes_chars"})
    return int(rows[0]["value"])


@router.patch("/{job_id}")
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
    return Saved(message=" ".join(messages))
