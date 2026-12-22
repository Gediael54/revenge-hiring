"""The resume from the profile (app.modules.resumes.stories) and the choice of its lines (coverage).

tests/fixtures/resume_from_stories.json holds the calls the site's tests made to the first engine; the outputs
are this engine's, reviewed when it replaced the first one (2026-12-22)."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from app.modules import resumes
from app.modules.resumes.coverage import Line, pick, weigh
from app.modules.rules import TechDictionary
from tests.conftest import CATALOG, CATALOG_ROWS
from tests.test_profiles_organizer import _dictionary

FIXTURE = json.loads(
    (Path(__file__).parent / "fixtures" / "resume_from_stories.json").read_text(encoding="utf-8")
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
def test_the_recorded_calls_give_the_recorded_output(case: dict[str, Any]) -> None:
    args = [_arg(x) for x in json.loads(json.dumps(case["args"]))]
    while args and args[-1] is None:  # an argument left out
        args.pop()
    if case["fn"] == "buildResumeFromStories":
        args.append(CATALOG)
    assert CALLS[case["fn"]](*args) == case["output"]


DICTIONARY = TechDictionary.from_rows(json.loads(CATALOG_ROWS.read_text(encoding="utf-8")))


def _resume(
    skills: dict[str, str], achievements: list[Any], requirements: str, title: str = "Dev", lang: str = "pt"
) -> dict[str, Any]:
    base = {
        "contatos": dict.fromkeys(
            ("nome", "email", "telefone", "cidade", "linkedin", "github", "portfolio"), ""
        ),
        "resumo": "",
        "skills": [{"categoria": k, "itens": v} for k, v in skills.items()],
        "experiencias": [
            {"empresa": "X", "cargo": "Dev", "periodo": "", "local": "", "conquistas": achievements}
        ],
        **{k: [] for k in ("projetos", "formacao", "certificacoes", "idiomas")},
    }
    job = {"titulo": title, "requisitos": requirements, "idioma": lang}
    return resumes.build_resume_from_stories(base, job, DICTIONARY, CATALOG)


def test_a_repeated_technology_gives_its_place_to_one_not_shown_yet() -> None:
    weights = weigh({"python"}, {"python", "kafka"}, {"docker"})
    assert weights == {"python": 3, "kafka": 2, "docker": 1}
    lines = [Line(0, frozenset({"python"})) for _ in range(3)]
    lines += [Line(0, frozenset({"docker"})), Line(0, frozenset({"kafka"})), Line(0, frozenset())]
    assert pick(lines, weights, 3) == [0, 4, 3]  # alone, the three lines about Python would win
    assert pick(lines, weights, 6) == [0, 4, 3, 1, 2, 5]  # a repeated one still beats one about nothing


def test_each_section_has_its_limit_and_a_number_breaks_ties() -> None:
    lines = [
        Line(0, frozenset({"a"})),
        Line(0, frozenset({"b"}), True),
        Line(1, frozenset()),
        Line(0, frozenset()),
    ]
    assert pick(lines, {"a": 1, "b": 1}, 2) == [1, 0, 2]
    assert pick([], {}, 2) == []


def test_a_term_inside_the_persons_own_item_counts() -> None:
    lines = [f"Entrega {n} feita" for n in range(1, 6)] + ["Mantive Linux on-premise e GitLab CI/CD"]
    resume = _resume({"Infra": "Prometheus, Linux on-premise, GitLab CI/CD"}, lines, "Linux e CI/CD")
    assert resume["experiencias"][0]["topicos"][0] == "Mantive Linux on-premise e GitLab CI/CD"
    assert resume["competencias"] == [
        {"categoria": "Infra", "itens": "Linux on-premise, GitLab CI/CD, Prometheus"}
    ]


def test_a_story_without_text_takes_no_place() -> None:
    empty = {"acao": "", "resultado": "", "metrica": "", "contexto": "", "tecnologias": ["Kafka"]}
    resume = _resume({}, [empty, *(f"Usei Python {n}" for n in range(5))], "Kafka e Python")
    assert resume["experiencias"][0]["topicos"] == [f"Usei Python {n}" for n in range(5)]


def test_a_technology_tagged_in_a_story_counts_and_continues_the_list_of_tools() -> None:
    def bullet(tags: list[str]) -> str:
        story = {"acao": "usando FastAPI", "resultado": "Criei APIs", "metrica": "", "contexto": ""}
        resume = _resume({}, [{**story, "tecnologias": tags}], "Temporal, Docker e FastAPI")
        return str(resume["experiencias"][0]["topicos"][0])

    assert bullet(["Temporal"]) == "Criei APIs, usando FastAPI e Temporal."  # not in the catalog
    assert bullet(["Temporal", "Docker"]) == "Criei APIs, usando FastAPI, Temporal e Docker."


def test_a_skill_with_parentheses_stays_one_item() -> None:
    resume = _resume({"Dados": "Keycloak (SSO, OIDC), Airflow (18 DAGs)"}, [], "Airflow")
    assert resume["competencias"][0]["itens"] == "Airflow (18 DAGs), Keycloak (SSO, OIDC)"


def test_the_subtitle_never_takes_the_level_of_the_job() -> None:
    title = "Engenheiro de Dados Especialista"
    assert _resume({}, ["Usei Python"], "Python", title)["subtitulo"] == "Engenharia de Dados | Python"
    assert _resume({}, [], "", title, "en")["subtitulo"] == "Data Engineering"


def test_what_only_the_achievements_name_gets_a_group_when_there_is_room() -> None:
    resume = _resume({"Linguagens": "Python"}, ["Mantive Kafka"], "Python e Kafka")
    assert resume["competencias"][1] == {"categoria": "Outras competências", "itens": "Kafka"}
    full = {f"Grupo {n}": n for n in ("Python", "Java", "Go", "React")}
    assert len(_resume(full, ["Mantive Kafka"], "Python e Kafka")["competencias"]) == 4
    assert _resume({}, ["Ran Kafka"], "Kafka", lang="en")["competencias"][0]["categoria"] == "Other skills"
