"""Enrichment: from a collected job to what the site shows for a profile. Only the robot runs it.

- ``triage``: a cheap look at many jobs at once, to rule out the ones clearly outside the profile.
- ``reading``: one job read by Claude (``enrich``: match, fields, "about me" and resume) or only the texts it
  writes better than the engines (``write_parts``)."""

from .reading import SCHEMA, EnrichedJob, enrich, short_description, write_parts
from .triage import triage_jobs

__all__ = ["SCHEMA", "EnrichedJob", "enrich", "short_description", "triage_jobs", "write_parts"]
