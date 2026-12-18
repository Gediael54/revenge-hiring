"""A job as the engines read it: what the source gave, before any decision."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

# How each source writes the work mode -> the value shown on screen (Portuguese: data of the "vagas" table)
_WORK_MODES = (
    (re.compile(r"remot|remote|home ?office|teletrabalho", re.I), "Remoto"),
    (re.compile(r"h[ií]brid|hybrid", re.I), "Híbrido"),
    (re.compile(r"presencial|on-?site|in-?office", re.I), "Presencial"),
)


def work_mode_of(text: str) -> str:
    """'Remote (Brazil)' -> 'Remoto'; '' when the text names no work mode."""
    return next((name for pattern, name in _WORK_MODES if pattern.search(text or "")), "")


@dataclass(frozen=True)
class JobPosting:
    """title, company and description as published; location and work_mode as the source states them;
    extra: fields some sources give apart (keys in Portuguese, as the sources store them: remuneracao,
    beneficios, contrato, senioridade, prazo, criterios, skills)."""

    title: str
    company: str = ""
    description: str = ""
    location: str = ""
    work_mode: str = ""
    extra: Mapping[str, Any] = field(default_factory=dict)
