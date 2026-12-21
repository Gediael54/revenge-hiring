"""The resume from stories ported from web/lib/resumeFromStories.ts (app.modules.resumes.stories).

tests/fixtures/resume_from_stories_parity.json holds every call the site's tests made to the TypeScript
engine, with its output, recorded before the port: the Python engine must give the same output for each."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from app.modules import resumes
from tests.test_profiles_organizer import _dictionary

FIXTURE = json.loads(
    (Path(__file__).parent / "fixtures" / "resume_from_stories_parity.json").read_text(encoding="utf-8")
)
DICTIONARIES = [_dictionary(d) for d in FIXTURE["dictionaries"]]
CALLS: dict[str, Callable[..., object]] = {
    "buildResumeFromStories": resumes.build_resume_from_stories,
    "joinList": resumes.join_list,
    "cut": resumes.cut,
}


def _arg(x: object) -> object:
    if isinstance(x, dict) and "__dict" in x:
        return DICTIONARIES[x["__dict"]]
    return None if isinstance(x, dict) and x.get("__undefined") else x


@pytest.mark.parametrize(
    "case", FIXTURE["cases"], ids=[f"{i}-{c['fn']}" for i, c in enumerate(FIXTURE["cases"])]
)
def test_same_output_as_the_site_engine(case: dict[str, Any]) -> None:
    args = [_arg(x) for x in json.loads(json.dumps(case["args"]))]
    while args and args[-1] is None:  # an argument left out
        args.pop()
    assert CALLS[case["fn"]](*args) == case["output"]
