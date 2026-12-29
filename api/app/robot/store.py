"""The robot's access to Supabase through its REST API (PostgREST), with the service_role key.

Environment: SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY. The service_role ignores RLS: it exists only in the
robot (a GitHub secret), never in the site or in the API.
"""

from __future__ import annotations

import logging
import os
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime, timedelta
from typing import Any

import requests

from app.modules.jobs import LABEL_COLUMNS, LABEL_TABLES
from app.modules.matching import EligibilityRules
from app.modules.rules import CATALOG_TABLES, Catalog, TrackRules

Row = dict[str, Any]
KnownKeys = tuple[set[str], set[str]]  # the url keys and the company + title keys of the stored jobs

log = logging.getLogger(__name__)

PAGE_SIZE = 1000  # PostgREST's default limit
BATCH = 200
TIMEOUT = 60
TRACK_TABLES = ("tracks", "track_rules", "track_neighbors", "track_promotions", "track_settings")

MINIMAL = "return=minimal"
IGNORE_DUPLICATES = "resolution=ignore-duplicates"
MERGE_DUPLICATES = "resolution=merge-duplicates"


def _batches(rows: Sequence[Row]) -> list[Sequence[Row]]:
    return [rows[i : i + BATCH] for i in range(0, len(rows), BATCH)]


class RobotStore:
    def __init__(
        self, url: str | None = None, key: str | None = None, session: requests.Session | None = None
    ) -> None:
        self.url = (url or os.environ["SUPABASE_URL"]).rstrip("/") + "/rest/v1"
        key = key or os.environ["SUPABASE_SERVICE_ROLE_KEY"]
        self.http = session or requests.Session()
        self.http.headers.update({"apikey": key, "Authorization": f"Bearer {key}"})

    # ---------------------------------------------------------------- requests
    def _read(self, table: str, params: Mapping[str, str]) -> list[Row]:
        """Every row, page by page."""
        rows: list[Row] = []
        while True:
            r = self.http.get(
                f"{self.url}/{table}",
                params=dict(params),
                headers={"Range-Unit": "items", "Range": f"{len(rows)}-{len(rows) + PAGE_SIZE - 1}"},
                timeout=TIMEOUT,
            )
            r.raise_for_status()
            page: list[Row] = r.json()
            rows += page
            if len(page) < PAGE_SIZE:
                return rows

    def _post(
        self,
        table: str,
        body: Row | Sequence[Row],
        prefer: str = MINIMAL,
        params: Mapping[str, str] | None = None,
    ) -> requests.Response:
        r = self.http.post(
            f"{self.url}/{table}",
            params=dict(params or {}),
            json=body,
            headers={"Prefer": prefer},
            timeout=TIMEOUT,
        )
        r.raise_for_status()
        return r

    def _patch(self, table: str, params: Mapping[str, str], values: Row) -> None:
        r = self.http.patch(
            f"{self.url}/{table}",
            params=dict(params),
            json=values,
            headers={"Prefer": MINIMAL},
            timeout=TIMEOUT,
        )
        r.raise_for_status()

    # ---------------------------------------------------------------- rules
    def track_rules(self) -> TrackRules:
        return TrackRules.from_rows(*(self._read(t, {"select": "*"}) for t in TRACK_TABLES))

    def eligibility(self) -> EligibilityRules:
        """Who may apply: the affirmative groups and the match settings."""
        return EligibilityRules.from_rows(
            self._read("affirmative_groups", {"select": "*"}), self._read("match_settings", {"select": "*"})
        )

    def catalog(self) -> Catalog:
        """The engines' catalog: areas, track groups and the technology vocabulary."""
        return Catalog.from_rows({t: self._read(t, {"select": "*"}) for t in CATALOG_TABLES})

    # ---------------------------------------------------------------- the job list's labels
    def label_rules(self) -> dict[str, list[Row]]:
        """The rule tables behind a job's labels (app.modules.jobs Labeler)."""
        return {t: self._read(t, {"select": "*"}) for t in LABEL_TABLES}

    def label_versions(self) -> dict[int, str | None]:
        """{job id: version of its stored labels, None without them}, for every job."""
        rows = self._read("vagas", {"select": "id,job_labels(version)", "order": "id"})
        return {r["id"]: (r["job_labels"] or {}).get("version") for r in rows}

    def jobs_to_label(self, ids: Sequence[int]) -> list[Row]:
        return self._read(
            "vagas",
            {
                "id": f"in.({','.join(map(str, ids))})",
                "order": "id",
                "select": ",".join(("id", *LABEL_COLUMNS)),
            },
        )

    def save_job_labels(self, rows: Sequence[Row]) -> None:
        self._post("job_labels", rows, f"{MERGE_DUPLICATES},{MINIMAL}", {"on_conflict": "job_id"})

    # ---------------------------------------------------------------- profiles
    def active_profiles(self) -> list[Row]:
        return self._read("profiles", {"active": "eq.true", "select": "*", "order": "created_at"})

    def profile_translations(self) -> dict[str, dict[str, dict[str, str]]]:
        """{profile id: {language: {line of the profile: the line in that language}}}."""
        out: dict[str, dict[str, dict[str, str]]] = {}
        columns = {
            "select": "perfil_id,language,source,text",
            "order": "perfil_id,language,source_hash",
        }
        for r in self._read("profile_translations", columns):
            out.setdefault(r["perfil_id"], {}).setdefault(r["language"], {})[r["source"]] = r["text"]
        return out

    def save_profile_translations(self, rows: Sequence[Row]) -> None:
        """A line the person translated in the meantime stays as they wrote it."""
        if rows:
            self._post(
                "profile_translations",
                rows,
                f"{IGNORE_DUPLICATES},{MINIMAL}",
                {"on_conflict": "perfil_id,language,source_hash"},
            )

    # ---------------------------------------------------------------- jobs
    def known_keys(self, profile_id: str) -> KnownKeys:
        rows = self._read("vagas", {"perfil_id": f"eq.{profile_id}", "select": "chave_url,chave_titulo"})
        return {r["chave_url"] for r in rows}, {r["chave_titulo"] for r in rows if r["chave_titulo"]}

    def profile_jobs(self, profile_id: str, columns: str) -> list[Row]:
        return self._read("vagas", {"perfil_id": f"eq.{profile_id}", "select": columns})

    def insert_jobs(self, rows: Sequence[Row]) -> None:
        """The ones already stored (same profile and link) are left as they are."""
        for batch in _batches(rows):
            self._post(
                "vagas", batch, f"{IGNORE_DUPLICATES},{MINIMAL}", {"on_conflict": "perfil_id,chave_url"}
            )
        log.info("%d jobs stored", len(rows))

    def upsert_job(self, row: Row) -> int:
        """Stores one job (or updates the one with the same link) and returns its id."""
        r = self._post(
            "vagas",
            row,
            f"{MERGE_DUPLICATES},return=representation",
            {"on_conflict": "perfil_id,chave_url"},
        )
        job_id: int = r.json()[0]["id"]
        return job_id

    def update_job(self, job_id: int, values: Row) -> None:
        self._patch("vagas", {"id": f"eq.{job_id}"}, values)

    def archive_old(self, new_after_days: int, not_matching_after_days: int) -> None:
        """Archives the jobs still "Nova" after some days and deletes the "Não aderente" ones after others.

        Jobs the person is following (Candidatei, Entrevista, Proposta, Encerrada) are never touched."""
        today = datetime.now(UTC).date()
        new_limit = (today - timedelta(days=new_after_days)).isoformat()
        out_limit = (today - timedelta(days=not_matching_after_days)).isoformat()
        self._patch("vagas", {"status": "eq.Nova", "coletada_em": f"lt.{new_limit}"}, {"status": "Arquivada"})
        r = self.http.delete(
            f"{self.url}/vagas",
            params={"status": "eq.Não aderente", "coletada_em": f"lt.{out_limit}"},
            headers={"Prefer": MINIMAL},
            timeout=TIMEOUT,
        )
        r.raise_for_status()
        log.info(
            "archived the new jobs from before %s; deleted the ones out from before %s", new_limit, out_limit
        )

    # ---------------------------------------------------------------- jobs added by hand on the site
    def pending_requests(self) -> list[Row]:
        return self._read("job_requests", {"status": "eq.Pendente", "select": "*", "order": "created_at"})

    def finish_request(self, request_id: int, *, job_id: int | None = None, error: str = "") -> None:
        self._patch(
            "job_requests",
            {"id": f"eq.{request_id}"},
            {
                "status": "Erro" if error else "Processado",
                "error": error[:500],
                "job_id": job_id,
                "processed_at": datetime.now(UTC).isoformat(),
            },
        )

    # ---------------------------------------------------------------- career sites
    def career_pages(self) -> list[Row]:
        """Only the pages Claude reads, as in the config's paginas_carreira; the sources with an API are
        collected directly."""
        return self._read(
            "career_sites",
            {"active": "eq.true", "system": "eq.Página (Claude)", "select": "empresa:company,url"},
        )

    def sync_sites(self, sites: Sequence[Mapping[str, Any]]) -> None:
        """Writes the robot's base into the list of sites (built_in, no author). People's rows stay."""
        rows = [{**s, "built_in": True, "created_by": None} for s in sites]
        for batch in _batches(rows):
            self._post("career_sites", batch, f"{MERGE_DUPLICATES},{MINIMAL}", {"on_conflict": "url"})
        log.info("%d base sites synchronized", len(rows))

    def record_site_status(self, results: Sequence[Row]) -> None:
        """What each career site's last reading gave, on its row (matched by url)."""
        for r in results:
            self._patch(
                "career_sites",
                {"url": f"eq.{r['url']}"},
                {k: r[k] for k in ("last_checked_at", "last_found_count", "last_error")},
            )

    # ---------------------------------------------------------------- the run (app.modules.collection.daily)
    def record_run(
        self, profile_id: str, started_at: str, counts: tuple[int, int, int], summary: str
    ) -> None:
        """counts: new, ruled out and failed jobs."""
        new, ruled_out, failed = counts
        self._post(
            "robot_runs",
            {
                "profile_id": profile_id,
                "started_at": started_at,
                "finished_at": datetime.now(UTC).isoformat(),
                "new_jobs": new,
                "ruled_out": ruled_out,
                "failed": failed,
                "summary": summary,
            },
        )

    def collection_settings(self) -> list[Row]:
        return self._read("collection_settings", {"select": "key,value"})

    def source_history(self, since: datetime) -> list[Row]:
        """Rows of source_runs since `since`: one per source per run."""
        return self._read(
            "source_runs",
            {
                "run_started_at": f"gte.{since.isoformat()}",
                "select": "source,run_started_at,found,error,alert",
            },
        )

    def recent_sightings(self, since: datetime) -> dict[str, datetime]:
        """{chave_url: first_seen_at} of the jobs without a date first seen since `since` (no backlog)."""
        rows = self._read(
            "job_sightings",
            {
                "first_seen_at": f"gte.{since.isoformat()}",
                "backlog": "is.false",
                "select": "chave_url,first_seen_at",
            },
        )
        return {r["chave_url"]: datetime.fromisoformat(r["first_seen_at"]) for r in rows}

    def record_sightings(self, rows: Sequence[Row]) -> dict[str, bool]:
        """Records first sightings, keeping the existing ones: {chave_url: backlog} of the new rows."""
        new: dict[str, bool] = {}
        for batch in _batches(rows):
            r = self._post(
                "job_sightings",
                batch,
                f"{IGNORE_DUPLICATES},return=representation",
                {"on_conflict": "chave_url", "select": "chave_url,backlog"},
            )
            new.update({x["chave_url"]: x["backlog"] for x in r.json()})
        return new

    def record_source_runs(self, rows: Sequence[Row]) -> None:
        if rows:
            self._post("source_runs", rows)

    def record_sample_checks(self, rows: Sequence[Row]) -> None:
        if rows:
            self._post("sample_checks", rows)

    # ---------------------------------------------------------------- posts (app.modules.content.drafting)
    def post_settings(self) -> Row:
        return self._read("post_settings", {"select": "*"})[0]

    def post_rules(self) -> list[Row]:
        return self._read("post_rules", {"select": "*", "order": "position"})

    def carousel_rules(self) -> list[Row]:
        return self._read("carousel_rules", {"select": "*", "order": "position"})

    def has_post(self, profile_id: str, day: date) -> bool:
        found = {"perfil_id": f"eq.{profile_id}", "created_on": f"eq.{day.isoformat()}", "select": "id"}
        return bool(self._read("posts", found))

    def recent_matching_jobs(self, profile_id: str, since: date) -> list[Row]:
        """The profile's matching jobs collected since `since`, with their asked skills."""
        return self._read(
            "vagas",
            {
                "perfil_id": f"eq.{profile_id}",
                "aderente": "eq.true",
                "coletada_em": f"gte.{since.isoformat()}",
                "select": "id,url,atividades,requisitos,competencias_vaga",
            },
        )

    def recent_topics(self, profile_id: str, since: date) -> set[str]:
        rows = self._read(
            "posts",
            {
                "perfil_id": f"eq.{profile_id}",
                "created_on": f"gte.{since.isoformat()}",
                "select": "topic_key",
            },
        )
        return {r["topic_key"] for r in rows}

    # tip carousels (docs/carousel-engine.md): catalogue, allow-list, templates and rules, all read-only rows
    def doc_sources(self) -> list[Row]:
        return self._read("doc_sources", {"select": "*", "order": "technology"})

    def tips(self) -> list[Row]:
        return self._read("tips", {"select": "*", "order": "id"})

    def carousel_templates(self) -> list[Row]:
        return self._read("carousel_templates", {"select": "*", "order": "position"})

    def tip_rules(self) -> list[Row]:
        return self._read("tip_rules", {"select": "*", "order": "position"})

    def problem_phrases(self) -> list[Row]:
        return self._read("problem_phrases", {"select": "*", "order": "position"})

    def content_focus(self) -> list[Row]:
        return self._read("content_focus", {"select": "*", "order": "id"})

    def used_tips(self, profile_id: str) -> set[str]:
        rows = self._read(
            "posts", {"perfil_id": f"eq.{profile_id}", "tip_id": "not.is.null", "select": "tip_id"}
        )
        return {r["tip_id"] for r in rows}

    def insert_post(self, row: Row) -> None:
        self._post("posts", row)
