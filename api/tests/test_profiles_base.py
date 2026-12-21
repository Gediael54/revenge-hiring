"""The structured profile engine ported from web/lib/perfil.ts (app.modules.profiles.base).

tests/fixtures/profile_parity.json holds every input the site's tests gave the TypeScript engine, with its
output, recorded before the port: the Python engine must give the same output for each."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from app.modules.profiles import base

CASES = json.loads((Path(__file__).parent / "fixtures" / "profile_parity.json").read_text(encoding="utf-8"))
FUNCTIONS: dict[str, Callable[[Any], object]] = {
    "from_text": base.from_text,
    "to_text": base.to_text,
    "normalize": base.normalize,
    "xyz_line": base.xyz_line,
    "achievement_text": base.achievement_text,
}


def _new_ids_as_placeholder(output: object, given: str) -> object:
    text = json.dumps(output, ensure_ascii=False)
    for made_up in set(re.findall(r'"id": "([^"]+)"', text)) - set(re.findall(r'"id": ?"([^"]+)"', given)):
        text = text.replace(f'"id": "{made_up}"', '"id": "NEW"')
    return json.loads(text)


@pytest.mark.parametrize("case", CASES, ids=[f"{i}-{c['fn']}" for i, c in enumerate(CASES)])
def test_same_output_as_the_site_engine(case: dict[str, Any]) -> None:
    got = FUNCTIONS[case["fn"]](json.loads(json.dumps(case["input"])))
    assert _new_ids_as_placeholder(got, json.dumps(case["input"], ensure_ascii=False)) == case["output"]


def test_a_new_story_id_looks_like_the_sites() -> None:
    first, second = base.new_id(), base.new_id()
    assert first != second and re.fullmatch(r"h[0-9a-z]+", first)
    assert base.story({})["id"].startswith("h")


def test_numbers_are_written_as_javascript_does() -> None:
    raw = {"contatos": {"telefone": 81999990000.0}, "resumo": 2.5, "certificacoes": [True]}
    profile = base.normalize(raw)
    assert profile["contatos"]["telefone"] == "81999990000"
    assert (profile["resumo"], profile["certificacoes"]) == ("2.5", [""])


def test_a_story_keeps_the_mark_of_what_nobody_reviewed() -> None:
    marked = base.story({"id": "h1", "acao": "Automatizei", "novo": True})
    assert marked["novo"] is True and base.is_story(marked)
    assert "novo" not in base.story({"id": "h1", "novo": "yes"}) and not base.is_story("a line")
