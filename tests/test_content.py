"""Content module: topic picker, post rules, draft writer and the daily job. No network, no Claude."""
from __future__ import annotations

import runpy
from datetime import date

import pytest

from falsos import Resposta, bloquear_rede, perfil_estruturado  # noqa: F401
from test_banco import REST, _banco
from vagas import llm
from vagas.content import drafts, job, rules, topics
from vagas.content.rules import PostRule
from vagas.content.topics import Topic, pick_topic

pytestmark = pytest.mark.usefixtures("bloquear_rede")

RULE_ROWS = [
    {"id": "hashtags", "position": 70, "kind": "hashtag_count", "params": {"min": 3, "max": 5}, "label": "3 a 5 hashtags"},
    {"id": "hook", "position": 10, "kind": "hook_max_chars", "params": {"lines": 2, "max": 210}, "label": "Gancho"},
    {"id": "topic", "position": 20, "kind": "mentions_topic", "params": {}, "label": "Fala do tema"},
    {"id": "len", "position": 30, "kind": "max_chars", "params": {"max": 1300}, "label": "Até 1.300"},
    {"id": "par", "position": 40, "kind": "paragraph_max_chars", "params": {"max": 280}, "label": "Parágrafos curtos"},
    {"id": "num", "position": 50, "kind": "number_or_lesson", "params": {"lesson_words": ["aprendi", "lição"]},
     "label": "Número ou lição"},
    {"id": "q", "position": 60, "kind": "ends_with_question", "params": {}, "label": "Pergunta no fim"},
    {"id": "link", "position": 80, "kind": "no_links", "params": {}, "label": "Sem link"},
    {"id": "off", "position": 90, "kind": "no_links", "params": {}, "label": "Desligada", "active": False},
]
RULES = rules.load(RULE_ROWS)

GOOD = (
    "Reduzi uma carga de 12 h para 11 min com Airflow.\nE não foi trocando de ferramenta.\n\n"
    "O segredo foi carga incremental.\n\nVocê já mediu quanto tempo suas cargas perdem?\n\n#dados #airflow #python"
)


def job_row(*skills):
    """A job row; each skill is "Name" (the profile has it) or "-Name" (it does not)."""
    return {"competencias_vaga": [{"nome": s.lstrip("-"), "tem": not s.startswith("-")} for s in skills]}


# ---------------------------------------------------------------- topics
def test_pick_topic_most_asked_skill_the_profile_has():
    jobs = [job_row("Python", "-Kafka", "Airflow"), job_row("python", "-Kafka"), job_row("-Kafka", "Airflow"),
            job_row("Python 3.11"), {"competencias_vaga": None}, {"competencias_vaga": [{"nome": " "}, "x"]}]
    t = pick_topic(jobs, used=set())
    assert (t.key, t.label, t.jobs, t.total) == ("python", "Python", 3, 4)
    assert t.percent == 75 and t.share == 0.75
    # Kafka is the most asked, but the profile does not have it; it still shows in the chart
    assert [s["label"] for s in t.stats] == ["Kafka", "Python", "Airflow"]
    assert t.stats[0]["share"] == 0.75
    assert t.subtitle == "Pedido em 75% das vagas recentes"


def test_pick_topic_skips_recent_topics_and_breaks_ties_by_story_then_name():
    jobs = [job_row("Python", "Airflow", "Zeta"), job_row("Python", "Airflow", "Zeta")]
    # Python used recently; Airflow and Zeta tie; Airflow has a story in the profile
    t = pick_topic(jobs, used={"python"}, structured=perfil_estruturado())
    assert t.key == "airflow"
    assert t.story is not None and "Airflow" in t.story["texto"]
    t2 = pick_topic(jobs, used={"python"}, structured=None)
    assert t2.key == "airflow" and t2.story is None  # alphabetical without stories


def test_pick_topic_chosen_skill_enters_the_chart_when_outside_the_top():
    jobs = [job_row("-A", "-B", "-C", "-D", "-E", "Z"), job_row("-A", "-B", "-C", "-D", "-E")]
    t = pick_topic(jobs, used=set())
    assert t.label == "Z"
    assert [s["label"] for s in t.stats] == ["A", "B", "C", "D", "Z"]


def test_pick_topic_none_without_jobs_or_candidates():
    assert pick_topic([], set()) is None
    assert pick_topic([job_row("-Kafka")], set()) is None
    assert pick_topic([job_row("Python")], {"python"}) is None


def test_find_story_by_tag_or_text():
    p = {"experiencias": [{"empresa": "Acme", "cargo": "Dev", "conquistas": [
        "Migrei relatórios para o dbt e cortei 3 h por dia",
        {"acao": "criei pipelines", "resultado": "menos falhas", "tecnologias": ["Apache Airflow"]},
    ]}]}
    assert topics.find_story(p, "Airflow") == {"empresa": "Acme", "cargo": "Dev",
                                              "texto": "criei pipelines menos falhas Apache Airflow"}
    assert topics.find_story(p, "dbt")["texto"].startswith("Migrei")
    assert topics.find_story(p, "Kafka") is None
    assert topics.find_story(None, "Kafka") is None


def test_reasons_chips():
    story = {"empresa": "Acme", "cargo": "Dev", "texto": "x"}
    t = Topic("python", "Python", 3, 10, story)
    assert t.reasons(14, 30) == ["Pedida em 3 de 10 vagas (30%)", "Vagas dos últimos 14 dias",
                                 "Você tem história em Acme", "Sem repetir há 30 dias"]
    assert Topic("python", "Python", 3, 10, None).reasons(7, 0)[2:] == ["Está no seu perfil"]
    assert Topic("python", "Python", 3, 10, {"empresa": "", "cargo": "", "texto": "x"}).reasons(7, 0)[2] == "Está no seu perfil"


# ---------------------------------------------------------------- rules
def test_load_orders_and_drops_inactive():
    assert [r.id for r in RULES] == ["hook", "topic", "len", "par", "num", "q", "hashtags", "link"]
    assert rules.load([{"id": "x", "position": 1, "kind": "no_links", "label": "L", "params": None}])[0].params == {}


def test_good_post_passes_every_rule():
    assert all(r.passed for r in rules.check(GOOD, "Airflow", RULES))
    assert rules.check(GOOD, "Airflow", RULES)[0].as_row() == {"id": "hook", "label": "Gancho", "passed": True}


@pytest.mark.parametrize("text, broken", [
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
])
def test_each_rule_catches_its_problem(text, broken):
    assert {r.id for r in rules.check(text, "Airflow", RULES) if not r.passed} == broken


def test_unknown_rule_kind_is_an_error():
    with pytest.raises(ValueError, match="unknown post rule kind"):
        rules.check("x", "y", [PostRule("x", "nope", {}, "X")])


# ---------------------------------------------------------------- drafts
TOPIC = Topic("airflow", "Airflow", 6, 20, {"empresa": "Acme", "cargo": "Dev", "texto": "reduzi a carga de 12 h"})


def answer(body=GOOD.rsplit("\n\n", 1)[0], title="Carga de 12 h para 11 min", tags=("dados", "#airflow", "Python!")):
    return {"title": title, "body": body, "hashtags": list(tags)}


def test_assemble_adds_hashtags_and_cuts_the_title():
    title, full = drafts.assemble(answer(title="  " + "t" * 70, tags=("dados", "#dados", "#", "big data")))
    assert title == "t" * 59 + "…"
    assert full.endswith("\n\n#dados #bigdata")
    assert drafts.assemble({"title": "T", "body": " corpo ", "hashtags": None}) == ("T", "corpo")


def test_prompt_has_topic_story_rules_and_feedback():
    p = drafts.prompt("Perfil da pessoa", TOPIC, RULES, ["Gancho"])
    assert "Topic of the post: Airflow." in p and "6 of the 20" in p and "(30%)" in p
    assert "reduzi a carga de 12 h" in p and "- Sem link" in p and "Perfil da pessoa" in p
    assert p.endswith("fix them: Gancho.")
    no_story = drafts.prompt("x", Topic("a", "A", 1, 1, None), [], [])
    assert "no specific story" in no_story and "fix them" not in no_story


def test_write_draft_first_try():
    calls = []

    def call(prompt, schema, **kw):
        calls.append((prompt, schema, kw))
        return answer()

    d = drafts.write_draft("perfil", TOPIC, RULES, 2, call)
    assert d.passed and d.attempts == 1 and d.title == "Carga de 12 h para 11 min"
    assert calls[0][1] is drafts.SCHEMA and calls[0][2] == {"sistema": drafts.SYSTEM}


def test_write_draft_retries_with_the_broken_rules_then_gives_up():
    prompts = []

    def call(prompt, schema, **kw):
        prompts.append(prompt)
        return answer(body="Sem tema aqui 1?", title="")

    d = drafts.write_draft("perfil", TOPIC, RULES, 2, call)
    assert not d.passed and d.attempts == 2 and d.title == "Airflow"
    assert "fix them: Fala do tema" in prompts[1]


def test_write_draft_fixed_on_second_try():
    answers = [answer(body="Sem tema 1?"), answer()]
    d = drafts.write_draft("perfil", TOPIC, RULES, 3, lambda *a, **k: answers.pop(0))
    assert d.passed and d.attempts == 2


# ---------------------------------------------------------------- daily job
class FakeBanco:
    def __init__(self, enabled=True, profiles=None, existing=(), jobs=None):
        self.settings = {"daily_drafts_enabled": enabled, "jobs_window_days": 14, "no_repeat_days": 30,
                         "min_jobs": 2, "max_attempts": 2}
        self.profiles = profiles if profiles is not None else [
            {"id": "p1", "nome": "Ana", "perfil": "texto", "perfil_estruturado": None}]
        self.existing = set(existing)
        self.jobs = jobs if jobs is not None else {"p1": [job_row("Airflow"), job_row("Airflow")]}
        self.inserted, self.asked = [], []

    def post_settings(self):
        return self.settings

    def post_rules(self):
        return RULE_ROWS

    def perfis_ativos(self):
        return self.profiles

    def has_post(self, pid, day):
        return pid in self.existing

    def recent_matching_jobs(self, pid, since):
        self.asked.append(("jobs", pid, since))
        return self.jobs.get(pid, [])

    def recent_topics(self, pid, since):
        self.asked.append(("topics", pid, since))
        return set()

    def insert_post(self, row):
        self.inserted.append(row)


def test_job_off_by_default_does_nothing():
    b = FakeBanco(enabled=False)
    assert job.run(b, date(2026, 12, 16), call=lambda *a, **k: pytest.fail("no Claude when off")) == 0
    assert b.inserted == []


def test_job_creates_one_draft_per_profile():
    profiles = [{"id": "p1", "nome": "Ana", "perfil": None, "perfil_estruturado": None},
                {"id": "p2", "nome": "Bia", "perfil": "x"}, {"id": "p3", "nome": "Caio", "perfil": "x"},
                {"id": "p4", "nome": "Duda", "perfil": "x"}]
    jobs = {"p1": [job_row("Airflow"), job_row("Airflow")], "p3": [job_row("Airflow")],
            "p4": [job_row("Airflow"), job_row("Airflow")]}
    b = FakeBanco(profiles=profiles, existing={"p2"}, jobs=jobs)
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


def test_job_skips_profile_when_claude_fails():
    def fail(*a, **k):
        raise llm.ErroLLM("fora do ar")

    b = FakeBanco()
    assert job.run(b, date(2026, 12, 16), call=fail) == 0 and b.inserted == []


def test_job_default_day_is_today(monkeypatch):
    b = FakeBanco(enabled=False)
    assert job.run(b) == 0


def test_main_runs_against_the_database(monkeypatch):
    import vagas.banco

    seen = []
    monkeypatch.setattr(vagas.banco, "Banco", lambda: "banco")
    monkeypatch.setattr(job, "run", lambda banco: seen.append(banco) or 3)
    assert job.main() == 0 and seen == ["banco"]


def test_module_entry_point(monkeypatch):
    monkeypatch.setattr(job, "main", lambda: 0)
    with pytest.raises(SystemExit) as e:
        runpy.run_module("vagas.content", run_name="__main__")
    assert e.value.code == 0


# ---------------------------------------------------------------- database access
def test_banco_post_queries():
    b, s = _banco(Resposta([{"daily_drafts_enabled": False}]), Resposta(RULE_ROWS), Resposta([{"id": 1}]),
                  Resposta([]), Resposta([job_row("x")]), Resposta([{"topic_key": "python"}]), Resposta(None))
    day = date(2026, 12, 16)
    assert b.post_settings() == {"daily_drafts_enabled": False}
    assert b.post_rules() == RULE_ROWS
    assert b.has_post("p1", day) is True
    assert b.has_post("p1", day) is False
    assert b.recent_matching_jobs("p1", day) == [job_row("x")]
    assert b.recent_topics("p1", day) == {"python"}
    b.insert_post({"perfil_id": "p1"})
    urls = [(c["metodo"], c["url"]) for c in s.chamadas]
    assert urls[0] == ("GET", f"{REST}/post_settings") and urls[-1] == ("POST", f"{REST}/posts")
    assert s.chamadas[2]["params"]["created_on"] == "eq.2026-12-16"
    assert s.chamadas[4]["params"] == {"perfil_id": "eq.p1", "aderente": "eq.true", "coletada_em": "gte.2026-12-16",
                                       "select": "competencias_vaga"}
    assert s.chamadas[-1]["json"] == {"perfil_id": "p1"}


def test_a_skill_named_twice_in_a_job_counts_once():
    t = pick_topic([job_row("Python", "python 3.12"), job_row("-Go")], set())
    assert (t.jobs, t.total) == (1, 2)
