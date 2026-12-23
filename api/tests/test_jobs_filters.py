"""The list's filters, counts and orders, over jobs that carry their labels."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest

from app.modules.jobs import ListingRules
from app.modules.jobs.filters import JobFilters, Sort, names_in, select, sort_jobs
from app.modules.jobs.search import matcher
from tests.listing_seed import seeded_listing_rows

RULES = ListingRules.from_rows(seeded_listing_rows())
NOW = datetime(2026, 12, 16, 12, tzinfo=UTC)


def job(job_id: int, **values: Any) -> dict[str, Any]:  # noqa: ANN401 - a row
    base = {
        "id": job_id,
        "coletada_em": "2026-12-15",
        "status": "Nova",
        "titulo": "Engenheiro de Dados",
        "empresa": "Itaú",
        "salario": "",
        "track": "Dados",
        "stack": ["Python"],
        "levels": ["Pleno"],
        "work_mode": "Remoto",
        "salary_band": "Não informado",
        "contracts": ["CLT"],
        "benefits": ["saude"],
        "company": "Itaú",
        "platform": "Gupy",
    }
    return {**base, **values}


JOBS = [
    job(1, stack=["Python", "Airflow"]),
    job(2, titulo="Backend Go", company="Nubank", track="Backend", work_mode="Híbrido", benefits=[]),
    job(3, status="Não aderente"),
    job(4, status="Candidatei", stack=["Java"], platform="LinkedIn", levels=["Sênior", "Liderança"]),
]


def ids(**filters: Any) -> list[int]:  # noqa: ANN401 - JobFilters' fields
    return [j["id"] for j in select(JOBS, JobFilters(**filters), RULES, NOW).jobs]


def test_active_hides_what_asks_for_nothing_more_and_a_status_shows_only_it() -> None:
    assert ids() == [1, 2, 4]
    assert ids(status="Não aderente") == [3]


def test_any_of_the_marked_options_or_all_of_them_for_technologies_and_benefits() -> None:
    assert ids(chosen={"work_mode": ["Híbrido", "Remoto"]}) == [1, 2, 4]
    assert ids(chosen={"level": ["Liderança"]}) == [4]
    assert ids(chosen={"stack": ["python"]}) == [1, 2]  # accents and case do not count
    assert ids(chosen={"stack": ["Python", "AIRFLOW"]}) == [1]
    assert ids(chosen={"stack": ["Python", "Java"]}) == []
    assert ids(chosen={"benefit": ["saude"], "platform": ["Gupy"]}) == [1]


def test_companies_to_show_or_to_hide() -> None:
    assert ids(chosen={"company": ["itau"]}) == [1, 4]
    assert ids(chosen={"company": ["itau"]}, hide_companies=True) == [2]
    assert ids(hide_companies=True) == [1, 2, 4]  # none marked: nothing to hide


def test_the_search_is_one_more_filter() -> None:
    assert ids(text=matcher("backend OR titulo:vendas")) == [2]


def test_each_option_counts_the_jobs_the_other_filters_leave() -> None:
    f = JobFilters(chosen={"work_mode": ["Híbrido"], "track": ["Dados"]})
    found = select(JOBS, f, RULES, NOW)
    assert found.jobs == []
    assert found.counts["work_mode"] == {"remoto": 2}  # its own choice does not count against it
    assert found.counts["track"] == {"backend": 1}
    assert found.counts["stack"] == {}  # these jobs fail another filter


def test_collected_in_the_last_days() -> None:
    jobs = [
        job(1, coletada_em="2026-12-16T08:00:00+00:00"),
        job(2, coletada_em="2026-12-12"),
        job(3, coletada_em="2026-10-01"),
    ]
    found = select(jobs, JobFilters(published=1), RULES, NOW)
    assert [j["id"] for j in found.jobs] == [1]
    assert found.counts["published"] == {"0": 3, "1": 1, "3": 1, "7": 2, "30": 2}
    assert found.counts["platform"] == {"gupy": 1}
    assert len(select(jobs, JobFilters(published=0), RULES, NOW).jobs) == 3  # any date


@pytest.mark.parametrize(
    ("order", "expected"),
    [
        ("recent", [3, 2, 1]),
        ("oldest", [1, 2, 3]),
        ("company", [2, 3, 1]),
        ("title", [2, 1, 3]),
        ("benefits", [2, 3, 1]),
        ("salary", [2, 3, 1]),
    ],
)
def test_orders_ties_by_the_most_recent(order: Sort, expected: list[int]) -> None:
    jobs = [
        job(1, coletada_em="2026-12-10", empresa="Zeta", titulo="B"),
        job(2, empresa="álfa", titulo="a", salario="R$ 9 mil", benefits=["saude", "plr"]),
        job(3, empresa="Beta", titulo="C", salario="Não informado"),
    ]
    assert [j["id"] for j in sort_jobs(jobs, order, RULES)] == expected


def test_names_come_most_common_first_merging_accents_and_case() -> None:
    jobs = [job(1, company="Itaú"), job(2, company="itau"), job(3, company="Beta"), job(4, company="Alfa")]
    assert names_in(jobs, "company") == ["Itaú", "Alfa", "Beta"]
    assert names_in([job(1, stack=["Go", "go"])], "stack") == ["go"]
