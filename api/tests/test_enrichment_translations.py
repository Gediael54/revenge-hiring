"""The profile's lines in the other language."""

import json
from typing import Any

import pytest

from app.modules.enrichment import SearchProfile, translations
from app.shared.claude import ClaudeError
from tests.engine_samples import CATALOG
from tests.enrichment_samples import search_profile

TEXT_PROFILE = """Contatos | Nome | Ana Exemplo
Resumo | Engenheira de dados, com Python e Airflow
Skills | Dados | Python, Airflow, SQL
Experiência | Acme Dados | Engenheira de dados | 2022 - atual | Reduziu a carga de 3 h para 20 min com Python"""  # noqa: E501 - one line of the profile

ENGLISH = {
    "Engenheira de dados, com Python e Airflow": "Data engineer, with Python and Airflow",
    "Dados": "Data",
    "Python, Airflow, SQL": "Python, Airflow, SQL",
    "Engenheira de dados": "Data engineer",
    "2022 - atual": "2022 - present",
    "Reduziu a carga de 3 h para 20 min com Python": "Reduced the load from 3 h to 20 min with Python",
}


class Store:
    def __init__(self, broken: bool = False) -> None:
        self.rows: list[dict[str, str]] = []
        self.broken = broken

    def save_profile_translations(self, rows: list[dict[str, str]]) -> None:
        if self.broken:
            raise ConnectionError("the person's line")
        self.rows += rows


def _profile(known: dict[str, str] | None = None) -> SearchProfile:
    p = search_profile(structured=None, text=TEXT_PROFILE)
    p.translations = {"en": dict(known)} if known else {}
    return p


@pytest.fixture
def translator(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """Claude's answers, from ENGLISH; `wrong` lines come with another number the first `times` times."""
    state: dict[str, Any] = {"asked": [], "wrong": set(), "times": 1}

    def answer(prompt: str, _schema: object, *, system: str) -> dict[str, Any]:
        assert "Translate each line below to English" in prompt and "resume" in system
        lines = [json.loads(x) for x in prompt.split("Lines:\n")[1].splitlines()]
        state["asked"].append([x["text"] for x in lines])
        bad = state["wrong"] if len(state["asked"]) <= state["times"] else set()
        return {
            "lines": [
                {"n": x["n"], "text": "99 lines" if x["text"] in bad else f" {ENGLISH[x['text']]} "}
                for x in lines
            ]
            + [{"n": 999, "text": "nobody asked"}]
        }

    monkeypatch.setattr(translations, "claude_json", answer)
    return state


def test_the_missing_lines_are_translated_once_and_stored(translator: dict[str, Any]) -> None:
    store, p = Store(), _profile()
    translations.refresh(
        store, [p, search_profile(structured=None)], CATALOG
    )  # the second has nothing to read
    assert translator["asked"] == [list(ENGLISH)] and p.translations == {"en": ENGLISH}
    assert store.rows[0] == {
        "perfil_id": "p1",
        "language": "en",
        "source": "Engenheira de dados, com Python e Airflow",
        "text": "Data engineer, with Python and Airflow",
    }
    translations.refresh(store, [p], CATALOG)
    assert len(translator["asked"]) == 1 and len(store.rows) == len(ENGLISH)


def test_only_the_changed_line_is_asked(translator: dict[str, Any]) -> None:
    p = _profile({k: v for k, v in ENGLISH.items() if k != "Dados"})
    translations.refresh(Store(), [p], CATALOG)
    assert translator["asked"] == [["Dados"]] and p.base_in("en") is not None


def test_a_refused_line_is_asked_again_and_left_out_if_it_is_still_wrong(
    translator: dict[str, Any], caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level("INFO")
    translator["wrong"] = {"Dados"}
    p = _profile()
    translations.refresh(Store(), [p], CATALOG)
    assert translator["asked"][1] == ["Dados"] and p.translations["en"]["Dados"] == "Data"

    translator.update(asked=[], times=2)
    store, p = Store(), _profile()
    translations.refresh(store, [p], CATALOG)
    assert "Dados" not in p.translations["en"] and p.base_in("en") is None
    assert "5 lines translated to en, 1 refused" in caplog.text


def test_a_failure_leaves_the_jobs_to_claude_and_logs_nothing_personal(
    translator: dict[str, Any], monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    p = _profile()
    translations.refresh(Store(broken=True), [p], CATALOG)
    assert (
        p.translations == {"en": {}}
        and "[p1] could not translate the profile: ConnectionError" in caplog.text
    )

    def down(*_args: object, **_options: object) -> None:
        raise ClaudeError("the person's line")

    monkeypatch.setattr(translations, "claude_json", down)
    translations.refresh(Store(), [p], CATALOG)
    assert "ClaudeError" in caplog.text and "person's line" not in caplog.text


def test_the_profiles_own_language_needs_no_translation() -> None:
    p = _profile()
    assert p.base_in("pt") is p.base and p.base_in("en") is None
    assert search_profile(structured=None).base_in("en") is None
