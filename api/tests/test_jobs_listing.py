"""The job list's labels (app.modules.jobs.listing) read from the seeded tables: the same output as the site's
lists they replace, for every call the site's tests made (tests/fixtures/job_listing_parity.json)."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from app.modules.jobs import ListingRules
from app.modules.jobs.listing import plain
from tests.listing_seed import seeded_listing_rows

RULES = ListingRules.from_rows(seeded_listing_rows())
CASES = json.loads(
    (Path(__file__).parent / "fixtures" / "job_listing_parity.json").read_text(encoding="utf-8")
)

CALLS: dict[str, Callable[..., object]] = {
    "workMode": RULES.work_mode,
    "contractTypes": RULES.contracts,
    "monthlySalary": RULES.monthly_salary,
    "salaryBand": RULES.salary_band,
    "beneficiosDaVaga": lambda v: RULES.benefits(v.get("beneficios"), v.get("plano_saude")),
    "niveis": lambda v: RULES.levels(v.get("senioridade")),
    "plataforma": lambda v: RULES.platform(v.get("origem")),
}


def _arg(x: Any) -> Any:  # noqa: ANN401 - a recorded argument
    return None if isinstance(x, dict) and x.get("__undefined") else x


@pytest.mark.parametrize("case", CASES, ids=[f"{i}-{c['fn']}" for i, c in enumerate(CASES)])
def test_same_output_as_the_site_lists(case: dict[str, Any]) -> None:
    assert CALLS[case["fn"]](*map(_arg, case["args"])) == case["output"]


def test_every_label_has_a_fallback() -> None:
    assert RULES.levels(None) == ["Não informado"]
    assert RULES.work_mode("") == "Não informado"
    assert RULES.contracts("  ") == ["Não informado"]
    assert RULES.contracts("Não informado") == ["Não informado"]
    assert RULES.contracts("Cooperado") == ["Outro"]
    assert RULES.salary_band("a combinar") == "Não informado"
    assert RULES.company("  ") == "Não informada" and RULES.company(" Itaú ") == "Itaú"
    assert RULES.platform(None) == "Não informada"


def test_labels_found_in_the_text() -> None:
    assert RULES.levels("Sênior (Tech Lead)") == ["Sênior", "Liderança"]
    assert RULES.work_mode("Remoto ou híbrido") == "Híbrido"
    assert RULES.contracts("CLT ou PJ") == ["CLT", "PJ"]
    assert RULES.monthly_salary("R$ 120.000 por ano") == 10000
    assert RULES.monthly_salary("R$\u00a09.000 a 12 mil") == 12000
    assert RULES.salary_band("R$ 25.000") == "Acima de R$ 20 mil"
    assert RULES.benefits("Não informado.", "Sim") == ["saude"]
    assert RULES.benefits("VR, Gympass e PLR", None) == ["alimentacao", "plr", "academia"]
    assert RULES.platform("Gupy (Itaú Unibanco)") == "Gupy"
    assert RULES.platform("Página de carreiras (Nubank)") == "Página de carreiras"


def test_the_benefit_options_keep_the_table_order() -> None:
    options = RULES.benefit_labels()
    assert options[0] == {"key": "saude", "label": "Plano de saúde"}
    assert len(options) == 14


def test_plain_removes_accents_only() -> None:
    assert plain("Ação Ü ß") == "acao u ß"
    assert plain(None) == ""
