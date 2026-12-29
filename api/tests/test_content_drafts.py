"""Content module: topic picker, post rules, draft writer and the daily job. No network, no Claude."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date
from typing import Any

import pytest

from app.modules.content import PostRule, rules
from app.modules.content.drafting import carousel, drafts, job, topics
from app.modules.content.drafting.topics import Topic, pick_topic
from app.shared import claude
from tests.engine_samples import structured_profile

RULE_ROWS: list[dict[str, Any]] = [
    {
        "id": "hashtags",
        "position": 70,
        "kind": "hashtag_count",
        "params": {"min": 3, "max": 5},
        "label": "3 a 5 hashtags",
    },
    {
        "id": "hook",
        "position": 10,
        "kind": "hook_max_chars",
        "params": {"lines": 2, "max": 210},
        "label": "Gancho",
    },
    {"id": "topic", "position": 20, "kind": "mentions_topic", "params": {}, "label": "Fala do tema"},
    {"id": "len", "position": 30, "kind": "max_chars", "params": {"max": 1300}, "label": "Até 1.300"},
    {
        "id": "par",
        "position": 40,
        "kind": "paragraph_max_chars",
        "params": {"max": 280},
        "label": "Parágrafos curtos",
    },
    {
        "id": "num",
        "position": 50,
        "kind": "number_or_lesson",
        "params": {"lesson_words": ["aprendi", "lição"]},
        "label": "Número ou lição",
    },
    {"id": "q", "position": 60, "kind": "ends_with_question", "params": {}, "label": "Pergunta no fim"},
    {"id": "link", "position": 80, "kind": "no_links", "params": {}, "label": "Sem link"},
    {"id": "off", "position": 90, "kind": "no_links", "params": {}, "label": "Desligada", "active": False},
]
RULES = rules.load(RULE_ROWS)

GOOD = (
    "Reduzi uma carga de 12 h para 11 min com Airflow.\nE não foi trocando de ferramenta.\n\n"
    "O segredo foi carga incremental.\n\nVocê já mediu quanto tempo suas cargas perdem?\n\n#dados #airflow #python"  # noqa: E501
)


def some[T](value: T | None) -> T:
    assert value is not None
    return value


def job_row(*skills: str) -> dict[str, Any]:
    """A job row; each skill is "Name" (the profile has it) or "-Name" (it does not)."""
    return {"competencias_vaga": [{"nome": s.lstrip("-"), "tem": not s.startswith("-")} for s in skills]}


# ---------------------------------------------------------------- topics
def test_pick_topic_most_asked_skill_the_profile_has() -> None:
    jobs = [
        job_row("Python", "-Kafka", "Airflow"),
        job_row("python", "-Kafka"),
        job_row("-Kafka", "Airflow"),
        job_row("Python 3.11"),
        {"competencias_vaga": None},
        {"competencias_vaga": [{"nome": " "}, "x"]},
    ]
    t = some(pick_topic(jobs, used=set()))
    assert (t.key, t.label, t.jobs, t.total) == ("python", "Python", 3, 4)
    assert t.percent == 75 and t.share == 0.75
    # Kafka is the most asked, but the profile does not have it; it still shows in the chart
    assert [s["label"] for s in t.stats] == ["Kafka", "Python", "Airflow"]
    assert t.stats[0]["share"] == 0.75
    assert t.subtitle == "Pedido em 75% das vagas recentes"


def test_pick_topic_skips_recent_topics_and_breaks_ties_by_story_then_name() -> None:
    jobs = [job_row("Python", "Airflow", "Zeta"), job_row("Python", "Airflow", "Zeta")]
    # Python used recently; Airflow and Zeta tie; Airflow has a story in the profile
    t = some(pick_topic(jobs, used={"python"}, structured=structured_profile()))
    assert t.key == "airflow"
    assert t.story is not None and "Airflow" in t.story["texto"]
    t2 = some(pick_topic(jobs, used={"python"}, structured=None))
    assert t2.key == "airflow" and t2.story is None  # alphabetical without stories


def test_pick_topic_chosen_skill_enters_the_chart_when_outside_the_top() -> None:
    jobs = [job_row("-A", "-B", "-C", "-D", "-E", "Z"), job_row("-A", "-B", "-C", "-D", "-E")]
    t = some(pick_topic(jobs, used=set()))
    assert t.label == "Z"
    assert [s["label"] for s in t.stats] == ["A", "B", "C", "D", "Z"]


def test_pick_topic_none_without_jobs_or_candidates() -> None:
    assert pick_topic([], set()) is None
    assert pick_topic([job_row("-Kafka")], set()) is None
    assert pick_topic([job_row("Python")], {"python"}) is None


def test_find_story_by_tag_or_text() -> None:
    p = {
        "experiencias": [
            {
                "empresa": "Acme",
                "cargo": "Dev",
                "conquistas": [
                    "Migrei relatórios para o dbt e cortei 3 h por dia",
                    {
                        "acao": "criei pipelines",
                        "resultado": "menos falhas",
                        "tecnologias": ["Apache Airflow"],
                    },
                ],
            }
        ]
    }
    assert topics.find_story(p, "Airflow") == {
        "empresa": "Acme",
        "cargo": "Dev",
        "texto": "criei pipelines menos falhas Apache Airflow",
    }
    assert some(topics.find_story(p, "dbt"))["texto"].startswith("Migrei")
    assert topics.find_story(p, "Kafka") is None
    assert topics.find_story(None, "Kafka") is None


def test_reasons_chips() -> None:
    story = {"empresa": "Acme", "cargo": "Dev", "texto": "x"}
    t = Topic("python", "Python", 3, 10, story)
    assert t.reasons(14, 30) == [
        "Pedida em 3 de 10 vagas (30%)",
        "Vagas dos últimos 14 dias",
        "Você tem história em Acme",
        "Sem repetir há 30 dias",
    ]
    assert Topic("python", "Python", 3, 10, None).reasons(7, 0)[2:] == ["Está no seu perfil"]
    assert (
        Topic("python", "Python", 3, 10, {"empresa": "", "cargo": "", "texto": "x"}).reasons(7, 0)[2]
        == "Está no seu perfil"
    )


# ---------------------------------------------------------------- rules
def test_load_orders_and_drops_inactive() -> None:
    assert [r.id for r in RULES] == ["hook", "topic", "len", "par", "num", "q", "hashtags", "link"]
    assert (
        rules.load([{"id": "x", "position": 1, "kind": "no_links", "label": "L", "params": None}])[0].params
        == {}
    )


def test_good_post_passes_every_rule() -> None:
    assert all(r.passed for r in rules.check(GOOD, "Airflow", RULES))
    assert rules.check(GOOD, "Airflow", RULES)[0].as_row() == {
        "id": "hook",
        "label": "Gancho",
        "passed": True,
    }


@pytest.mark.parametrize(
    "text, broken",
    [
        ("x" * 300 + "\n\n#a #b #c Airflow 1?", {"hook", "par"}),
        ("", {"hook", "topic", "num", "q", "hashtags"}),
        ("Sobre Python 1.\n\nVale a pena?\n\n#a #b #c", {"topic"}),
        ("Airflow " + "y" * 1300 + " 1?\n\n#a #b #c", {"len", "par", "hook"}),
        ("Airflow sem números.\n\nVale a pena?\n\n#a #b #c", {"num"}),
        ("Airflow: aprendi muito.\n\nVale a pena?\n\n#a #b #c", set()),
        ("Airflow 1.\n\nVale a pena.\n\n#a #b #c", {"q"}),
        ("Airflow 1?\n\n#a #b", {"hashtags"}),
        ("Airflow 1?\n\n#a #b #c #d #e #f", {"hashtags"}),
        ("Airflow 1 em https://x.com?\n\n#a #b #c", {"link"}),
        ("Airflow 1 em meusite.com.br/post?\n\n#a #b #c", {"link"}),
        ("Airflow 1 com ASP.NET e Node.js?\n\n#a #b #c", set()),
    ],
)
def test_each_rule_catches_its_problem(text: str, broken: set[str]) -> None:
    assert {r.id for r in rules.check(text, "Airflow", RULES) if not r.passed} == broken


def test_unknown_rule_kind_is_an_error() -> None:
    with pytest.raises(ValueError, match="unknown post rule kind"):
        rules.check("x", "y", [PostRule("x", "nope", {}, "X")])


# ---------------------------------------------------------------- drafts
TOPIC = Topic(
    "airflow", "Airflow", 6, 20, {"empresa": "Acme", "cargo": "Dev", "texto": "reduzi a carga de 12 h"}
)


def answer(
    body: str = GOOD.rsplit("\n\n", 1)[0],
    title: str = "Carga de 12 h para 11 min",
    tags: Iterable[str] = ("dados", "#airflow", "Python!"),
) -> dict[str, Any]:
    return {"title": title, "body": body, "hashtags": list(tags)}


def test_assemble_adds_hashtags_and_cuts_the_title() -> None:
    title, full = drafts.assemble(answer(title="  " + "t" * 70, tags=("dados", "#dados", "#", "big data")))
    assert title == "t" * 59 + "…"
    assert full.endswith("\n\n#dados #bigdata")
    assert drafts.assemble({"title": "T", "body": " corpo ", "hashtags": None}) == ("T", "corpo")


def test_prompt_has_topic_story_rules_and_feedback() -> None:
    p = drafts.prompt("Perfil da pessoa", TOPIC, RULES, ["Gancho"])
    assert "Topic of the post: Airflow." in p and "6 of the 20" in p and "(30%)" in p
    assert "reduzi a carga de 12 h" in p and "- Sem link" in p and "Perfil da pessoa" in p
    assert p.endswith("fix them: Gancho.")
    no_story = drafts.prompt("x", Topic("a", "A", 1, 1, None), [], [])
    assert "no specific story" in no_story and "fix them" not in no_story


def test_write_draft_first_try() -> None:
    calls: list[Any] = []

    def call(prompt: str, schema: object, **kw: object) -> dict[str, Any]:
        calls.append((prompt, schema, kw))
        return answer()

    d = drafts.write_draft("perfil", TOPIC, RULES, 2, call)
    assert d.passed and d.attempts == 1 and d.title == "Carga de 12 h para 11 min"
    assert calls[0][1] is drafts.SCHEMA and calls[0][2] == {"system": drafts.SYSTEM}


def test_write_draft_retries_with_the_broken_rules_then_gives_up() -> None:
    prompts: list[Any] = []

    def call(prompt: str, schema: object, **kw: object) -> dict[str, Any]:
        prompts.append(prompt)
        return answer(body="Sem tema aqui 1?", title="")

    d = drafts.write_draft("perfil", TOPIC, RULES, 2, call)
    assert not d.passed and d.attempts == 2 and d.title == "Airflow"
    assert "fix them: Fala do tema" in prompts[1]


def test_write_draft_fixed_on_second_try() -> None:
    answers = [answer(body="Sem tema 1?"), answer()]
    d = drafts.write_draft("perfil", TOPIC, RULES, 3, lambda *a, **k: answers.pop(0))
    assert d.passed and d.attempts == 2


# ---------------------------------------------------------------- daily job
class FakeStore:
    """The robot's database, as the job reads and writes it."""

    def __init__(
        self,
        enabled: bool = True,
        profiles: list[dict[str, Any]] | None = None,
        existing: Iterable[str] = (),
        jobs: dict[str, list[dict[str, Any]]] | None = None,
    ) -> None:
        self.settings: dict[str, Any] = {
            "daily_drafts_enabled": enabled,
            "jobs_window_days": 14,
            "no_repeat_days": 30,
            "min_jobs": 2,
            "max_attempts": 2,
        }
        self.profiles: list[dict[str, Any]] = (
            profiles
            if profiles is not None
            else [{"id": "p1", "nome": "Ana", "perfil": "texto", "perfil_estruturado": None}]
        )
        self.existing = set(existing)
        self.jobs = jobs if jobs is not None else {"p1": [job_row("Airflow"), job_row("Airflow")]}
        self.inserted: list[dict[str, Any]] = []
        self.asked: list[tuple[str, str, date]] = []
        self.carousel_rows: list[dict[str, Any]] = []
        self.tables: dict[str, list[dict[str, Any]]] = {}

    def post_settings(self) -> dict[str, Any]:
        return self.settings

    def post_rules(self) -> list[dict[str, Any]]:
        return RULE_ROWS

    def active_profiles(self) -> list[dict[str, Any]]:
        return self.profiles

    def has_post(self, profile_id: str, _day: date) -> bool:
        return profile_id in self.existing

    def recent_matching_jobs(self, profile_id: str, since: date) -> list[dict[str, Any]]:
        self.asked.append(("jobs", profile_id, since))
        return self.jobs.get(profile_id, [])

    def recent_topics(self, profile_id: str, since: date) -> set[str]:
        self.asked.append(("topics", profile_id, since))
        return set()

    def insert_post(self, row: dict[str, Any]) -> None:
        self.inserted.append(row)

    def used_tips(self, _profile_id: str) -> set[str]:
        return set()

    def carousel_rules(self) -> list[dict[str, Any]]:
        return self.carousel_rows

    def content_focus(self) -> list[dict[str, Any]]:
        return self.tables.get("content_focus", [])

    def doc_sources(self) -> list[dict[str, Any]]:
        return self.tables["doc_sources"]

    def tips(self) -> list[dict[str, Any]]:
        return self.tables["tips"]

    def carousel_templates(self) -> list[dict[str, Any]]:
        return self.tables["carousel_templates"]

    def tip_rules(self) -> list[dict[str, Any]]:
        return self.tables["tip_rules"]

    def problem_phrases(self) -> list[dict[str, Any]]:
        return self.tables["problem_phrases"]


def test_job_off_by_default_does_nothing() -> None:
    b = FakeStore(enabled=False)
    assert job.run(b, date(2026, 12, 16), call=lambda *a, **k: pytest.fail("no Claude when off")) == 0
    assert b.inserted == []


def test_job_creates_one_draft_per_profile() -> None:
    profiles: list[dict[str, Any]] = [
        {"id": "p1", "nome": "Ana", "perfil": None, "perfil_estruturado": None},
        {"id": "p2", "nome": "Bia", "perfil": "x"},
        {"id": "p3", "nome": "Caio", "perfil": "x"},
        {"id": "p4", "nome": "Duda", "perfil": "x"},
    ]
    jobs = {
        "p1": [job_row("Airflow"), job_row("Airflow")],
        "p3": [job_row("Airflow")],
        "p4": [job_row("Airflow"), job_row("Airflow")],
    }
    b = FakeStore(profiles=profiles, existing={"p2"}, jobs=jobs)
    # Claude: a good draft for Ana, a draft that keeps failing the rules for Duda
    calls = iter([answer(), answer(body="sem regra"), answer(body="sem regra")])
    n = job.run(b, date(2026, 12, 16), call=lambda *a, **k: next(calls))
    assert n == 2
    ana, duda = b.inserted
    assert ana["perfil_id"] == "p1" and ana["status"] == "draft" and ana["created_on"] == "2026-12-16"
    assert ana["topic_key"] == "airflow" and ana["subtitle"] == "Pedido em 100% das vagas recentes"
    assert ana["reasons"][0] == "Pedida em 2 de 2 vagas (100%)" and ana["body"].endswith("#airflow #Python")
    assert ana["rule_results"][0] == {"id": "hook", "label": "Gancho", "passed": True}
    assert duda["status"] == "rejected"
    assert ("jobs", "p1", date(2026, 12, 2)) in b.asked and ("topics", "p1", date(2026, 11, 16)) in b.asked


def test_job_skips_profile_when_claude_fails() -> None:
    def fail(*a: object, **k: object) -> dict[str, Any]:
        raise claude.ClaudeError("fora do ar")

    b = FakeStore()
    assert job.run(b, date(2026, 12, 16), call=fail) == 0 and b.inserted == []


def test_job_default_day_is_today() -> None:
    b = FakeStore(enabled=False)
    assert job.run(b) == 0


def test_a_skill_named_twice_in_a_job_counts_once() -> None:
    t = some(pick_topic([job_row("Python", "python 3.12"), job_row("-Go")], set()))
    assert (t.jobs, t.total) == (1, 2)


# ---------------------------------------------------------------- carousel
CAROUSEL_ROWS: list[dict[str, Any]] = [
    {
        "id": "slides",
        "position": 10,
        "kind": "slide_count",
        "params": {"min": 6, "max": 8},
        "label": "6 a 8 slides",
    },
    {"id": "cover", "position": 20, "kind": "first_kind", "params": {"kind": "cover"}, "label": "Capa"},
    {
        "id": "ask",
        "position": 30,
        "kind": "last_asks_question",
        "params": {"kind": "question"},
        "label": "Pergunta",
    },
    {
        "id": "arc",
        "position": 40,
        "kind": "has_kinds",
        "params": {"kinds": ["problem", "turn", "lesson"]},
        "label": "Arco",
    },
    {
        "id": "how",
        "position": 50,
        "kind": "kind_count",
        "params": {"kind": "how", "min": 2, "max": 3},
        "label": "Como funciona",
    },
    {
        "id": "words",
        "position": 60,
        "kind": "caption_max_words",
        "params": {"max": 14},
        "label": "14 palavras",
    },
    {
        "id": "chars",
        "position": 70,
        "kind": "caption_max_chars",
        "params": {"max": 95},
        "label": "95 caracteres",
    },
    {
        "id": "metaphor",
        "position": 80,
        "kind": "metaphor_max_chars",
        "params": {"max": 120},
        "label": "Metáfora",
    },
    {
        "id": "scene",
        "position": 90,
        "kind": "scene_forbidden_words",
        "params": {"words": ["logo", "text"]},
        "label": "Cena limpa",
    },
    {
        "id": "off",
        "position": 99,
        "kind": "slide_count",
        "params": {"min": 1, "max": 1},
        "label": "x",
        "active": False,
    },
]
CAROUSEL_RULES = carousel.load(CAROUSEL_ROWS)


def slide(
    kind: str, caption: str = "Legenda curta e clara", scene: str = "the engineer conducts boxes"
) -> dict[str, Any]:
    return {"kind": kind, "caption": caption, "scene": scene}


def script(
    *kinds: str,
    metaphor: str = "O Airflow é o maestro da orquestra de dados",
    last: str = "E no seu time, quem rege os dados?",
) -> dict[str, Any]:
    slides = [slide(k) for k in kinds]
    if slides and slides[-1]["kind"] == "question":
        slides[-1]["caption"] = last
    return {"metaphor": metaphor, "slides": slides}


STORY = ("cover", "problem", "turn", "how", "how", "lesson", "question")


def test_carousel_rules_load_in_order_without_inactive() -> None:
    assert [r.id for r in CAROUSEL_RULES] == [
        "slides",
        "cover",
        "ask",
        "arc",
        "how",
        "words",
        "chars",
        "metaphor",
        "scene",
    ]
    assert (
        carousel.load([{"id": "x", "position": 1, "kind": "slide_count", "label": "L", "params": None}])[
            0
        ].params
        == {}
    )


def test_a_good_script_passes_every_carousel_rule() -> None:
    results = carousel.check(script(*STORY), CAROUSEL_RULES)
    assert all(r.passed for r in results) and results[0].as_row() == {
        "id": "slides",
        "label": "6 a 8 slides",
        "passed": True,
    }


@pytest.mark.parametrize(
    "s, broken",
    [
        (script("cover", "problem", "turn", "how", "lesson"), {"slides", "ask", "how"}),
        (script(*STORY, "how", "how"), {"slides", "ask", "how"}),
        (script("problem", "cover", "turn", "how", "how", "lesson", "question"), {"cover"}),
        (script(*STORY, last="E no seu time."), {"ask"}),
        (script("cover", "problem", "how", "how", "lesson", "question"), {"arc"}),
        ({"metaphor": "", "slides": []}, {"slides", "cover", "ask", "arc", "how", "metaphor"}),
        (script(*STORY, metaphor="m" * 121), {"metaphor"}),
        (script(*STORY, last=" ".join(["palavra"] * 15) + "?"), {"words", "chars"}),
        (script(*STORY, last="Cabe?"), set()),
    ],
)
def test_each_carousel_rule_catches_its_problem(s: dict[str, Any], broken: set[str]) -> None:
    assert {r.id for r in carousel.check(s, CAROUSEL_RULES) if not r.passed} == broken


def test_empty_caption_and_dirty_or_empty_scenes_fail() -> None:
    s = script(*STORY)
    s["slides"][1]["caption"] = ""
    s["slides"][2]["scene"] = "A big LOGO over the stage"
    assert {r.id for r in carousel.check(s, CAROUSEL_RULES) if not r.passed} == {"words", "scene"}
    s2 = script(*STORY)
    s2["slides"][0]["scene"] = ""
    assert {r.id for r in carousel.check(s2, CAROUSEL_RULES) if not r.passed} == {"scene"}
    # a forbidden word inside another word is fine ("context" is not "text")
    s3 = script(*STORY)
    s3["slides"][0]["scene"] = "boxes without context, a catalogue"
    assert all(r.passed for r in carousel.check(s3, CAROUSEL_RULES))


def test_unknown_carousel_rule_kind_is_an_error() -> None:
    with pytest.raises(ValueError, match="unknown carousel rule kind"):
        carousel.check(script(*STORY), [carousel.CarouselRule("x", "nope", {}, "X")])


def test_carousel_days_come_from_the_settings() -> None:
    wednesday = date(2026, 12, 16)
    assert carousel.is_carousel_day({"carousel_weekdays": [3, 5]}, wednesday)
    assert not carousel.is_carousel_day({"carousel_weekdays": [1]}, wednesday)
    assert not carousel.is_carousel_day({"carousel_weekdays": []}, wednesday)
    assert not carousel.is_carousel_day({}, wednesday)


def test_normalize_trims_and_tolerates_missing_fields() -> None:
    assert carousel.normalize(
        {
            "metaphor": " O  maestro ",
            "slides": [{"kind": " cover ", "caption": "Um\n maestro", "scene": " stage  "}, {}],
        }
    ) == {
        "metaphor": "O maestro",
        "slides": [
            {"kind": "cover", "caption": "Um maestro", "scene": "stage"},
            {"kind": "", "caption": "", "scene": ""},
        ],
    }
    assert carousel.normalize({}) == {"metaphor": "", "slides": []}


def carousel_answer(**kw: object) -> dict[str, Any]:
    return {**answer(), **script(*STORY), **kw}


def test_write_carousel_draft_checks_text_and_slides() -> None:
    calls: list[Any] = []

    def call(prompt: str, schema: object, **kw: object) -> dict[str, Any]:
        calls.append((prompt, schema))
        return carousel_answer()

    d = drafts.write_draft("perfil", TOPIC, RULES, 2, call, CAROUSEL_RULES)
    assert d.passed and d.format == "carousel" and d.attempts == 1
    assert some(d.carousel)["metaphor"].startswith("O Airflow") and len(some(d.carousel)["slides"]) == 7
    assert [r.id for r in d.results][-9:] == [r.id for r in CAROUSEL_RULES]
    prompt, schema = calls[0]
    assert schema is drafts.CAROUSEL_SCHEMA and set(schema["required"]) == {
        "title",
        "body",
        "hashtags",
        "metaphor",
        "slides",
    }
    assert "carousel" in prompt and "what Airflow is" in prompt and "- 6 a 8 slides" in prompt


def test_write_carousel_draft_retries_with_the_broken_slide_rules() -> None:
    prompts: list[Any] = []
    answers = [carousel_answer(slides=[slide("cover")]), carousel_answer()]

    def call(prompt: str, schema: object, **kw: object) -> dict[str, Any]:
        prompts.append(prompt)
        return answers.pop(0)

    d = drafts.write_draft("perfil", TOPIC, RULES, 2, call, CAROUSEL_RULES)
    assert d.passed and d.attempts == 2
    assert "fix them: 6 a 8 slides; Pergunta; Arco; Como funciona." in prompts[1]


def test_a_single_draft_has_no_script() -> None:
    d = drafts.write_draft("perfil", TOPIC, RULES, 1, lambda *a, **k: answer())
    assert d.format == "single" and d.carousel is None


def test_job_makes_carousels_on_the_chosen_weekdays() -> None:
    b = FakeStore()
    b.settings["carousel_weekdays"] = [3]
    b.carousel_rows = CAROUSEL_ROWS
    assert job.run(b, date(2026, 12, 16), call=lambda *a, **k: carousel_answer()) == 1
    row = b.inserted[0]
    assert row["format"] == "carousel" and row["status"] == "draft" and len(row["carousel"]["slides"]) == 7
    # Thursday is not a carousel day: a single image post, no slide rules read
    b2 = FakeStore()
    b2.settings["carousel_weekdays"] = [3]
    assert job.run(b2, date(2026, 12, 17), call=lambda *a, **k: answer()) == 1
    assert b2.inserted[0]["format"] == "single" and b2.inserted[0]["carousel"] is None
