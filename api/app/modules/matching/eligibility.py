"""Who may apply, as the job states it: the groups an affirmative job is reserved for and the place of
on-site or hybrid work. Data, not code: the tables affirmative_groups (one pattern per group) and
match_settings (supabase/migrations/20261221110000_city_and_affirmative_rules.sql), read once per run like
the track rules. Every pattern runs on the plain text (lowercase, accent-free)."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from app.modules.rules import plain

# match_settings keys
PREFERENCE_PATTERN = "affirmative_preference_pattern"
PLACELESS_PATTERN = "placeless_location_pattern"
NEVER = re.compile(r"(?!x)x")


@dataclass(frozen=True)
class AffirmativeGroup:
    id: str
    label: str
    pattern: re.Pattern[str]


@dataclass(frozen=True)
class EligibilityRules:
    """groups: in the table's order; preference: a title that only prefers a group ("preferencialmente para
    mulheres", "prioritária para PcD") reserves nothing; placeless: a location that names no place ("Brasil",
    "Remoto"), where the city rule does not apply."""

    groups: tuple[AffirmativeGroup, ...] = ()
    preference: re.Pattern[str] = NEVER
    placeless: re.Pattern[str] = NEVER

    @classmethod
    def from_rows(
        cls, groups: Sequence[Mapping[str, Any]], settings: Sequence[Mapping[str, Any]]
    ) -> EligibilityRules:
        """From the rows of affirmative_groups and match_settings."""
        values = {str(r["key"]): str(r["value"]) for r in settings}
        return cls(
            groups=tuple(
                AffirmativeGroup(str(r["id"]), str(r["label"]), re.compile(str(r["pattern"])))
                for r in sorted(groups, key=lambda r: int(r["position"]))
            ),
            preference=re.compile(values[PREFERENCE_PATTERN]) if PREFERENCE_PATTERN in values else NEVER,
            placeless=re.compile(values[PLACELESS_PATTERN]) if PLACELESS_PATTERN in values else NEVER,
        )

    def reserved_for(self, title: str) -> list[AffirmativeGroup]:
        """The groups the title reserves the job for; empty when it reserves it for nobody or only prefers
        one."""
        text = plain(title)
        if self.preference.search(text):
            return []
        return [g for g in self.groups if g.pattern.search(text)]

    def names_a_place(self, location: str) -> bool:
        return bool(plain(location)) and not self.placeless.fullmatch(plain(location))


def mentions_city(text: str, city: str) -> bool:
    """The city as a whole word of the text, accents and case ignored ("Sao Paulo" in "São Paulo/SP")."""
    name = plain(city)
    return bool(name) and re.search(rf"(?<![a-z0-9]){re.escape(name)}(?![a-z0-9])", plain(text)) is not None
