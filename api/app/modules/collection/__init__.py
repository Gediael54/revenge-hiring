"""Job sources (LinkedIn, Gupy, ATS boards) and the daily collection run.

``router``: the career sites people add. ``JobAd``: a job as it came from the source. ``JobFilter``: the
profile's quick filter. The rest is the robot's, which imports it from the submodules (they need the
``collection`` extra): ``sources`` (the readers), ``search_terms``, ``daily`` (window, alerts, sample check),
``base_sites`` and ``health``."""

from .job_filter import JobFilter
from .routes import router
from .sources.job_ad import DIRECT, PLATFORM, JobAd

__all__ = ["DIRECT", "PLATFORM", "JobAd", "JobFilter", "router"]
