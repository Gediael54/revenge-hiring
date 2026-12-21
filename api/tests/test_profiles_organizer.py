"""The raw-text organizer ported from web/lib/organizar.ts (app.modules.profiles.organizer).

tests/fixtures/organizer_parity.json holds every call the site's tests made to the TypeScript engine, with
its output, recorded before the port: the Python engine must give the same output for each. Story ids the
engine makes up are random, written there as "NEW"."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from app.modules.profiles import organizer as o
from app.modules.rules import TechDictionary, Term
from tests.conftest import CATALOG_ROWS

FIXTURE = json.loads(
    (Path(__file__).parent / "fixtures" / "organizer_parity.json").read_text(encoding="utf-8")
)


def _dictionary(d: dict[str, Any]) -> TechDictionary:
    return TechDictionary(
        terms=tuple(Term(t["nome"], tuple(t["formas"]), t["area"]) for t in d["terms"]),
        area_labels=d["areaLabels"],
        case_sensitive=frozenset(d["caseSensitive"]),
    )


def _dictionary_json(d: TechDictionary) -> dict[str, Any]:
    return {
        "terms": [{"nome": t.name, "formas": list(t.forms), "area": t.area} for t in d.terms],
        "areaLabels": dict(d.area_labels),
        "caseSensitive": sorted(d.case_sensitive),
    }


DICTIONARIES = [_dictionary(d) for d in FIXTURE["dictionaries"]]


def _question(q: o.Question) -> dict[str, Any]:
    out = {"experiencia": q.experience, "campo": q.field, "texto": q.text}
    return out if q.story is None else {"historia": q.story, **out}


def _report(r: o.Report) -> dict[str, Any]:
    return {
        "historias": [{"experiencia": e, "historia": h} for e, h in r.stories],
        "completadas": [{"experiencia": e, "historia": h, "campo": f} for e, h, f in r.completed],
        "experienciasNovas": r.new_experiences,
        "skillsNovas": r.new_skills,
        "repetidas": r.repeated,
        "naoEntendidas": r.not_understood,
        "perguntas": [_question(q) for q in r.questions],
    }


def _report_from(r: dict[str, Any]) -> o.Report:
    return o.Report(
        stories=[(x["experiencia"], x["historia"]) for x in r["historias"]],
        completed=[(x["experiencia"], x["historia"], x["campo"]) for x in r["completadas"]],
        new_experiences=r["experienciasNovas"],
        new_skills=r["skillsNovas"],
        repeated=r["repetidas"],
        not_understood=r["naoEntendidas"],
    )


def _organize(
    raw: str, profile: dict[str, Any], d: TechDictionary, target: dict[str, Any] | None = None
) -> object:
    target = target or {}
    p, r = o.organize(raw, profile, d, experience=target.get("experiencia"), new=target.get("nova"))
    return {"perfil": p, "relatorio": _report(r)}


def _add_skills(p: dict[str, Any], techs: list[str], d: TechDictionary, report: dict[str, Any]) -> object:
    r = _report_from(report)
    o.add_skills(p, techs, d, r)
    return [p, {**report, "skillsNovas": r.new_skills}]


def _heading(line: str, companies: list[str]) -> object:
    h = o.heading(line, companies)
    return None if h is None else {"empresa": h.company, "cargo": h.role, "periodo": h.period}


CALLS: dict[str, Callable[..., object]] = {
    "frases": o.sentences,
    "tecnologiasEm": o.technologies_in,
    "temVerboFeito": o.says_what_was_done,
    "pareceHistoria": o.looks_like_story,
    "historiaDaFrase": o.story_from_sentence,
    "repetida": o.repeated,
    "cabecalho": _heading,
    "perguntasDaBase": lambda p, limit=o.MAX_QUESTIONS: [_question(q) for q in o.base_questions(p, limit)],
    "organizar": _organize,
    "adicionarSkills": _add_skills,
    "termosDoPerfil": lambda p, d: _dictionary_json(o.profile_terms(p, d)),
}


def _arg(x: object) -> object:
    if isinstance(x, dict) and "__dict" in x:
        return DICTIONARIES[x["__dict"]]
    return None if isinstance(x, dict) and x.get("__undefined") else x


def _new_ids_as_placeholder(output: object, given: str) -> object:
    """Story ids the engine made up, and the questions that point to them, as "NEW"."""
    text = json.dumps(output, ensure_ascii=False)
    for made_up in set(re.findall(r'"id": "([^"]+)"', text)) - set(re.findall(r'"id": ?"([^"]+)"', given)):
        text = text.replace(f'"id": "{made_up}"', '"id": "NEW"')
    return json.loads(re.sub(r'"historia": "h[0-9a-z]{8,}"', '"historia": "NEW"', text))


CASES = FIXTURE["cases"]


@pytest.mark.parametrize("case", CASES, ids=[f"{i}-{c['fn']}" for i, c in enumerate(CASES)])
def test_same_output_as_the_site_engine(case: dict[str, Any]) -> None:
    args = [_arg(x) for x in json.loads(json.dumps(case["args"]))]
    while args and args[-1] is None:  # an argument left out
        args.pop()
    got = CALLS[case["fn"]](*args)
    given = json.dumps(case["args"], ensure_ascii=False)
    assert _new_ids_as_placeholder(got, given) == _new_ids_as_placeholder(case["output"], given)


def test_the_dictionary_is_the_one_the_site_builds_from_the_same_rows() -> None:
    built = TechDictionary.from_rows(json.loads(CATALOG_ROWS.read_text(encoding="utf-8")))
    assert _dictionary_json(built) in FIXTURE["dictionaries"]


def test_an_abbreviation_does_not_end_a_sentence() -> None:
    assert o.sentences("Migrei 3 rotinas, ex. Faturamento. Reduzi o tempo em 40%.") == [
        "Migrei 3 rotinas, ex. Faturamento.",
        "Reduzi o tempo em 40%.",
    ]


def test_the_answer_mark_names_the_story_or_the_experience() -> None:
    assert o.answer_mark(o.Question("Alfa — Analista", "metrica", "?", "h1")) == "[#h1 metrica] "
    assert o.answer_mark(o.Question("Alfa — Analista", "periodo", "?")) == "[#exp:Alfa — Analista periodo] "
