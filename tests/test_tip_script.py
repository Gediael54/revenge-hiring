"""Tip carousels (docs/carousel-engine.md, stages 2-5): contracts, problem sources, tips, script, coherence checks
and the daily job. No network, no Claude: Stack Overflow answers come from recorded fixtures.

The seed rows in tests/fixtures/tip_script/seed/ are dumped from the migration 20261216210000_tip_script.sql applied
on a local Postgres (see the docstring of SEED), so these tests check the real catalogue, templates and rules.
"""
from __future__ import annotations

import json
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest
import requests

from falsos import Resposta, bloquear_rede  # noqa: F401
from test_banco import REST, _banco
from test_content import RULE_ROWS, FakeBanco, answer, carousel_answer, CAROUSEL_ROWS, job_row
from app.modules.content import rules
from app.shared import claude
from vagas.content import coherence, contracts, job, problems, script, tips, topics
from vagas.content.contracts import Problem, Script, Slide, Term, Tip

pytestmark = pytest.mark.usefixtures("bloquear_rede")

FIX = Path(__file__).parent / "fixtures" / "tip_script"
TODAY = date(2026, 12, 16)


def seed(name: str) -> list[dict]:
    """Rows of a seed table, as `select * from public.<name>` returns them after the migrations."""
    return json.loads((FIX / "seed" / f"{name}.json").read_text(encoding="utf-8"))


def fixture(name: str):
    return json.loads((FIX / name).read_text(encoding="utf-8"))


SOURCES = tips.DocSources(seed("doc_sources"))
CATALOGUE = tips.load_tips(seed("tips"), SOURCES)
TEMPLATES = script.load_templates(seed("carousel_templates"))
RULES = coherence.load(seed("tip_rules"))
PHRASES = problems.load_phrases(seed("problem_phrases"))
TIP_PY = Tip.from_dict(fixture("tip-python-tenacity.json"))
TIP_AIR = Tip.from_dict(fixture("tip-airflow-pools.json"))


def dumps(d: dict) -> str:
    return json.dumps(d, ensure_ascii=False, indent=2) + "\n"


def failing(s: dict, rule_rows=None) -> set[str]:
    rs = coherence.load(rule_rows) if rule_rows is not None else RULES
    return {r.id for r in coherence.check(s, rs, SOURCES) if not r.passed}


def good() -> dict:
    return script.template_script(TIP_PY, TEMPLATES).as_dict()


# ---------------------------------------------------------------- contracts
def test_golden_scripts_from_the_tip_fixtures():
    for name, tip in (("python-tenacity", TIP_PY), ("airflow-pools", TIP_AIR)):
        out = script.template_script(tip, TEMPLATES).as_dict()
        assert dumps(out) == (FIX / f"script-{name}.json").read_text(encoding="utf-8")
        assert contracts.contract_errors(out) == []
        assert all(r.passed for r in coherence.check(out, RULES, SOURCES))


def test_same_tip_same_script_byte_for_byte():
    assert dumps(script.template_script(TIP_PY, TEMPLATES).as_dict()) == dumps(good())
    assert script.post_body(TIP_AIR, TEMPLATES) == script.post_body(TIP_AIR, TEMPLATES)


def test_schema_file_is_the_python_schema():
    assert fixture("script.schema.json") == contracts.SCRIPT_SCHEMA
    assert contracts.SCRIPT_SCHEMA["properties"]["slides"]["items"]["properties"]["scene_id"]["enum"] == list(
        contracts.SCENE_IDS)


def test_tip_fixture_round_trip():
    assert Tip.from_dict(TIP_PY.as_dict()) == TIP_PY
    bare = Tip.from_dict({**TIP_PY.as_dict(), "problem": None, "terms": None, "hashtags": None, "style_hint": None})
    assert bare.problem is None and bare.terms == () and bare.style_hint == "sistema"
    assert bare.as_dict()["problem"] is None
    p = Problem("job", "u", "t", "manual_work", 1)
    assert p.as_dict()["tags"] == []


def test_slide_omits_empty_optional_fields_and_keeps_scene_prompt():
    s = Slide("cover", "Capa", "cover")
    assert s.as_dict() == {"kind": "cover", "caption": "Capa", "scene_id": "cover", "terms": []}
    assert Slide("cover", "Capa", "cover", scene_prompt="a stage").as_dict()["scene_prompt"] == "a stage"
    assert "tip" not in Script("T", "sistema", (s,)).as_dict()


@pytest.mark.parametrize("change, error", [
    (lambda d: d.update(extra=1), "unknown field extra"),
    (lambda d: d.pop("slides"), "missing field slides"),
    (lambda d: d.update(version=2), "version"),
    (lambda d: d.update(publication_title=" "), "publication_title is empty"),
    (lambda d: d.update(style_hint="editorial"), "style_hint"),
    (lambda d: d.update(slides=[]), "slides"),
    (lambda d: d["slides"][0].update(kind="turn"), "slide 1: kind"),
    (lambda d: d["slides"][0].update(scene_id="stage"), "slide 1: scene_id"),
    (lambda d: d["slides"][0].update(caption=""), "slide 1: caption"),
    (lambda d: d["slides"][0].update(terms=[{"label": "x"}]), "slide 1: terms"),
    (lambda d: d["slides"][0].update(terms=None), "slide 1: terms"),
    (lambda d: d["slides"][0].update(scene="x"), "slide 1: unknown field scene"),
    (lambda d: d["slides"][4]["code"].pop("language"), "slide 5: code"),
])
def test_contract_errors(change, error):
    d = good()
    change(d)
    assert error in contracts.contract_errors(d)


# ---------------------------------------------------------------- Stack Overflow
class Clock:
    def __init__(self):
        self.now, self.slept = 100.0, []

    def __call__(self):
        return self.now

    def sleep(self, s):
        self.slept.append(s)
        self.now += s


def so_client(answers, calls=None, **kw):
    clock = Clock()
    answers = list(answers)

    def get(url, params):
        if calls is not None:
            calls.append((url, params))
        a = answers.pop(0)
        if isinstance(a, Exception):
            raise a
        return a

    return problems.StackOverflow(get, sleep=clock.sleep, clock=clock, phrases=PHRASES, key="", **kw), clock


def test_stackoverflow_ranking_from_the_recorded_fixture():
    calls = []
    so, _ = so_client([fixture("stackoverflow-python.json")], calls)
    got = so.problems("python", TODAY)
    assert [p.score for p in got] == sorted((p.score for p in got), reverse=True) and len(got) == 30
    assert got[0].ref == "https://stackoverflow.com/questions/80016150/why-is-there-a-list-broadcasting-error-with-but-not-iadd"
    assert got[0].title == 'Why is there a list broadcasting error with "+=" but not "__iadd__"?'
    assert got[0].source == "stackoverflow" and got[0].kind == "misuse" and "cpython" in got[0].tags
    # ties break by question id: 79895110 before 80019790 (15 votes each)
    fifteen = [p.ref.split("/")[4] for p in got if p.score == 15]
    assert fifteen == ["79895110", "80019790"]
    url, params = calls[0]
    assert url == problems.API
    assert params == {"order": "desc", "sort": "votes", "tagged": "python", "accepted": "True",
                      "fromdate": 1765843200, "site": "stackoverflow", "pagesize": 30, "filter": "default"}
    # same fixture, same order
    so2, _ = so_client([fixture("stackoverflow-python.json")])
    assert so2.problems("python", TODAY) == got


def test_stackoverflow_classifies_and_drops_unanswered_or_old_questions():
    since = 1765843200
    items = [
        {"question_id": 3, "title": "Do this manually?", "link": "l3", "score": 1, "tags": [], "creation_date": since,
         "accepted_answer_id": 9},
        {"question_id": 2, "title": "No accepted", "link": "l2", "score": 9, "creation_date": since + 1},
        {"question_id": 1, "title": "Too old", "link": "l1", "score": 9, "creation_date": since - 1,
         "accepted_answer_id": 8},
        {"question_id": 4, "title": "Tie &amp; id", "link": "l4", "score": 1, "creation_date": since + 5,
         "accepted_answer_id": 7},
    ]
    so, _ = so_client([{"items": items}], window_days=365)
    got = so.problems("python", TODAY)
    assert [(p.ref, p.kind, p.title) for p in got] == [("l3", "manual_work", "Do this manually?"),
                                                       ("l4", "misuse", "Tie & id")]


def test_stackoverflow_respects_backoff_and_stops_on_throttle():
    so, clock = so_client([{"items": [], "backoff": 10}, {"items": []},
                           {"error_id": 502, "error_name": "throttle_violation", "error_message": "too many"}])
    assert so.problems("python", TODAY) == []
    assert so.problems("python", TODAY) == [] and clock.slept == [10.0]
    assert so.problems("python", TODAY) == [] and so.throttled
    # throttled: no more calls this run (the answers list is empty, a call would fail)
    assert so.problems("python", TODAY) == []


def test_stackoverflow_other_errors_and_network_failures_give_nothing():
    so, _ = so_client([{"error_id": 400, "error_name": "bad_parameter", "error_message": "tagged"},
                       requests.ConnectionError("down"), ValueError("not json"), {"items": None}])
    assert so.problems("x", TODAY) == [] and not so.throttled
    assert so.problems("x", TODAY) == []
    assert so.problems("x", TODAY) == []
    assert so.problems("x", TODAY) == []


def test_stackoverflow_key_from_the_environment(monkeypatch):
    monkeypatch.setenv("STACKEXCHANGE_KEY", "k123")
    assert problems.StackOverflow(lambda u, p: {}).params("git", TODAY)["key"] == "k123"
    monkeypatch.delenv("STACKEXCHANGE_KEY")
    assert "key" not in problems.StackOverflow(lambda u, p: {}).params("git", TODAY)


def test_stackoverflow_default_getter(monkeypatch):
    seen = []

    def fake_get(url, **kw):
        seen.append((url, kw))
        return Resposta({"items": []}, status_code=400)

    monkeypatch.setattr(problems.requests, "get", fake_get)
    assert problems.StackOverflow(key="").problems("python", TODAY) == []
    assert seen[0][0] == problems.API and seen[0][1]["params"]["tagged"] == "python"
    assert "vagas-dados-bot" in seen[0][1]["headers"]["User-Agent"]


# ---------------------------------------------------------------- jobs, profile, repositories
def test_phrase_rules_load_in_order_and_refuse_unknown_kinds():
    assert PHRASES[0].id == "relatorios_manuais" and PHRASES[0].sources == ("job", "profile")
    rows = [{"id": "b", "position": 2, "pattern": "x", "kind": "misuse", "label": "X", "sources": None},
            {"id": "a", "position": 1, "pattern": "y", "kind": "misuse", "label": "Y", "active": False}]
    assert [p.id for p in problems.load_phrases(rows)] == ["b"]
    with pytest.raises(ValueError, match="unknown problem kind"):
        problems.load_phrases([{"id": "c", "position": 1, "pattern": "z", "kind": "nope", "label": "Z"}])


def test_job_problems_count_jobs_per_phrase():
    jobs = [
        {"id": 7, "url": "https://j/7", "atividades": "Automatizar relatórios manuais do financeiro", "requisitos": None},
        {"id": 3, "url": "https://j/3", "atividades": "", "requisitos": "Experiência com RELATÓRIOS MANUAIS"},
        {"id": 5, "url": "https://j/5", "atividades": "Reduce repetitive tasks", "requisitos": ""},
        {"atividades": "nada aqui"},
    ]
    got = problems.job_problems(jobs, PHRASES)
    assert [(p.title, p.score, p.ref, p.kind) for p in got] == [
        ("Relatórios montados à mão", 2, "https://j/3", "manual_work"),
        ("Rotinas a automatizar", 1, "https://j/7", "manual_work"),
        ("Tarefas repetitivas", 1, "https://j/5", "manual_work"),
    ]
    assert got[0].source == "job" and "airflow" in got[0].tags


def test_profile_problems_from_manual_work_and_achievements():
    structured = {
        "trabalho_manual": ["Atualizo planilhas toda segunda", "Reinicio o servidor na mão", "  ", 3],
        "experiencias": [{"empresa": "Acme", "cargo": "Dev", "conquistas": [
            "Acabei com o deploy manual da equipe", {"acao": "mantinha planilhas de custos", "tecnologias": ["Excel"]}]}],
    }
    got = problems.profile_problems(structured, PHRASES)
    assert [(p.title, p.score, p.ref) for p in got] == [
        ("Controles em planilhas", 2, "perfil_estruturado/trabalho_manual/0"),
        ("Deploy feito à mão", 1, "perfil_estruturado/experiencias/0/conquistas/0"),
        ("Reinicio o servidor na mão", 1, "perfil_estruturado/trabalho_manual/1"),
    ]
    assert got[2].kind == "manual_work" and got[2].tags == ()
    assert problems.profile_problems(None, PHRASES) == []
    assert problems.profile_problems("texto", PHRASES) == []


def test_repo_source_is_off_until_access_is_decided(caplog):
    assert problems.RepoSource().problems("python", TODAY) == []
    assert problems.RepoSource(enabled=True).problems("python", TODAY) == []
    assert "no read access" in caplog.text


def test_focus():
    f = problems.load_focus(seed("content_focus")[0])
    assert f.id == "under_the_hood" and f.hits(["Linux", "Excel", "llm"]) == 2
    assert problems.load_focus(None) is problems.NO_FOCUS
    assert problems.load_focus({"id": "x", "terms": None}).terms == frozenset()


def test_pick_topic_prefers_the_focus_when_a_candidate_is_in_it():
    jobs = [job_row("Power BI", "Linux"), job_row("Power BI", "Linux"), job_row("Power BI")]
    assert topics.pick_topic(jobs, set()).key == "power bi"
    assert topics.pick_topic(jobs, set(), focus=frozenset({"linux", "c"})).key == "linux"
    assert topics.pick_topic(jobs, set(), focus=frozenset({"rust"})).key == "power bi"


def test_post_rules_filter_by_draft():
    rows = [dict(r, applies_to=["single", "story"]) for r in RULE_ROWS]
    rows[0]["applies_to"] = ["single", "story", "tip"]
    assert [r.id for r in rules.load(rows, "tip")] == ["hashtags"]
    assert len(rules.load(rows, "single")) == 8
    assert len(rules.load(RULE_ROWS, "tip")) == 8   # rows without applies_to apply to every draft


# ---------------------------------------------------------------- doc sources and tips
@pytest.mark.parametrize("technology, url, ok", [
    ("python", "https://docs.python.org/3/library/functools.html#functools.cache", True),
    ("Python 3.12", "https://tenacity.readthedocs.io/en/latest/", True),
    ("python", "http://docs.python.org/3/library/functools.html", False),
    ("python", "https://docs.python.org.evil.com/3/library/", False),
    ("python", "https://docs.python.org/2/library/", False),
    ("python", "https://docs.python.org/3/../2/", False),
    ("python", "https://airflow.apache.org/docs/", False),
    ("kotlin", "https://kotlinlang.org/docs/", False),
    ("Claude", "https://platform.claude.com/docs/en/build-with-claude/prompt-caching", True),
])
def test_doc_allow_list(technology, url, ok):
    assert SOURCES.allows(technology, url) is ok


def test_doc_allow_list_base_forms():
    s = tips.DocSources([{"technology": "x", "label": "X", "base_urls": ["https://a.dev/docs", "https://b.dev/"],
                          "stackoverflow_tag": None}, {"technology": "y", "label": "Y", "base_urls": None,
                                                       "active": False}])
    assert s.allows("x", "https://a.dev/docs") and s.allows("x", "https://a.dev/docs/p")
    assert not s.allows("x", "https://a.dev/docsx") and s.allows("x", "https://b.dev/anything")
    assert s.get("x").stackoverflow_tag == "" and s.get("y") is None
    assert tips.doc_host("https://docs.python.org/3/") == "docs.python.org"


def test_catalogue_has_the_seed_tips_and_drops_tips_outside_the_allow_list(caplog):
    assert len(CATALOGUE) == len(seed("tips")) == 11
    rows = [dict(seed("tips")[0], id="z-bad", doc_url="https://example.com/x"),
            dict(seed("tips")[0], id="z-unknown", technology="cobol"),
            dict(seed("tips")[0], id="z-off", active=False),
            dict(seed("tips")[0], id="z-bare", terms=None, hashtags=None, keywords=None, style_hint=None)]
    got = tips.load_tips(rows, SOURCES)
    assert [c.tip.id for c in got] == ["z-bare"] and got[0].tip.style_hint == "sistema"
    assert "z-bad dropped" in caplog.text and "z-unknown dropped" in caplog.text


@pytest.mark.parametrize("entry", CATALOGUE, ids=lambda c: c.tip.id)
def test_every_seed_tip_makes_a_script_that_passes_every_rule(entry):
    s = script.template_script(entry.tip, TEMPLATES).as_dict()
    assert contracts.contract_errors(s) == []
    assert failing(s) == set()
    body = script.post_body(entry.tip, TEMPLATES)
    text_rules = rules.load([dict(r, applies_to=["single", "story", "tip"]) for r in RULE_ROWS
                             if r["id"] in ("hook", "len", "hashtags", "link")], "tip")
    assert all(r.passed for r in rules.check(body, entry.tip.technology_label, text_rules)), body


def test_candidates_by_technology_or_keyword():
    assert {c.tip.id for c in tips.candidates("Airflow", CATALOGUE)} == {"airflow-pools"}
    assert {c.tip.id for c in tips.candidates("LLM", CATALOGUE)} == {"claude-prompt-caching"}
    assert {c.tip.id for c in tips.candidates("Claude", CATALOGUE)} == {"claude-prompt-caching"}
    assert tips.candidates("Power BI", CATALOGUE) == []


def test_select_tip_from_the_recorded_airflow_questions_is_the_tip_fixture():
    so, _ = so_client([fixture("stackoverflow-airflow.json")])
    got = tips.select_tip("airflow", so.problems("airflow", TODAY), CATALOGUE, set())
    assert got == TIP_AIR
    assert got.problem.title == "Airflow DAG run stuck in queued state after being manually triggered"


def test_select_tip_order():
    retry = Problem("stackoverflow", "r", "How to retry a flaky call", "misuse", 4)
    cache = Problem("job", "c", "Rotinas", "manual_work", 9, ("memoize",))
    python = [c for c in CATALOGUE if c.tip.technology == "python"]
    # matched by a problem first, then the strongest problem
    assert tips.select_tip("python", [retry, cache], python, set()).id == "python-functools-cache"
    assert tips.select_tip("python", [retry], python, set()).id == "python-tenacity-retry"
    # a tip used before goes last
    assert tips.select_tip("python", [retry], python, {"python-tenacity-retry"}).problem is None
    # nothing matched: the focus, then the id
    assert tips.select_tip("python", [], python, set()).id == "python-functools-cache"
    focus = problems.Focus("f", frozenset({"chunk"}))
    assert tips.select_tip("python", [], python, set(), focus).id == "python-itertools-batched"
    assert tips.select_tip("cobol", [retry], CATALOGUE, set()) is None


def test_propose_tip_with_claude():
    problem = Problem("stackoverflow", "https://so/1", "How to retry", "misuse", 3)
    a = {k: v for k, v in TIP_PY.as_dict().items() if k in tips.TIP_SCHEMA["required"]}
    calls = []

    def call(prompt, schema, **kw):
        calls.append((prompt, schema, kw))
        return a

    url = "https://tenacity.readthedocs.io/en/latest/"
    got = tips.propose_tip(problem, "python", url, "page text", SOURCES, call)
    assert got.id == "claude-python-@retry" and got.doc_url == url and got.problem == problem
    assert got.terms == TIP_PY.terms and got.feature == TIP_PY.feature
    assert "How to retry" in calls[0][0] and "page text" in calls[0][0] and calls[0][1] is tips.TIP_SCHEMA
    assert calls[0][2] == {"system": tips.TIP_SYSTEM}


def test_propose_tip_refuses_pages_outside_the_allow_list_and_bad_answers():
    problem = Problem("job", "u", "t", "manual_work", 1)
    good_answer = {k: v for k, v in TIP_PY.as_dict().items() if k in tips.TIP_SCHEMA["required"]}

    def never(*a, **k):
        raise AssertionError("Claude must not be called")

    assert tips.propose_tip(problem, "python", "https://example.com/x", "", SOURCES, never) is None
    assert tips.propose_tip(problem, "cobol", "https://docs.python.org/3/", "", SOURCES, never) is None

    def fail(*a, **k):
        raise claude.ClaudeError("down")

    url = "https://docs.python.org/3/"
    assert tips.propose_tip(problem, "python", url, "", SOURCES, fail) is None
    for bad in ({**good_answer, "why": ""}, {**good_answer, "feature_code": "@nope"},
                {**good_answer, "after": good_answer["before"], "feature_code": "for"},
                {**good_answer, "terms": [{"label": "", "term": "x"}]}):
        assert tips.propose_tip(problem, "python", url, "", SOURCES, lambda *a, b=bad, **k: b) is None
    no_lists = {**good_answer, "terms": None, "hashtags": None}
    assert tips.propose_tip(problem, "python", url, "", SOURCES, lambda *a, **k: no_lists).terms == ()


# ---------------------------------------------------------------- coherence: each rule passes and fails
def test_every_rule_passes_on_the_golden_scripts():
    assert failing(good()) == set()
    assert failing(fixture("script-airflow-pools.json")) == set()


def _slides(d, kinds):
    by_kind = {s["kind"]: s for s in d["slides"]}
    d["slides"] = [dict(by_kind[k]) for k in kinds]
    return d


@pytest.mark.parametrize("change, broken", [
    # arc: out of order, an unknown kind, not ending with the question
    (lambda d: _slides(d, ["cover", "fix", "problem", "why", "before_after", "doc", "question"]), {"arc"}),
    (lambda d: d["slides"][2].update(kind="turn"), {"arc", "parts", "scenes"}),
    (lambda d: _slides(d, ["cover", "problem", "why", "fix", "before_after", "question", "doc"]),
     {"arc", "question_last"}),
    (lambda d: _slides(d, ["cover", "problem", "why", "fix", "before_after", "question"]), {"parts", "one_subject"}),
    (lambda d: d.update(slides=d["slides"] * 2), {"slides", "arc", "no_repeats"}),
    (lambda d: d["slides"][6].update(caption="E você, o que ainda faz na mão."), {"question_last"}),
    # one subject: the feature missing on the fix slide; the doc URL from another technology
    (lambda d: d["slides"][3].update(caption="A saída: um decorador que tenta de novo e espera."), {"one_subject"}),
    (lambda d: d["tip"].update(doc_url="https://airflow.apache.org/docs/x"), {"doc_allowed"}),
    (lambda d: d.pop("tip"), {"one_subject", "doc_allowed", "before_after", "title_feature"}),
    # terms: a chip whose term was never said, a chip without its term
    (lambda d: d["slides"][1].update(terms=[{"label": "Espera", "term": "wait_exponential"}]), {"terms"}),
    (lambda d: d["slides"][4].update(terms=[{"label": "Espera", "term": ""}]), {"terms"}),
    # before / after: missing, equal, after without the feature
    (lambda d: d["slides"][4].pop("code"), {"before_after", "terms"}),
    (lambda d: d["slides"][4]["code"].update(after=d["slides"][4]["code"]["before"] + "  "),
     {"before_after", "terms"}),
    (lambda d: d["slides"][4]["code"].update(after="def buscar_vagas():\n    stop_after_attempt wait_exponential"),
     {"before_after"}),
    (lambda d: d["slides"][4]["code"].update(before="x\n" * 12 + "x"), {"code_size"}),
    (lambda d: d["slides"][4]["code"].update(after="@retry " + "x" * 60 + " stop_after_attempt wait_exponential"),
     {"code_size"}),
    # repeats: the why says the problem again with other punctuation and accents
    (lambda d: d["slides"][2].update(caption="Cada chamada instavel ganha seu proprio for try except sleep e contador"),
     {"no_repeats"}),
    # scenes: allowed vocabulary but not for this kind; not in the vocabulary
    (lambda d: d["slides"][0].update(scene_id="doc"), {"scenes"}),
    (lambda d: d["slides"][1].update(scene_id="stage"), {"scenes"}),
    # captions too long
    (lambda d: d["slides"][1].update(caption=" ".join(["palavra"] * 19)), {"caption_words", "caption_chars"}),
    (lambda d: d["slides"][1].update(caption="x" * 96), {"caption_chars"}),
    # publication title
    (lambda d: d.update(publication_title="Curto"), {"title_length", "title_feature"}),
    (lambda d: d.update(publication_title="Pare de escrever laço de nova tentativa na mão"), {"title_feature"}),
    (lambda d: d.update(publication_title="@retry do tenacity " + "x" * 80), {"title_length"}),
])
def test_each_coherence_rule_catches_its_problem(change, broken):
    d = good()
    change(d)
    assert failing(d) == broken


def test_first_kind_is_shared_with_the_story_rules_and_unknown_kinds_fail():
    rows = [{"id": "first", "position": 1, "kind": "first_kind", "params": {"kind": "cover"}, "label": "Capa"},
            {"id": "off", "position": 2, "kind": "first_kind", "params": {"kind": "x"}, "label": "x", "active": False},
            {"id": "p", "position": 3, "kind": "title_max_chars", "params": {"max": 200}, "label": "T", "params2": 1}]
    assert failing(good(), rows) == set()
    assert failing(_slides(good(), ["problem", "cover"]), rows) == {"first"}
    assert coherence.load([{"id": "n", "position": 1, "kind": "one_subject", "label": "L", "params": None}])[0].params == {}
    with pytest.raises(ValueError, match="unknown tip rule kind"):
        coherence.check(good(), [coherence.TipRule("x", "nope", {}, "X")], SOURCES)


def test_arc_on_an_empty_script_and_similarity():
    rows = [r for r in seed("tip_rules") if r["kind"] == "arc_order"]
    assert failing({"publication_title": "x", "slides": []}, rows) == {"arc"}
    assert coherence.similarity("Pare já!", "pare ja") == 1.0
    assert coherence.similarity("abc", "xyz") == 0.0


# ---------------------------------------------------------------- templates and the script writer
def test_templates_need_every_kind():
    rows = [r for r in seed("carousel_templates") if r["kind"] not in ("doc", "post_hook")]
    with pytest.raises(ValueError, match="without: doc, post_hook"):
        script.load_templates(rows)
    off = [dict(r, active=False) if r["kind"] == "why" else r for r in seed("carousel_templates")]
    with pytest.raises(ValueError, match="without: why"):
        script.load_templates(off)


def test_fill_refuses_unknown_slots():
    with pytest.raises(ValueError, match="unknown slot"):
        script.fill("Use {nope}", TIP_PY)
    with pytest.raises(ValueError, match="unknown slot"):
        script.fill("Use {0}", TIP_PY)
    assert script.fill("{feature_code} em {doc_host}", TIP_PY) == "@retry em tenacity.readthedocs.io"


def test_post_body_is_the_hook_and_the_hashtags():
    assert script.post_body(TIP_AIR, TEMPLATES) == (
        "Você ainda precisa limitar na mão quantas tarefas usam o banco? Deslize e veja a saída: pools do Airflow."
        "\n\n#airflow #engenhariadedados #dataengineering")
    assert script.post_body(replace(TIP_AIR, hashtags=("#", "")), TEMPLATES).endswith("pools do Airflow.")


def claude_answer(**kw) -> dict:
    d = good()
    out = {"publication_title": d["publication_title"],
           "slides": [{k: v for k, v in s.items() if k != "code"} for s in d["slides"]]}
    out.update(kw)
    return out


def test_claude_script_checked_and_kept():
    calls = []

    def call(prompt, schema, **kw):
        calls.append((prompt, schema, kw))
        a = claude_answer()
        a["slides"][1]["caption"] = "Cada serviço instável ganha um laço com sleep e contador."
        return a

    d = script.write_script(TIP_PY, TEMPLATES, RULES, SOURCES, 2, call)
    assert d.passed and d.source == "claude" and d.attempts == 1
    assert d.script["slides"][1]["caption"] == "Cada serviço instável ganha um laço com sleep e contador."
    # the code and the subject come from the Tip, not from Claude
    assert d.script["slides"][4]["code"] == good()["slides"][4]["code"] and d.script["tip"] == good()["tip"]
    prompt, schema, kw = calls[0]
    assert schema is script.CLAUDE_SCHEMA and kw == {"system": script.SYSTEM}
    assert "@retry do tenacity" in prompt and "- Legendas de até 95 caracteres" in prompt and "fix them" not in prompt


def test_claude_raising_falls_back_to_the_template():
    def fail(*a, **k):
        raise claude.ClaudeError("fora do ar")

    d = script.write_script(TIP_PY, TEMPLATES, RULES, SOURCES, 3, fail)
    assert d.source == "template" and d.attempts == 1 and d.passed and d.script == good()


def test_claude_breaking_rules_is_retried_with_the_rule_named_then_the_template():
    prompts = []

    def call(prompt, schema, **kw):
        prompts.append(prompt)
        return claude_answer(publication_title="Curto")

    d = script.write_script(TIP_PY, TEMPLATES, RULES, SOURCES, 2, call)
    assert d.source == "template" and d.attempts == 2 and d.passed and d.script == good()
    assert "fix them: Título de 20 a 90 caracteres; O título nomeia o recurso." in prompts[1]


def test_claude_fixed_on_the_second_try():
    answers = [claude_answer(slides=[]), claude_answer()]
    d = script.write_script(TIP_PY, TEMPLATES, RULES, SOURCES, 3, lambda *a, **k: answers.pop(0))
    assert d.source == "claude" and d.attempts == 2 and d.passed


def test_from_answer_tolerates_missing_fields():
    s = script.from_answer({"slides": [{"kind": " before_after ", "terms": [{}]}, {}]}, TIP_PY)
    assert s.publication_title == "" and s.slides[0].code is not None and s.slides[0].terms == (Term("", ""),)
    assert s.slides[1] == Slide("", "", "", (), None)


def test_without_claude_the_template_is_used():
    d = script.write_script(TIP_PY, TEMPLATES, RULES, SOURCES, 2)
    assert d.source == "template" and d.attempts == 0 and d.script == good()


# ---------------------------------------------------------------- daily job
class TipBanco(FakeBanco):
    def __init__(self, used=(), focus_id=None, **kw):
        super().__init__(**kw)
        self.settings.update(carousel_weekdays=[3], carousel_script="tip", tip_script_claude=False,
                             stackoverflow_enabled=True, stackoverflow_window_days=365, stackoverflow_page_size=30,
                             repo_problems_enabled=False)
        self.used = set(used)
        for p in self.profiles:
            p["content_focus_id"] = focus_id

    def post_rules(self):
        rows = [dict(r, applies_to=["single", "story"]) for r in RULE_ROWS]
        for r in rows:
            if r["id"] in ("hook", "len", "hashtags", "link"):
                r["applies_to"] = ["single", "story", "tip"]
        return rows

    def carousel_rules(self):
        return CAROUSEL_ROWS

    def doc_sources(self):
        return seed("doc_sources")

    def tips(self):
        return seed("tips")

    def carousel_templates(self):
        return seed("carousel_templates")

    def tip_rules(self):
        return seed("tip_rules")

    def problem_phrases(self):
        return seed("problem_phrases")

    def content_focus(self):
        return seed("content_focus")

    def used_tips(self, pid):
        return self.used


def airflow_so():
    so, _ = so_client([fixture("stackoverflow-airflow.json")])
    return so


def test_job_makes_a_tip_carousel_without_ai():
    b = TipBanco()
    n = job.run(b, TODAY, call=lambda *a, **k: pytest.fail("no Claude on the template path"), stackoverflow=airflow_so())
    assert n == 1
    row = b.inserted[0]
    assert row["status"] == "draft" and row["format"] == "carousel" and row["tip_id"] == "airflow-pools"
    assert row["carousel"] == fixture("script-airflow-pools.json")
    assert row["title"] == "Pare de limitar na mão quantas tarefas usam o banco: use pools do Airflow"
    assert row["body"] == script.post_body(TIP_AIR, TEMPLATES)
    assert [r["id"] for r in row["rule_results"]][:4] == ["hook", "len", "hashtags", "link"]
    assert all(r["passed"] for r in row["rule_results"]) and len(row["rule_results"]) == 4 + len(RULES)


def test_job_tip_carousel_when_claude_fails_is_the_template_stored_as_draft():
    b = TipBanco()
    b.settings["tip_script_claude"] = True

    def fail(*a, **k):
        raise claude.ClaudeError("fora do ar")

    assert job.run(b, TODAY, call=fail, stackoverflow=airflow_so()) == 1
    assert b.inserted[0]["status"] == "draft" and b.inserted[0]["carousel"] == fixture("script-airflow-pools.json")


def test_job_tip_carousel_status_rejected_when_the_template_breaks_a_rule():
    b = TipBanco()
    b.tip_rules = lambda: [{"id": "t", "position": 1, "kind": "title_max_chars", "params": {"max": 10}, "label": "T"}]
    assert job.run(b, TODAY, call=None, stackoverflow=airflow_so()) == 1
    assert b.inserted[0]["status"] == "rejected"


def test_job_without_a_tip_for_the_topic_makes_the_story_carousel():
    b = TipBanco(jobs={"p1": [job_row("Power BI"), job_row("Power BI")]})
    assert job.run(b, TODAY, call=lambda *a, **k: carousel_answer(), stackoverflow=airflow_so()) == 1
    row = b.inserted[0]
    assert row["format"] == "carousel" and "metaphor" in row["carousel"] and "tip_id" not in row


def test_job_uses_focus_jobs_profile_and_skips_stackoverflow_when_off(caplog):
    jobs = {"p1": [dict(job_row("Linux", "Python"), id=1, url="https://j/1", atividades="Tarefas repetitivas com cron"),
                   job_row("Linux", "Python")]}
    b = TipBanco(jobs=jobs, focus_id="under_the_hood")
    b.settings.update(stackoverflow_enabled=False, repo_problems_enabled=True)
    b.profiles[0]["perfil_estruturado"] = {"trabalho_manual": ["Confiro na mão se o cron rodou duas vezes"]}
    assert job.run(b, TODAY, call=None) == 1
    row = b.inserted[0]
    # Linux and Python tie on demand and both are in the focus: the name decides; the profile's manual-work entry
    # (it names cron) is the Problem of the tip
    assert row["topic_key"] == "linux" and row["tip_id"] == "linux-flock"
    assert row["carousel"]["tip"]["problem_ref"] == "perfil_estruturado/trabalho_manual/0"
    assert "no read access" in caplog.text


def test_job_tip_used_before_and_the_default_stackoverflow_client():
    b = TipBanco(used={"airflow-pools"})
    b.settings["stackoverflow_enabled"] = True
    ctx = job.TipContext.load(b, b.settings, call=None, stackoverflow=None)
    assert isinstance(ctx.stackoverflow, problems.StackOverflow) and ctx.stackoverflow.page_size == 30
    assert ctx.claude is None and ctx.max_attempts == 2
    # Stack Overflow tag from the topic's technology; with no doc source for it, the first candidate's technology
    ctx.stackoverflow = airflow_so()
    topic = topics.Topic("airflow", "Airflow", 2, 2, None)
    assert ctx.find_tip(topic, [], None, {"airflow-pools"}, problems.NO_FOCUS, TODAY).id == "airflow-pools"
    ctx.stackoverflow, _ = so_client([fixture("stackoverflow-python.json")])
    ia = topics.Topic("ia", "IA", 2, 2, None)
    assert ctx.find_tip(ia, [], None, set(), problems.NO_FOCUS, TODAY).id == "claude-prompt-caching"
    no_tag = job.TipContext.load(b, b.settings, call=None, stackoverflow=None)
    no_tag.sources.by_key["anthropic claude"] = replace(no_tag.sources.by_key["anthropic claude"], stackoverflow_tag="")
    no_tag.stackoverflow = None
    assert no_tag.find_tip(ia, [], None, set(), problems.NO_FOCUS, TODAY).id == "claude-prompt-caching"


def test_job_story_setting_keeps_the_story_carousel():
    b = TipBanco()
    b.settings["carousel_script"] = "story"
    assert job.run(b, TODAY, call=lambda *a, **k: carousel_answer()) == 1
    assert "metaphor" in b.inserted[0]["carousel"]


def test_job_single_post_days_use_the_single_rules():
    b = TipBanco()
    assert job.run(b, date(2026, 12, 17), call=lambda *a, **k: answer()) == 1
    assert b.inserted[0]["format"] == "single"


# ---------------------------------------------------------------- database access
def test_banco_reads_the_tip_tables():
    rows = [{"x": 1}]
    b, s = _banco(*[Resposta(rows) for _ in range(6)], Resposta([{"tip_id": "a"}, {"tip_id": "b"}]))
    assert b.doc_sources() == rows and b.tips() == rows and b.carousel_templates() == rows
    assert b.tip_rules() == rows and b.problem_phrases() == rows and b.content_focus() == rows
    assert b.used_tips("p1") == {"a", "b"}
    tables = [c["url"].rsplit("/", 1)[1] for c in s.chamadas]
    assert tables == ["doc_sources", "tips", "carousel_templates", "tip_rules", "problem_phrases", "content_focus",
                      "posts"]
    assert s.chamadas[-1]["params"] == {"perfil_id": "eq.p1", "tip_id": "not.is.null", "select": "tip_id"}
    assert s.chamadas[0]["url"] == f"{REST}/doc_sources"
