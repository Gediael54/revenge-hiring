"""Enrichment: from a collected job to what the site shows for a profile. Only the robot runs it.

- ``search_profile``: ``SearchProfile``, who is looking and what for.
- ``triage``: a cheap look at many jobs at once, to rule out the ones clearly outside the profile.
- ``reading``: one job read by Claude (``enrich``: match, fields, "about me" and resume) or only the texts it
  writes better than the engines (``write_parts``).
- ``engines``: the same result by rules, with no LLM (``enrich_without_ai``).
- ``translations``: the profile's lines in the other language, so the engines write in both.
- ``compare`` and ``redecide``: the engines over the jobs already stored (scripts/)."""

from .reading import SCHEMA, EnrichedJob, enrich, short_description, write_parts
from .search_profile import SearchProfile, profile_label
from .triage import triage_jobs

__all__ = [
    "SCHEMA",
    "EnrichedJob",
    "SearchProfile",
    "enrich",
    "profile_label",
    "short_description",
    "triage_jobs",
    "write_parts",
]
