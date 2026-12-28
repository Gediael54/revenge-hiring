"""Editing the technologies and areas: a draft of the whole catalog, what is wrong with it, and what it would
change in the jobs. Pure: the endpoints (catalog_routes.py) load the rows and save the draft."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Any

from pydantic import BaseModel, Field

from .catalog import Catalog
from .editing import ID
from .text import Doc, Vocabulary, plain, trying
from .tracks import Row

EDITED_TABLES = (
    "catalog_areas",
    "catalog_area_titles",
    "catalog_area_keywords",
    "catalog_area_search_terms",
    "technology_synonyms",
    "technology_implications",
    "technology_case_sensitive",
)
MAX_LINE = 120
MIN_NAMES = 2  # a group of synonyms with a single name says nothing
NO_AREA = "nenhuma"


class CatalogArea(BaseModel):
    id: str
    label: str = Field(max_length=80)
    description: str = Field(default="", max_length=500)
    track_group: str
    resume_label_pt: str = Field(max_length=80)
    resume_label_en: str = Field(max_length=80)
    titles: list[str] = []
    keywords: list[str] = []
    search_terms: list[str] = []


class Implication(BaseModel):
    """Who knows ``skill`` also knows each of ``implied``."""

    skill: str
    implied: list[str]


class CatalogDraft(BaseModel):
    """The whole catalog as the screen edits it. ``synonyms``: names of the same technology, the main one
    first; ``case_sensitive``: names that only count written with the same capitals."""

    areas: list[CatalogArea]
    synonyms: list[list[str]]
    implications: list[Implication]
    case_sensitive: list[str]


class CatalogChange(BaseModel):
    """A job whose title would go to another area, or where technologies would be found or missed."""

    title: str
    company: str
    before: str
    after: str
    gained: list[str]
    lost: list[str]


def _listed(rows: Sequence[Row], area: str, column: str) -> list[str]:
    return [r[column] for r in sorted(rows, key=lambda r: r["position"]) if r["area_id"] == area]


def catalog_draft(tables: Mapping[str, Sequence[Row]]) -> CatalogDraft:
    """The stored catalog as a draft."""
    words = Vocabulary.from_rows(*(tables[t] for t in EDITED_TABLES[4:]))
    return CatalogDraft(
        areas=[
            CatalogArea(
                **{k: v for k, v in a.items() if k != "position"},
                titles=_listed(tables["catalog_area_titles"], a["id"], "title"),
                keywords=_listed(tables["catalog_area_keywords"], a["id"], "keyword"),
                search_terms=_listed(tables["catalog_area_search_terms"], a["id"], "term"),
            )
            for a in sorted(tables["catalog_areas"], key=lambda a: a["position"])
        ],
        synonyms=[list(group) for group in words.synonyms],
        implications=[Implication(skill=s, implied=sorted(i)) for s, i in sorted(words.implies.items())],
        case_sensitive=sorted(words.case_sensitive),
    )


def _lines(values: Iterable[str], write: Callable[[str], str] = str) -> list[str]:
    """Without blank lines, extra spaces and repeated ones (capitals and accents ignored)."""
    kept: dict[str, str] = {}
    for value in values:
        line = write(" ".join(value.split()))
        if line:
            kept.setdefault(plain(line), line)
    return list(kept.values())


def cleaned(draft: CatalogDraft) -> CatalogDraft:
    """The draft as it is stored: tidy lines, and the technology names as the engines compare them (lowercase,
    no accents, the main name of each group in the implications)."""
    synonyms = [names for group in draft.synonyms if (names := _lines(group, plain))]
    words = Vocabulary(synonyms=tuple(tuple(names) for names in synonyms))
    implied: dict[str, list[str]] = {}
    for i in draft.implications:
        implied.setdefault(words.key(i.skill), []).extend(i.implied)
    return CatalogDraft(
        areas=[
            a.model_copy(
                update={
                    **{
                        k: " ".join(getattr(a, k).split())
                        for k in ("label", "description", "resume_label_pt", "resume_label_en")
                    },
                    **{k: _lines(getattr(a, k)) for k in ("titles", "keywords", "search_terms")},
                }
            )
            for a in draft.areas
        ],
        synonyms=synonyms,
        implications=[
            Implication(skill=skill, implied=_lines(names, words.key)) for skill, names in implied.items()
        ],
        case_sensitive=_lines(draft.case_sensitive, plain),
    )


def catalog_rows(draft: CatalogDraft) -> dict[str, list[dict[str, Any]]]:
    """A cleaned draft as the rows of EDITED_TABLES."""

    def listed(field: str, column: str) -> list[dict[str, Any]]:
        return [
            {"area_id": a.id, "position": n, column: line}
            for a in draft.areas
            for n, line in enumerate(getattr(a, field), 1)
        ]

    return {
        "catalog_areas": [
            {"position": n, **a.model_dump(exclude={"titles", "keywords", "search_terms"})}
            for n, a in enumerate(draft.areas, 1)
        ],
        "catalog_area_titles": listed("titles", "title"),
        "catalog_area_keywords": listed("keywords", "keyword"),
        "catalog_area_search_terms": listed("search_terms", "term"),
        "technology_synonyms": [
            {"canonical": names[0], "position": n, "form": form}
            for names in draft.synonyms
            for n, form in enumerate(names, 1)
        ],
        "technology_implications": [
            {"skill": i.skill, "implied": name} for i in draft.implications for name in i.implied
        ],
        "technology_case_sensitive": [{"term": term} for term in draft.case_sensitive],
    }


def _repeated(values: Sequence[str]) -> str | None:
    return next((v for n, v in enumerate(values) if v in values[:n]), None)


def _area_problem(draft: CatalogDraft, stored: Mapping[str, Sequence[Row]]) -> str | None:
    ids = [a.id for a in draft.areas]
    groups = {g["name"] for g in stored["catalog_track_groups"]}
    labels = {a["id"]: a["label"] for a in stored["catalog_areas"]}
    # the area is what places a vague title in the track (tracks.catalog_area)
    orphan = next((t for t in stored["tracks"] if t["catalog_area"] in labels.keys() - set(ids)), None)
    checks = (
        (not ids, "O catálogo precisa de pelo menos uma área."),
        (
            not all(a.label and a.resume_label_pt and a.resume_label_en for a in draft.areas),
            "Toda área precisa de um nome e do nome no currículo, em português e em inglês.",
        ),
        (
            bool(_repeated([a.label.casefold() for a in draft.areas]) or _repeated(ids)),
            "Há duas áreas com o mesmo nome.",
        ),
        (not all(ID.fullmatch(i) for i in ids), "Há uma área com código inválido."),
        (any(a.track_group not in groups for a in draft.areas), "Há uma área em um grupo que não existe."),
    )
    wrong = next((message for failed, message in checks if failed), None)
    if wrong is None and orphan:
        return (
            f'A área "{labels[orphan["catalog_area"]]}" não pode ser removida: '
            f'"{orphan["label"]}", das regras das áreas, depende dela.'
        )
    return wrong


def _technology_problem(draft: CatalogDraft) -> str | None:
    alone = next((names[0] for names in draft.synonyms if len(names) < MIN_NAMES), None)
    if alone:
        return f'"{alone}" está sem outro nome na lista de nomes iguais.'
    twice = _repeated([form for names in draft.synonyms for form in names])
    if twice:
        return f'"{twice}" está em duas linhas de nomes iguais.'
    for i in draft.implications:
        if not i.skill or not i.implied:
            return f'Falta um dos lados em "{i.skill or ", ".join(i.implied)}", na lista do que também conta.'
        if i.skill in i.implied:
            return f'"{i.skill}" conta como ela mesma na lista do que também conta.'
    return None


def catalog_problem(draft: CatalogDraft, stored: Mapping[str, Sequence[Row]]) -> str | None:
    """The first thing wrong with a cleaned draft, in words for the person; None when it can be saved."""
    lines = [
        *(line for a in draft.areas for line in (*a.titles, *a.keywords, *a.search_terms)),
        *(form for names in draft.synonyms for form in names),
        *(name for i in draft.implications for name in (i.skill, *i.implied)),
        *draft.case_sensitive,
    ]
    long = next((line for line in lines if len(line) > MAX_LINE), None)
    if long:
        return f'"{long[:40]}…" é longo demais (até {MAX_LINE} letras por linha).'
    return _area_problem(draft, stored) or _technology_problem(draft)


Known = dict[str, tuple[str, frozenset[str], frozenset[str]]]


def _known(catalog: Catalog) -> Known:
    """{key: (name, its forms, the ones that need the same capitals)} of every technology."""
    words = catalog.vocabulary
    out: Known = {}
    for term in catalog.dictionary.terms:
        k = words.key(term.name)
        forms = frozenset(words.forms(k))
        out[k] = (term.name, forms, forms & words.case_sensitive)
    return out


def _found(doc: Doc, terms: Mapping[str, str], catalog: Catalog) -> dict[str, str]:
    with trying(catalog.vocabulary):
        return {k: name for k, name in terms.items() if doc.has(k, name)}


def catalog_changes(jobs: Sequence[Row], before: Catalog, after: Catalog) -> list[CatalogChange]:
    """The jobs the draft changes. Only the technologies that differ between the two are looked for: the
    others are found in the same places."""
    old, new = _known(before), _known(after)
    old_terms = {k: t[0] for k, t in old.items() if new.get(k) != t}
    new_terms = {k: t[0] for k, t in new.items() if old.get(k) != t}

    def area(title: str, catalog: Catalog) -> tuple[str, str]:
        found = catalog.title_area(title)
        return (found, catalog.areas[found].label) if found else ("", NO_AREA)

    out = []
    for job in jobs:
        title = job.get("titulo") or ""
        doc = Doc(f"{title}\n{job.get('requisitos') or ''}")
        had, has = _found(doc, old_terms, before), _found(doc, new_terms, after)
        (old_area, old_label), (new_area, new_label) = area(title, before), area(title, after)
        gained = [name for k, name in has.items() if k not in had]
        lost = [name for k, name in had.items() if k not in has]
        if gained or lost or old_area != new_area:
            out.append(
                CatalogChange(
                    title=title,
                    company=job.get("empresa") or "",
                    before=old_label,
                    after=new_label,
                    gained=gained,
                    lost=lost,
                )
            )
    return out
