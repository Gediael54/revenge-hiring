"""What the robot's tests use in place of the network, the database and Claude."""

import json
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import requests

from app.modules.collection import DIRECT, JobAd
from app.modules.enrichment import SearchProfile
from app.modules.jobs import LABEL_TABLES
from app.modules.matching import EligibilityRules
from app.modules.rules import Catalog, TrackRules, active_catalog
from app.robot.store import KnownKeys, RobotStore
from tests.enrichment_samples import track_rules
from tests.listing_seed import seeded_listing_rows

Row = dict[str, Any]

URL = "https://proj.supabase.co"
REST = URL + "/rest/v1"
CATALOG = active_catalog()
CATALOG_ROWS = Path(__file__).parent / "fixtures" / "catalog_rows.json"
FILTER = {
    "incluir": "(dados|engenheiro)",
    "excluir": "(est[aá]gio)",
    "localizacao_ok": "(brasil|brazil)",
    "dias_max": 7,
}


class Answer:
    """The part of requests.Response the store uses."""

    def __init__(self, data: object = None, status_code: int = 200) -> None:
        self._data = data
        self.status_code = status_code

    def json(self) -> object:
        return self._data

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")


class FakeSession(requests.Session):
    """Notes every call; answers with ``answers``, in order, and then with empty lists."""

    def __init__(self, *answers: Answer) -> None:
        super().__init__()
        self.answers = list(answers)
        self.calls: list[Row] = []

    def request(self, method: str | bytes, url: str | bytes, **options: Any) -> Any:  # type: ignore[override]  # noqa: ANN401
        used = {k: v for k, v in options.items() if v is not None and k != "allow_redirects"}
        self.calls.append({"method": method, "url": url, **used})
        return self.answers.pop(0) if self.answers else Answer([])


def stored(*answers: Answer) -> tuple[RobotStore, FakeSession]:
    """A real store over a fake session."""
    session = FakeSession(*answers)
    return RobotStore(URL + "/", "secret-key", session=session), session


def label_rules() -> dict[str, list[Row]]:
    """The rule tables of the job labels: the seeded catalog and list rules, and small track rules."""
    tables: dict[str, list[Row]] = {
        **json.loads(CATALOG_ROWS.read_text(encoding="utf-8")),
        **seeded_listing_rows(),
        "tracks": [{"id": "other", "label": "Other", "catalog_area": None, "is_fallback": True}],
        "track_settings": [
            {"key": "tech_role_pattern", "value": "developer"},
            {"key": "related_penalty", "value": "15"},
        ],
    }
    return {t: tables.get(t, []) for t in LABEL_TABLES}


class FakeStore(RobotStore):
    """The database in memory: what the run reads, and a note of what it writes."""

    def __init__(
        self,
        requests: Sequence[Row] = (),
        profiles: Sequence[Row] = (),
        known: dict[str, KnownKeys] | None = None,
        pages: Sequence[Row] = (),
    ) -> None:
        self.requests, self.profiles, self.pages = list(requests), list(profiles), list(pages)
        self.known = known or {}
        self.catalog_reads = 0
        self.finished: list[tuple[int, int | None, str]] = []
        self.upserted: list[Row] = []
        self.batches: list[list[Row]] = []
        self.runs: list[tuple[str, tuple[int, int, int], str]] = []
        self.synced: list[Any] = []
        self.archived: list[tuple[int, int]] = []
        self.versions: dict[int, str | None] = {}
        self.label_batches: list[list[Row]] = []
        self.history: list[Row] = []
        self.settings: list[Row] = []
        self.sightings: list[Row] = []
        self.source_runs: list[Row] = []
        self.sample_checks: list[Row] = []
        self.site_status: list[list[Row]] = []
        self.translations: dict[str, dict[str, dict[str, str]]] = {}
        self.saved_translations: list[Row] = []
        self.broken: set[str] = set()  # the calls that fail

    def _check(self, name: str) -> None:
        if name in self.broken:
            raise RuntimeError(f"{name}: database down")

    def pending_requests(self) -> list[Row]:
        return self.requests

    def finish_request(self, request_id: int, *, job_id: int | None = None, error: str = "") -> None:
        self.finished.append((request_id, job_id, error))

    def upsert_job(self, row: Row) -> int:
        self.upserted.append(row)
        return 100 + len(self.upserted)

    def active_profiles(self) -> list[Row]:
        return self.profiles

    def profile_translations(self) -> dict[str, dict[str, dict[str, str]]]:
        return self.translations

    def save_profile_translations(self, rows: Sequence[Row]) -> None:
        self.saved_translations += rows

    def track_rules(self) -> TrackRules:
        return track_rules()

    def eligibility(self) -> EligibilityRules:
        return EligibilityRules()

    def catalog(self) -> Catalog:
        self.catalog_reads += 1
        return CATALOG

    def known_keys(self, profile_id: str) -> KnownKeys:
        return self.known.get(profile_id, (set(), set()))

    def career_pages(self) -> list[Row]:
        return self.pages

    def sync_sites(self, sites: Any) -> None:  # noqa: ANN401
        self._check("sync_sites")
        self.synced.append(sites)

    def insert_jobs(self, rows: Sequence[Row]) -> None:
        self.batches.append(list(rows))

    def record_run(
        self, profile_id: str, _started_at: str, counts: tuple[int, int, int], summary: str
    ) -> None:
        self.runs.append((profile_id, counts, summary))

    def archive_old(self, new_after_days: int, not_matching_after_days: int) -> None:
        self._check("archive_old")
        self.archived.append((new_after_days, not_matching_after_days))

    def label_rules(self) -> dict[str, list[Row]]:
        self._check("label_rules")
        return label_rules()

    def label_versions(self) -> dict[int, str | None]:
        return self.versions

    def jobs_to_label(self, ids: Sequence[int]) -> list[Row]:
        return [{"id": i, "titulo": "Data Engineer", "requisitos": "Python"} for i in ids]

    def save_job_labels(self, rows: Sequence[Row]) -> None:
        self.label_batches.append(list(rows))

    def collection_settings(self) -> list[Row]:
        return self.settings

    def source_history(self, since: datetime) -> list[Row]:
        assert since.tzinfo is not None
        return self.history

    def recent_sightings(self, _since: datetime) -> dict[str, datetime]:
        return {}

    def record_sightings(self, rows: Sequence[Row]) -> dict[str, bool]:
        self.sightings = list(rows)
        return {r["chave_url"]: r["backlog"] for r in rows}

    def record_source_runs(self, rows: Sequence[Row]) -> None:
        self._check("record_source_runs")
        self.source_runs = list(rows)

    def record_sample_checks(self, rows: Sequence[Row]) -> None:
        self.sample_checks = list(rows)

    def record_site_status(self, results: Sequence[Row]) -> None:
        self.site_status.append(list(results))


def request(request_id: int, profile_id: str = "p1", **values: object) -> Row:
    """A job added by hand on the site (table pedidos)."""
    base = {
        "id": request_id,
        "perfil_id": profile_id,
        "titulo": "Engenheiro de Dados",
        "empresa": "Acme",
        "url": "",
        "descricao": "Vaga boa",
        "observacoes": None,
    }
    return {**base, **values}


def profile(profile_id: str = "p1", name: str = "Ana", max_jobs: int = 30, **row: object) -> SearchProfile:
    base = {
        "id": profile_id,
        "nome": name,
        "perfil": f"perfil de {name}",
        "max_vagas_dia": max_jobs,
        "cargos": "Eng. de Dados",
    }
    return SearchProfile.from_row({**base, **row}, FILTER)


def ad(  # noqa: PLR0913 - a job as a source gives it
    title: str = "Engenheiro de Dados",
    *,
    company: str = "Acme",
    url: str | None = None,
    days: int | None = 1,
    source: str = "Greenhouse (Acme)",
    source_type: str = DIRECT,
    description: str = "",
    **extra: object,
) -> JobAd:
    """A job published `days` ago (None: no date)."""
    return JobAd(
        source,
        source_type,
        title,
        company,
        url if url is not None else f"https://acme.example/{company}/{title}/{days}".replace(" ", "-"),
        location="Brazil",
        description=description,
        published_at=None if days is None else datetime.now(UTC) - timedelta(days=days),
        extra=dict(extra),
    )


def fields(match: bool = True, is_open: bool = True, **values: object) -> Row:
    """What Claude answers about a job (enrichment.SCHEMA)."""
    base: Row = {
        "aderente": match,
        "vaga_aberta": is_open,
        "motivo": "combina" if match else "é de vendas",
        "idioma": "pt",
        "frente": "Engenharia de Dados",
        "salario": "Não informado",
        "plano_saude": "Sim",
        "contrato": "CLT",
        "titulo": "",
        "empresa": "",
        "tipo": "Remoto",
        "localizacao": "Recife",
        "senioridade": "Pleno",
        "atividades": "pipelines",
        "requisitos": "SQL",
        "beneficios": "VR",
        "sobre_mim": "Sou engenheira.",
        "curriculo": {"nome": "Ana"},
    }
    return {**base, **values}
