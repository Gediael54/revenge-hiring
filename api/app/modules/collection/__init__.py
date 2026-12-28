"""Job sources (LinkedIn, Gupy, ATS boards) and the daily collection run.

``router``: the career sites people add. The rest is the robot's, which imports it from the submodules (they
need the ``collection`` extra): ``sources`` (the readers), ``job_filter``, ``daily`` (window, alerts, sample
check), ``base_sites`` and ``health``."""

from .routes import router

__all__ = ["router"]
