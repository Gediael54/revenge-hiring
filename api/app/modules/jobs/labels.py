"""Every label of a job (track, technologies, level, work mode, salary band, contract, benefits, company,
platform), computed from the rule tables. The robot stores them in ``job_labels`` after each run, with the
``version`` of the rules that wrote them; the API uses a stored row only while its version is the current one
and computes the labels itself otherwise."""

from __future__ import annotations

import hashlib
import json
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from app.modules.profiles import technologies_in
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

from .listing import LISTING_TABLES, ListingRules
from .sentence import SEARCH_WORDS, search_words

Tables = Mapping[str, Sequence[Mapping[str, Any]]]

TRACK_TABLES = ("tracks", "track_rules", "track_neighbors", "track_promotions", "track_settings")
LABEL_TABLES = (*CATALOG_TABLES, *TRACK_TABLES, *LISTING_TABLES)
# what a job's labels are read from (supabase: the trigger vagas_labels_outdated watches the same columns)
LABEL_COLUMNS = (
    "titulo",
    "requisitos",
    "senioridade",
    "tipo",
    "salario",
    "contrato",
    "beneficios",
    "plano_saude",
    "empresa",
    "origem",
)
CODE_VERSION = 1  # raise it when a change in the code (not in the tables) changes some label
RULES_TTL_SECONDS = 300


def rules_version(tables: Tables) -> str:
    """The same for the same rule rows, whatever the order the database answered them in."""
    rows = {t: sorted(json.dumps(dict(r), sort_keys=True) for r in tables[t]) for t in LABEL_TABLES}
    return hashlib.sha256(json.dumps([CODE_VERSION, rows], sort_keys=True).encode()).hexdigest()[:16]


class Labeler:
    """The rule tables, and what they say about each job."""

    def __init__(self, tables: Tables) -> None:
        self.version = rules_version(tables)
        self.catalog = Catalog.from_rows({t: tables[t] for t in CATALOG_TABLES})
        install(self.catalog)  # the catalog's vocabulary, which job_track's term keys use
        self.dictionary = TechDictionary.from_rows({t: tables[t] for t in DICTIONARY_TABLES})
        self.tracks = TrackRules.from_rows(*(tables[t] for t in TRACK_TABLES))
        self.listing = ListingRules.from_rows({t: tables[t] for t in LISTING_TABLES})
        self.search_words = search_words(tables.get(SEARCH_WORDS, ()))  # not part of any label
        self.track_options = track_options(tables["tracks"], tables["track_rules"])
        self.benefit_names = {b["key"]: b["label"] for b in self.listing.benefit_labels()}

    def labels(self, job: Mapping[str, Any]) -> dict[str, Any]:
        title, requirements = job.get("titulo") or "", job.get("requisitos") or ""
        benefits = self.listing.benefits(job.get("beneficios"), job.get("plano_saude"))
        return {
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

    def is_current(self, stored: Mapping[str, Any] | None) -> bool:
        """Whether a row of job_labels (or none) was written by these rules."""
        return stored is not None and stored["version"] == self.version


class LabelerCache:
    """The labeler kept between requests: the rules are the same for every account and change rarely, so the
    tables are read again only after ``ttl`` seconds."""

    def __init__(self, ttl: float = RULES_TTL_SECONDS, clock: Callable[[], float] = time.monotonic) -> None:
        self._ttl = ttl
        self._clock = clock
        self._lock = threading.Lock()
        self._labeler: Labeler | None = None
        self._read_at = 0.0

    def get(self, read: Callable[[], Tables]) -> Labeler:
        with self._lock:
            if self._labeler is None or self._clock() - self._read_at >= self._ttl:
                self._labeler = Labeler(read())
                self._read_at = self._clock()
            return self._labeler


_CACHE = LabelerCache()


def get_labeler_cache() -> LabelerCache:
    """FastAPI dependency: the process's cache (tests override it)."""
    return _CACHE
