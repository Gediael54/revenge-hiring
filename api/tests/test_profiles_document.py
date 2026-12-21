"""The resume import ported from web/lib/documento.ts (app.modules.profiles.document).

tests/fixtures/document_parity.json holds every call the site's tests made to the TypeScript engine, with its
output, recorded before the port (an education's status depends on the current year: recorded in 2026)."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from app.modules.profiles import document
from app.modules.rules import TechDictionary
from tests.test_profiles_organizer import _dictionary, _new_ids_as_placeholder, _report

FIXTURE = json.loads(
    (Path(__file__).parent / "fixtures" / "document_parity.json").read_text(encoding="utf-8")
)
DICTIONARIES = [_dictionary(d) for d in FIXTURE["dictionaries"]]


def _read(text: str, profile: dict[str, Any], d: TechDictionary) -> object:
    p, r = document.read_document(text, profile, d)
    return {"perfil": p, "relatorio": {"preenchidos": r.filled, **_report(r)}}


CALLS: dict[str, Callable[..., object]] = {"lerDocumento": _read, "ehDocumento": document.is_document}


def _arg(x: object) -> object:
    return DICTIONARIES[x["__dict"]] if isinstance(x, dict) and "__dict" in x else x


@pytest.mark.parametrize(
    "case", FIXTURE["cases"], ids=[f"{i}-{c['fn']}" for i, c in enumerate(FIXTURE["cases"])]
)
def test_same_output_as_the_site_engine(case: dict[str, Any]) -> None:
    got = CALLS[case["fn"]](*(_arg(x) for x in json.loads(json.dumps(case["args"]))))
    given = json.dumps(case["args"], ensure_ascii=False)
    assert _new_ids_as_placeholder(got, given) == _new_ids_as_placeholder(case["output"], given)
