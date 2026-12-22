"""Tailored resume, "about me" text and PDF.

- stories: ``build_resume_from_stories``, the resume for one job from the person's profile ("Minha base"). The
  site and the robot use this one engine.
- coverage: the choice of its lines and skill groups (greedy weighted coverage of what the job asks)."""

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
