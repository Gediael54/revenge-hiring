"""The "Meu perfil" form: what the site posts, as typed, read into the profile's columns. Every limit and
message of the form is here; the site only passes the fields and shows the answer."""

from __future__ import annotations

import json
import re
from typing import Any

from pydantic import BaseModel

from .base import Profile, normalize, to_text

WORK_MODES = ("Remoto", "Híbrido", "Presencial")  # the values profiles.work_modes accepts (a database check)
MAX_NAME = 80
MAX_SECTIONS = 200_000  # characters of the sections' JSON
MAX_SALARY = 1_000_000
MAX_JOBS_PER_DAY = 200
UNREADABLE = "Não foi possível ler o Meu Perfil. Recarregue a página e tente de novo."


class FormError(ValueError):
    """What is wrong with the form, as the person reads it."""


class ProfileForm(BaseModel):
    """The form as posted. ``sections`` is the JSON of the "Meu Perfil" editor; lists are typed one item per
    line or separated by commas."""

    name: str = ""
    active: bool = False
    roles: str = ""
    unwanted: str = ""
    work_modes: list[str] = []
    cities: str = ""
    affirmative_groups: list[str] = []
    min_salary: str = ""
    benefits: str = ""
    search_terms: str = ""
    include_words: str = ""
    exclude_words: str = ""
    max_jobs_per_day: str = ""
    sections: str = ""


def _items(text: str) -> list[str]:
    """ "python, go\\njava" -> ["python", "go", "java"], without repeats."""
    return list(dict.fromkeys(item for part in re.split(r"[\n,]", text) if (item := part.strip())))


def _number(text: str, maximum: int) -> int:
    """The number the text starts with, from 0 to ``maximum``; 0 when there is none."""
    found = re.match(r"\s*([+-]?[0-9]+)", text)
    return min(maximum, max(0, int(found.group(1)))) if found else 0


def read_sections(text: str) -> Profile:
    if len(text) > MAX_SECTIONS:
        raise FormError("O Meu Perfil ficou grande demais. Resuma alguns textos e salve de novo.")
    try:
        sections = json.loads(text)
    except ValueError as e:
        raise FormError(UNREADABLE) from e
    if not isinstance(sections, dict):
        raise FormError(UNREADABLE)
    return normalize(sections)


def read_form(form: ProfileForm) -> dict[str, Any]:
    """The columns of ``profiles`` to save. The text the robot reads is written from the sections, so the two
    never disagree."""
    name = form.name.strip()
    if not name or len(name) > MAX_NAME:
        raise FormError(f"Dê um nome ao perfil (até {MAX_NAME} caracteres).")
    modes = [m for m in form.work_modes if m in WORK_MODES]
    if not modes:
        raise FormError("Escolha pelo menos uma modalidade.")
    sections = read_sections(form.sections)
    return {
        "name": name,
        "active": form.active,
        "text": to_text(sections),
        "structured": sections,
        "roles": form.roles,
        "unwanted": form.unwanted,
        "work_modes": modes,
        "accepted_cities": _items(form.cities),
        "affirmative_groups": list(dict.fromkeys(g for g in form.affirmative_groups if g)),
        "min_salary": _number(form.min_salary, MAX_SALARY),
        "desired_benefits": form.benefits,
        "search_terms": _items(form.search_terms),
        "include_words": _items(form.include_words),
        "exclude_words": _items(form.exclude_words),
        "max_jobs_per_day": _number(form.max_jobs_per_day, MAX_JOBS_PER_DAY),
    }
