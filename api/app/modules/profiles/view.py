"""What the match decision reads from a profile."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ProfileView:
    """preferences: the stored preferences, named as the columns of the table "profiles" (roles, unwanted,
    work_modes, min_salary...); structured: profiles.structured, None for a text-only profile; text: the free
    text; search_terms: the profile's search terms."""

    preferences: Mapping[str, Any] = field(default_factory=dict)
    structured: Mapping[str, Any] | None = None
    text: str = ""
    search_terms: Sequence[str] = ()
