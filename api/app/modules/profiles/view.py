"""What the match decision reads from a profile."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ProfileView:
    """preferences: the stored preferences (keys in Portuguese, as the "perfis" table stores them: cargos,
    nao_quero, modalidades, salario_minimo); structured: perfis.perfil_estruturado, None for a text-only
    profile; text: the free text; search_terms: the profile's search terms."""

    preferences: Mapping[str, Any] = field(default_factory=dict)
    structured: Mapping[str, Any] | None = None
    text: str = ""
    search_terms: Sequence[str] = ()
