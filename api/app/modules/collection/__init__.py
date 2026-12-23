"""Job sources (LinkedIn, Gupy, ATS boards) and the daily collection run.

Here so far: the career sites people add (``router``). The collectors move in at step 10 of docs/plan.md."""

from .routes import router

__all__ = ["router"]
