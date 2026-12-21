"""Tailored resume, "about me" text and PDF.

- stories: ``build_resume_from_stories``, the resume for one job from the stories of "Minha base" (ported
  from web/lib/resumeFromStories.ts in step 8). The robot's resume engine (src/vagas/engines/resume.py) moves
  here in step 10 (docs/plan.md)."""

from .routes import router
from .stories import build_resume_from_stories, complete, compose_story, cut, drop_empty, join_list

__all__ = [
    "build_resume_from_stories",
    "complete",
    "compose_story",
    "cut",
    "drop_empty",
    "join_list",
    "router",
]
