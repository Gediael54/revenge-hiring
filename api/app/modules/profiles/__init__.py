"""Profiles: the structured profile (normalization, skill terms, skills a job asks that the profile has, years
of experience) and ``ProfileView``, what the match decision reads. ``base`` is the profile as the site edits
it (ported from web/lib/perfil.ts); the raw-text organizer and the resume import follow in step 8
(docs/plan.md)."""

from .base import from_text, looks_like_role
from .interview import canonical, profile_state
from .organizer import JS_B, profile_terms, technologies_in
from .organizer import key as term_key
from .routes import router
from .store import load_dictionary, load_job, load_profile, load_translations
from .structured import (
    STORY_KEYS,
    ProfileData,
    achievement_text,
    atoms,
    clean,
    evidence_text,
    has_skill,
    is_usable,
    match_skills,
    most_recent,
    normalize,
    normalize_achievement,
    period_months,
    split_items,
    terms,
    text_of,
    years_of_experience,
)
from .translation import faithful, other_language, source_lines, translate
from .view import ProfileView

__all__ = [
    "JS_B",
    "STORY_KEYS",
    "ProfileData",
    "ProfileView",
    "achievement_text",
    "atoms",
    "canonical",
    "clean",
    "evidence_text",
    "faithful",
    "from_text",
    "has_skill",
    "is_usable",
    "load_dictionary",
    "load_job",
    "load_profile",
    "load_translations",
    "looks_like_role",
    "match_skills",
    "most_recent",
    "normalize",
    "normalize_achievement",
    "other_language",
    "period_months",
    "profile_state",
    "profile_terms",
    "router",
    "source_lines",
    "split_items",
    "technologies_in",
    "term_key",
    "terms",
    "text_of",
    "translate",
    "years_of_experience",
]
