"""The search profile: who is looking, what for and how to filter what the sources bring."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from functools import cached_property
from typing import Any

from app.modules.collection import JobFilter
from app.modules.profiles import ProfileData, ProfileView, from_text, is_usable, normalize, translate
from app.modules.resumes import base_language

# the preferences, as the table "perfis" stores them, and what an empty one is
PREFERENCES: dict[str, Any] = {
    "cargos": "",
    "nao_quero": "",
    "modalidades": [],
    "salario_minimo": 0,
    "beneficios_desejados": "",
    "cidades_aceitas": [],
    "grupos_afirmativos": [],
}


def words_pattern(words: Iterable[str | None]) -> str:
    """['python', 'back-end'] -> a pattern that finds each term as a whole word."""
    terms = [w.strip() for w in words if w and w.strip()]
    return "(" + "|".join(rf"(?<!\w){re.escape(t)}(?!\w)" for t in terms) + ")" if terms else ""


def profile_label(profile_id: str) -> str:
    """The start of the profile's id: enough to tell profiles apart, and it names nobody."""
    return profile_id[:8]


@dataclass
class SearchProfile:
    id: str
    name: str
    text: str
    preferences: Mapping[str, Any]
    job_filter: JobFilter
    search_terms: list[str] = field(default_factory=list)
    max_jobs: int = 30
    structured: dict[str, Any] | None = None  # perfis.perfil_estruturado; None for text-only profiles
    translations: dict[str, dict[str, str]] = field(default_factory=dict)  # {language: {line: translation}}

    @property
    def label(self) -> str:
        """How run logs and summaries call the profile: the repository is public, so never by the name."""
        return profile_label(self.id)

    @property
    def view(self) -> ProfileView:
        """What the match decision reads."""
        return ProfileView(self.preferences, self.structured, self.text, tuple(self.search_terms))

    @cached_property
    def base(self) -> ProfileData | None:
        """The facts the engines write from: the structured profile, or the one read from the profile's text
        by rules. None when neither has enough to write a resume. The match decision keeps reading
        `structured`."""
        for data in (self.structured, from_text(self.text)):
            if is_usable(data):
                return normalize(data)
        return None

    def base_in(self, language: str) -> ProfileData | None:
        """`base` in that language: as it is when it is written in it, else translated; None while a line of
        the profile has no translation."""
        if self.base is None or base_language(self.base) == language:
            return self.base
        return translate(self.base, self.translations.get(language, {}))

    @classmethod
    def from_row(cls, row: Mapping[str, Any], filter_cfg: Mapping[str, Any]) -> SearchProfile:
        """A row of the table "perfis". The profile's own words replace the default lists of the config."""
        cfg = dict(filter_cfg)
        for column, key in (("palavras_incluir", "incluir"), ("palavras_excluir", "excluir")):
            if row.get(column):
                cfg[key] = words_pattern(row[column])
        preferences = {k: row.get(k, empty) or empty for k, empty in PREFERENCES.items()}
        return cls(
            id=row["id"],
            name=row["nome"],
            text=row.get("perfil") or "",
            preferences=preferences,
            job_filter=JobFilter(cfg, preferences["modalidades"]),
            search_terms=list(row.get("termos_busca") or []),
            max_jobs=int(row.get("max_vagas_dia", 30)),
            structured=row.get("perfil_estruturado") or None,
        )

    @classmethod
    def from_config(
        cls, text: str, cfg: Mapping[str, Any], structured: dict[str, Any] | None = None
    ) -> SearchProfile:
        """The profile of a file, with the preferences of the config (a run that writes nothing)."""
        preferences = cfg.get("preferencias", {})
        return cls(
            id="local",
            name="local",
            text=text,
            preferences=preferences,
            job_filter=JobFilter(cfg["filtro"], preferences.get("modalidades")),
            max_jobs=cfg.get("max_vagas_por_execucao", 60),
            structured=structured,
        )
