"""The interview ported from web/lib/interview.ts (app.modules.profiles.interview).

tests/fixtures/interview_parity.json holds every call the site's tests made to the TypeScript engine, with its
output, recorded before the port: the Python engine must give the same output for each."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from app.modules.profiles import interview as iv
from app.modules.profiles.organizer import Report
from app.modules.rules import TechDictionary
from tests.test_profiles_organizer import _dictionary, _new_ids_as_placeholder, _report, _report_from

FIXTURE = json.loads(
    (Path(__file__).parent / "fixtures" / "interview_parity.json").read_text(encoding="utf-8")
)
DICTIONARIES = [_dictionary(d) for d in FIXTURE["dictionaries"]]


def _state(s: dict[str, Any]) -> iv.ProfileState:
    return iv.ProfileState(s["base"], s["roles"], s["workModes"], s["minimumSalary"], s["acceptedCities"])


def _state_json(s: iv.ProfileState) -> dict[str, Any]:
    return {
        "base": s.base,
        "roles": s.roles,
        "workModes": s.work_modes,
        "minimumSalary": s.minimum_salary,
        "acceptedCities": s.accepted_cities,
    }


def _interview_report(r: iv.InterviewReport) -> dict[str, Any]:
    return {
        **_report(r),
        "preenchidos": r.filled,
        "question": r.question,
        "key": r.key,
        "dismissed": r.dismissed,
    }


def _interview_report_from(r: dict[str, Any]) -> iv.InterviewReport:
    base = _report_from(r)
    fields = {f: getattr(base, f) for f in Report.__dataclass_fields__}
    return iv.InterviewReport(
        **{**fields, "filled": r["preenchidos"]},
        question=r["question"],
        key=r["key"],
        dismissed=r["dismissed"],
    )


def _answer(q: dict[str, Any], answer: str, state: dict[str, Any], d: TechDictionary) -> object:
    a = iv.answer_question(q, answer, _state(state), d)
    return {"state": _state_json(a.state), "report": _interview_report(a.report), "columns": a.columns}


def _set(values: set[str]) -> dict[str, Any]:
    return {"__set": sorted(values)}


CALLS: dict[str, Callable[..., object]] = {
    "canonical": iv.canonical,
    "baseTerms": lambda p, d: _set(iv.base_terms(p, d)),
    "missingJobTerms": iv.missing_job_terms,
    "jobDemand": iv.job_demand,
    "findGaps": lambda s, demand=(): iv.find_gaps(_state(s), demand),
    "profileMap": iv.profile_map,
    "buildQuestions": iv.build_questions,
    "jobQuestions": lambda job, s, rows, d, dismissed=(): iv.job_questions(
        job, _state(s), rows, d, dismissed
    ),
    "profileState": lambda row: _state_json(iv.profile_state(row)),
    "dismissedKeys": lambda entries: _set(iv.dismissed_keys(entries)),
    "parseQuestion": iv.parse_question,
    "parseSalary": iv.parse_salary,
    "answerQuestion": _answer,
    "summarize": lambda r: iv.summarize(_interview_report_from(r)),
}


def _arg(x: object) -> object:
    if isinstance(x, dict) and "__dict" in x:
        return DICTIONARIES[x["__dict"]]
    if isinstance(x, dict) and "__set" in x:
        return set(x["__set"])
    return None if isinstance(x, dict) and x.get("__undefined") else x


def _sorted_sets(x: object) -> object:
    return {"__set": sorted(x["__set"])} if isinstance(x, dict) and "__set" in x else x


@pytest.mark.parametrize(
    "case", FIXTURE["cases"], ids=[f"{i}-{c['fn']}" for i, c in enumerate(FIXTURE["cases"])]
)
def test_same_output_as_the_site_engine(case: dict[str, Any]) -> None:
    args = [_arg(x) for x in json.loads(json.dumps(case["args"]))]
    while args and args[-1] is None:  # an argument left out
        args.pop()
    got = CALLS[case["fn"]](*args)
    given = json.dumps(case["args"], ensure_ascii=False)
    expected = _sorted_sets(case["output"])
    assert _new_ids_as_placeholder(got, given) == _new_ids_as_placeholder(expected, given)


def test_a_salary_with_two_decimal_points_is_no_number() -> None:
    assert iv.parse_salary("1.2.3") is None
