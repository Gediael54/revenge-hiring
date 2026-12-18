"""Rules: what the engines know about tracks, technologies and areas, and the text helpers they match with.

Public interface (other modules import only from here):

- text: ``plain``, ``key``, ``skill_key``, ``strip_version``, ``forms``, ``Doc``, ``find_terms``,
  ``sentences``, ``clean_item``, ``cut``, ``join_list``, ``SYNONYMS``, ``IMPLIES``;
- catalog: ``Catalog`` (areas -> vocabulary, title areas, track keywords), ``normalize_title`` and the area
  labels;
- tracks: ``TrackRules`` (built from the rows of the track tables) and the functions that place a job or a
  profile in tracks: ``title_track``, ``job_track``, ``job_tracks``, ``profile_tracks``, ``serves``, ``near``.

Nothing here reads files or the database: the caller loads the rows and passes them in.
"""

from .catalog import (
    AI,
    AREA_LABEL,
    BACKEND,
    DATA,
    MIXED,
    TRACK_LABEL,
    TRACK_OF_AREA,
    Catalog,
    normalize_title,
)
from .text import (
    IMPLIES,
    SYNONYMS,
    Doc,
    clean_item,
    cut,
    find_terms,
    forms,
    join_list,
    key,
    plain,
    sentences,
    skill_key,
    strip_version,
)
from .tracks import (
    Promotion,
    Row,
    Rule,
    TrackRules,
    job_track,
    job_tracks,
    near,
    profile_tracks,
    serves,
    title_track,
)

__all__ = [
    "AI",
    "AREA_LABEL",
    "BACKEND",
    "DATA",
    "IMPLIES",
    "MIXED",
    "SYNONYMS",
    "TRACK_LABEL",
    "TRACK_OF_AREA",
    "Catalog",
    "Doc",
    "Promotion",
    "Row",
    "Rule",
    "TrackRules",
    "clean_item",
    "cut",
    "find_terms",
    "forms",
    "job_track",
    "job_tracks",
    "join_list",
    "key",
    "near",
    "normalize_title",
    "plain",
    "profile_tracks",
    "sentences",
    "serves",
    "skill_key",
    "strip_version",
    "title_track",
]
