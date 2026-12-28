"""Rules: what the engines know about tracks, technologies and areas, and the text helpers they match with.

Public interface (other modules import only from here):

- catalog: ``Catalog.from_rows`` (the rows of ``CATALOG_TABLES``: areas, titles, keywords, search terms, track
groups and the technology ``Vocabulary``), ``install`` / ``active_catalog`` (the catalog of this process),
``normalize_title``; - dictionary: ``TechDictionary.from_rows`` (every technology with its forms and area:
what raw text about one's work is read with); - text: ``plain``, ``key``, ``skill_key``, ``strip_version``,
``forms``, ``Doc``, ``find_terms``, ``sentences``, ``clean_item``, ``cut``, ``join_list``; ``key``, ``forms``
and ``Doc`` use the installed vocabulary (``vocabulary()``); - tracks: ``TrackRules`` (built from the rows of
the track tables) and the functions that place a job or a profile in tracks: ``title_track``, ``job_track``,
``job_tracks``, ``profile_tracks``, ``serves``, ``near``.

- editing: ``router`` and ``catalog_router``, the endpoints administrators edit the track rules and the
catalog with.

Only the endpoints read the database: everywhere else the caller loads the rows and passes them in."""

from .catalog import CATALOG_TABLES, Area, Catalog, TrackGroup, active_catalog, install, normalize_title
from .catalog_routes import router as catalog_router
from .dictionary import DICTIONARY_TABLES, TechDictionary, Term
from .routes import router
from .text import (
    Doc,
    Vocabulary,
    VocabularyNotInstalledError,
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
    vocabulary,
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
    track_options,
)

__all__ = [
    "CATALOG_TABLES",
    "DICTIONARY_TABLES",
    "Area",
    "Catalog",
    "Doc",
    "Promotion",
    "Row",
    "Rule",
    "TechDictionary",
    "Term",
    "TrackGroup",
    "TrackRules",
    "Vocabulary",
    "VocabularyNotInstalledError",
    "active_catalog",
    "catalog_router",
    "clean_item",
    "cut",
    "find_terms",
    "forms",
    "install",
    "job_track",
    "job_tracks",
    "join_list",
    "key",
    "near",
    "normalize_title",
    "plain",
    "profile_tracks",
    "router",
    "sentences",
    "serves",
    "skill_key",
    "strip_version",
    "title_track",
    "track_options",
    "vocabulary",
]
