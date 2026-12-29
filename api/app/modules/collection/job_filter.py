"""The quick filter of a profile, before anything reads the job: title, place and work mode."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime, timedelta
from typing import Any

from app.modules.jobs import work_mode_of

from .sources.job_ad import JobAd

# sources that only bring jobs in Brazil ("Portal X" asks for Brazil only); in the others the place must match
BRAZIL_ONLY = ("LinkedIn", "Gupy", "Solides", "InHire", "Portal ")


class JobFilter:
    """``cfg``: the patterns {incluir, excluir, localizacao_ok, dias_max}, of the profile or the config."""

    def __init__(self, cfg: Mapping[str, Any], work_modes: Iterable[str] | None = None) -> None:
        self.work_modes = set(work_modes or [])
        self.include = re.compile(cfg["incluir"], re.IGNORECASE)
        self.exclude = re.compile(cfg["excluir"], re.IGNORECASE)
        self.places = re.compile(cfg["localizacao_ok"], re.IGNORECASE)
        self.max_days: int = cfg.get("dias_max", 7)

    def title_ok(self, job: JobAd) -> bool:
        return bool(self.include.search(job.title)) and not self.exclude.search(job.title)

    def place_ok(self, job: JobAd) -> bool:
        if job.source.startswith(BRAZIL_ONLY) or job.extra.get("via_web"):
            return True
        return bool(self.places.search(f"{job.location} {job.work_mode}"))

    def is_recent(self, job: JobAd) -> bool:
        if not job.published_at:
            return True
        day = job.published_at if job.published_at.tzinfo else job.published_at.replace(tzinfo=UTC)
        return datetime.now(UTC) - day <= timedelta(days=self.max_days)

    def work_mode_ok(self, job: JobAd) -> bool:
        """Refuses only a work mode the source informs; without it, whoever reads the job decides."""
        mode = work_mode_of(job.work_mode)
        return not self.work_modes or not mode or mode in self.work_modes

    def accepts(self, job: JobAd) -> bool:
        """Title, place and work mode; how recent the job is, the caller checks (collection window)."""
        return self.title_ok(job) and self.place_ok(job) and self.work_mode_ok(job)
