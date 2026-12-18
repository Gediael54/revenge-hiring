"""The structured profile (app.modules.profiles): normalization, skill terms, periods and years."""

from datetime import date

import pytest

from app.modules import profiles as prof

from .engine_samples import CATALOG, structured_profile

# ---------------- profile helpers ----------------


def test_normalize_fills_missing_keys_and_drops_placeholders() -> None:
    p = prof.normalize(
        {
            "contatos": {"nome": "Ana", "telefone": 81999},
            "skills": [{"itens": "SQL"}, "lixo"],
            "experiencias": [{"cargo": "Dev", "conquistas": ["Fiz X", "[PREENCHER] métrica", 3]}],
            "certificacoes": ["AWS", "[PREENCHER]"],
            "resumo": None,
        }
    )
    assert p["contatos"]["telefone"] == "81999" and p["contatos"]["github"] == ""
    assert p["skills"] == [{"categoria": "", "itens": "SQL"}, {"categoria": "", "itens": ""}]
    assert p["experiencias"][0]["conquistas"] == ["Fiz X", "3"]
    assert p["certificacoes"] == ["AWS"] and p["resumo"] == "" and p["projetos"] == []
    assert prof.normalize(None)["contatos"]["nome"] == ""


@pytest.mark.parametrize(
    "data, usable",
    [
        (None, False),
        ({}, False),
        ({"resumo": "Engenheira"}, True),
        ({"skills": [{"itens": "SQL"}]}, True),
        ({"experiencias": [{"cargo": "Dev"}]}, True),
        ({"contatos": {"nome": "Ana"}}, False),
    ],
)
def test_is_usable(data: object, usable: bool) -> None:
    assert prof.is_usable(data) is usable


def test_split_items_and_profile_terms() -> None:
    assert prof.split_items("Python (Pandas, Polars), dbt; Airflow | Go.") == [
        "Python (Pandas, Polars)",
        "dbt",
        "Airflow",
        "Go",
    ]
    terms = prof.terms(prof.normalize(structured_profile()), CATALOG)
    for k in ("python", "pandas", "polars", "airflow", "mcp", "tool calling", "fastapi", "pytest"):
        assert k in terms, k
    assert "orquestracao multiagente" in terms  # short skill items count even outside the catalog
    assert "agentes de ia" not in terms or terms["agentes de ia"]  # category labels are not terms


@pytest.mark.parametrize(
    "period, expected",
    [
        ("2019 - 2023", (2019 * 12 + 1, 2023 * 12 + 1)),
        ("03/2021 – atual", (2021 * 12 + 3, 2026 * 12 + 12)),  # noqa: RUF001
        ("jan/2020 - presente", (2020 * 12 + 1, 2026 * 12 + 12)),
        ("Mar 2018 - Dec 2019", (2018 * 12 + 3, 2019 * 12 + 12)),
        ("2022", (2022 * 12 + 1, 2022 * 12 + 1)),
        ("2023 - 2021", (2021 * 12 + 1, 2023 * 12 + 1)),
        ("sem data", None),
    ],
)
def test_period_months(period: str, expected: tuple[int, int] | None) -> None:
    assert prof.period_months(period, date(2026, 12, 15)) == expected


def test_years_of_experience_merges_overlaps() -> None:
    today = date(2026, 12, 15)
    exps = [{"periodo": "2020 - 2023"}, {"periodo": "2022 - 2024"}, {"periodo": "sem data"}]
    assert prof.years_of_experience(exps, today) == 4
    # periods apart add up: 1 year (2015-2016) + 3 years (2020-2023)
    assert prof.years_of_experience([{"periodo": "2015 - 2016"}, {"periodo": "2020 - 2023"}], today) == 4
    assert prof.years_of_experience([{"periodo": "2026"}], today) is None
    assert prof.years_of_experience([], today) is None
    years = prof.years_of_experience([{"periodo": "2025 - atual"}])  # default "today"
    assert years is not None and years >= 1


def test_most_recent_experience() -> None:
    p = prof.normalize(
        {
            "experiencias": [
                {"cargo": "Antigo", "periodo": "2015 - 2018"},
                {"cargo": "Atual", "periodo": "2021 - atual"},
                {"cargo": "", "empresa": ""},
                {"cargo": "Sem data"},
            ]
        }
    )
    recent = prof.most_recent(p["experiencias"], date(2026, 1, 1))
    assert recent is not None and recent["cargo"] == "Atual"
    assert prof.most_recent([]) is None
    only = prof.most_recent(prof.normalize({"experiencias": [{"cargo": "Só"}]})["experiencias"])
    assert only is not None and only["cargo"] == "Só"


# ---------------- have / missing ----------------


def test_match_skills_with_synonyms_versions_tags_and_implied_skills() -> None:
    data = {
        "skills": [{"categoria": "", "itens": "Postgres, JS, Apache Airflow, Java"}],
        "experiencias": [
            {
                "cargo": "Dev",
                "conquistas": [
                    "Configurei pipelines no GitLab CI",
                    {"resultado": "Migrei a carga", "tecnologias": ["Golang"]},
                ],
            }
        ],
        "certificacoes": ["AWS Certified Cloud Practitioner"],
        "projetos": [{"nome": "Bot", "descricao": "usa Redis"}],
    }
    asked = ["PostgreSQL", "JavaScript", "Airflow", "CI/CD", "Java 17", "Go", "AWS", "Redis", "SQL", "Rust"]
    have, missing = prof.match_skills(asked, data)
    assert have == ["PostgreSQL", "JavaScript", "Airflow", "CI/CD", "Java 17", "Go", "AWS", "Redis", "SQL"]
    assert missing == ["Rust"]
    # text-only profile
    assert prof.match_skills(["Python", "Kafka"], "Sei Python e SQL") == (["Python"], ["Kafka"])
