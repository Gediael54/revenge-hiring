"""Tailored resume, "about me" text and PDF.

- stories: ``build_resume_from_stories``, the resume for one job from the person's profile ("Minha base"). The
  site and the robot use this one engine.
- about: ``write_about_me``, the "Sobre Mim" text for one job, from the same lines.
- coverage: the choice of its lines and skill groups (greedy weighted coverage of what the job asks)."""

from .about import base_language, write_about_me
from .routes import router
from .stories import build_resume_from_stories, complete, compose_story, cut, drop_empty, join_list

__all__ = [
    "base_language",
    "build_resume_from_stories",
    "complete",
    "compose_story",
    "cut",
    "drop_empty",
    "join_list",
    "router",
    "write_about_me",
]
