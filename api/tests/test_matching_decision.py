"""The match decision (app.modules.matching): score, eliminatory rules and the rule that decided."""

import dataclasses

from app.modules import matching
from app.modules.matching import decision

from .engine_samples import EN_JOB, PT_JOB, decide, job, profile, score_job, score_of
from .rules_samples import track_rules

# ---------------- score ----------------


def test_pt_data_job_matches_with_high_score() -> None:
    ok, score, reason = score_job(job("Engenheiro(a) de Dados Pleno", PT_JOB), profile())
    assert ok and score >= 70
    assert reason.startswith(f"Nota {score}/100: título na área do perfil;")
    assert "(Python, SQL, Airflow" in reason


def test_en_ai_job_matches() -> None:
    ok, score, _ = score_job(job("Senior AI Engineer", EN_JOB), profile({"salario_minimo": 0}))
    assert ok and score >= 50


def test_unrelated_job_falls_below_threshold() -> None:
    text = "Requisitos:\n- React, TypeScript e Next.js\n- Figma\n- Tailwind"
    ok, score, reason = score_job(job("Desenvolvedor Front-end", text), profile())
    assert not ok and score < matching.DEFAULT_THRESHOLD
    assert "não quer (front-end)" in reason


def test_unwanted_through_catalog_titles_in_a_long_preference() -> None:
    # "Analista de Dados/BI focado em dashboards" names a catalog title; the job title is that title
    ok, _, reason = score_job(job("Analista de Dados", "Requisitos:\n- Power BI\n- SQL"), profile())
    assert "não quer (Analista de Dados/BI focado em dashboards)" in reason
    assert not ok


def test_threshold_is_configurable() -> None:
    java = job("Desenvolvedor Java", "Requisitos:\n- Java 17\n- Spring Boot\n- Kafka\n- RabbitMQ")
    _, score, _ = score_job(java, profile())
    assert score is not None
    assert score_job(java, profile(), threshold=score + 1)[0] is False
    assert score_job(java, profile(), threshold=0)[0] is True


def test_unknown_title_gets_neutral_family_points_without_track_rules() -> None:
    ok, _, reason = score_job(job("Vaga de tecnologia", ""), profile())
    assert ok and "título fora do catálogo" in reason


def test_neighbor_and_unrelated_title_families() -> None:
    backend_only = profile(
        {"cargos": "Desenvolvedor Backend"},
        structured={
            "experiencias": [{"cargo": "Desenvolvedor Backend", "conquistas": ["APIs em Java"]}],
            "skills": [{"categoria": "", "itens": "Java"}],
        },
    )
    assert "área vizinha" in score_job(job("Engenheiro DevOps", "Requisitos:\n- Java"), backend_only)[2]
    assert (
        "fora das áreas do perfil"
        in score_job(job("Prompt Engineer", "Requisitos:\n- Python"), backend_only)[2]
    )


# ---------------- eliminatory rules ----------------


def test_work_mode_outside_accepted_is_eliminatory_only_when_stated() -> None:
    hybrid = job("Engenheiro de Dados", "Modelo híbrido, 2x por semana. " + PT_JOB.replace("100% remoto", ""))
    ok, _, reason = score_job(hybrid, profile())
    assert not ok and reason == "Modalidade Híbrido fora das aceitas (Remoto)."
    silent = job("Engenheiro de Dados", "Requisitos:\n- Python e SQL")
    assert score_job(silent, profile())[0] is True


def test_salary_ceiling_below_minimum_is_eliminatory() -> None:
    low = job("Engenheiro de Dados", "Requisitos:\n- Python\nSalário: R$ 3.000 a R$ 4.500 por mês")
    ok, _, reason = score_job(low, profile({"salario_minimo": 8000}))
    assert (
        not ok and reason == "Salário informado (R$ 3.000 a R$ 4.500 por mês) abaixo do mínimo de R$ 8.000."
    )
    # the ceiling counts: a range that reaches the minimum stays
    assert score_job(low, profile({"salario_minimo": 4500}))[0] is True
    assert score_job(low, profile({"salario_minimo": 0}))[0] is True


def test_abroad_only_and_closed_jobs_are_eliminatory() -> None:
    abroad = job("Data Engineer", "Requirements\n- Python\nCandidates must be located in the US.")
    assert (
        score_job(abroad, profile())[2] == "A vaga exige morar ou ter autorização de trabalho fora do Brasil."
    )
    closed = job("Engenheiro de Dados", "Esta vaga foi encerrada. Requisitos: Python")
    assert score_job(closed, profile())[2] == "A vaga está encerrada."


def test_text_only_profile_uses_catalog_keywords_of_the_text() -> None:
    p = profile(structured=None, text="Engenheira de dados: Python, SQL, Airflow, dbt.")
    ok, _, reason = score_job(job("Engenheiro de Dados", PT_JOB), p)
    assert ok and "Airflow" in reason


# ---------------- text helpers ----------------


# ---------------- track rules (synthetic rules from tests/falsos.py) ----------------


def test_with_track_rules_the_job_track_must_be_wanted_or_a_neighbor() -> None:
    rules = track_rules()
    back = profile({"cargos": "Backend Developer", "nao_quero": ""})
    ok, _, reason = score_job(job("Nurse", ""), back, tracks=rules)
    assert not ok and reason == "Frente Other, fora das que o perfil procura (Back)."
    assert score_job(job("Full-stack Engineer", "Requisitos:\n- Python"), back, tracks=rules)[0]  # neighbor
    assert score_job(
        job("Data Engineer", "Requisitos:\n- Python"), profile({"cargos": "", "nao_quero": ""}), tracks=rules
    )[0]


def test_what_the_profile_does_not_want_blocks_by_the_main_track() -> None:
    rules = track_rules()
    no_front = profile({"cargos": "Backend Developer", "nao_quero": "front-end, AI"})
    ok, _, reason = score_job(job("React Developer", "Requisitos:\n- React"), no_front, tracks=rules)
    assert not ok and reason == "Frente Front, que o perfil não quer."
    # a note in the title names the specialty: "(Analytics)" makes it BI work for someone who does not want BI
    no_bi = profile({"cargos": "Backend Developer", "nao_quero": "BI"})
    assert not score_job(job("Backend Developer (Analytics)", "Requisitos:\n- Python"), no_bi, tracks=rules)[
        0
    ]
    assert (
        decide(job("Software Engineer [react]", "Requisitos:\n- Python"), no_front, tracks=rules).rule
        == "unwanted_track"
    )
    # a note that names no track, or "(a)", changes nothing
    assert decide(job("Software Engineer (Remoto)", "Requisitos:\n- Python"), no_front, tracks=rules).is_match
    assert decide(job("Desenvolvedor(a) Backend", "Requisitos:\n- Python"), no_bi, tracks=rules).is_match


# ---------------- named rules ----------------


def test_each_decision_names_the_rule_that_made_it() -> None:
    p = profile()
    assert decide(job("Engenheiro de Dados", PT_JOB), p).rule == "match"
    assert (
        decide(job("Engenheiro de Dados", "Esta vaga foi encerrada. Requisitos: Python"), p).rule == "closed"
    )
    abroad = job("Data Engineer", "Requirements\n- Python\nCandidates must be located in the US.")
    assert decide(abroad, p).rule == "abroad"
    low = job("Engenheiro de Dados", "Requisitos:\n- Python\nSalário: R$ 3.000 a R$ 4.500 por mês")
    assert decide(low, p).rule == "salary"
    assert decide(job("Desenvolvedor Front-end", "Requisitos:\n- React"), p).rule == "unwanted_title"
    assert decide(job("Vaga de tecnologia", ""), p, threshold=100).rule == "score"
    assert set(matching.RULE_LABELS) >= {name for name, _ in decision.RULES} | {
        "score",
        "match",
        "related_track",
    }


def test_the_first_rule_the_job_fails_is_the_reason() -> None:
    closed_and_abroad = job("Data Engineer", "This position is closed. Candidates must be located in the US.")
    assert decide(closed_and_abroad, profile()).rule == "closed"


def test_a_job_only_near_the_wanted_tracks_matches_with_fewer_points() -> None:
    rules = track_rules()
    data = profile({"cargos": "Data Engineer", "nao_quero": ""})
    ai_job = job("Senior AI Specialist", "Requisitos:\n- Python\n- SQL")
    with_rules = decide(ai_job, data, tracks=rules)
    no_penalty = decide(ai_job, data, tracks=dataclasses.replace(rules, related_penalty=0))
    assert with_rules.is_match and with_rules.rule == "related_track"
    assert with_rules.score == max(0, score_of(no_penalty) - 15)
    assert "título em área próxima" not in decide(ai_job, data).reason  # without rules nothing is near
    # the penalty only ranks: a job right at the threshold before it still matches
    assert decide(ai_job, data, threshold=score_of(no_penalty), tracks=rules).is_match
    assert "função próxima de Data" in with_rules.reason


def test_only_the_main_track_makes_a_job_near() -> None:
    """A track the title names on the side ("(AI)") does not make a full stack job near a data profile."""
    rules = track_rules()
    data = profile({"cargos": "Data Engineer", "nao_quero": ""})
    side = decide(job("Full Stack Engineer (AI)", "Requisitos:\n- Python\n- SQL"), data, tracks=rules)
    assert not side.is_match and side.rule == "track"
    # the same AI work as the main track is still near
    ai_job = job("AI Engineer", "Requisitos:\n- Python\n- SQL")
    assert decide(ai_job, data, tracks=rules).rule == "related_track"


def test_without_a_structured_profile_the_score_alone_rules_nothing_out() -> None:
    text_only = profile(structured=None, text="Engenheira de dados: Python, SQL.")
    d = decide(job("Engenheiro de Dados", "Requisitos:\n- Scala\n- Spark"), text_only, threshold=100)
    assert d.is_match and d.rule == "match" and score_of(d) < 100
    assert (
        decide(job("Engenheiro de Dados", "Requisitos:\n- Scala\n- Spark"), profile(), threshold=100).rule
        == "score"
    )
