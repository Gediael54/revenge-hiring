"""The resume and the "about me" the engines write for a collected job, and its skills (have or missing)."""

import re
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import Any

from app.modules import profiles as prof
from app.modules.collection import JobAd
from app.modules.enrichment.engines import (
    build_resume,
    extract_fields,
    job_skills,
    skill_match,
    write_about_me,
)
from app.modules.resumes import pdf
from tests.engine_samples import EN_JOB, PT_JOB, structured_profile
from tests.enrichment_samples import job_ad

TODAY = date(2026, 12, 15)


def _fields(job: JobAd) -> dict[str, Any]:
    return dict(extract_fields(job).as_contract())


def _resume(title: str, description: str, data: dict[str, Any] | None = None) -> dict[str, Any]:
    job = job_ad(title, description)
    return build_resume(data or structured_profile(), job, _fields(job))


def _all_strings(obj: object) -> Iterator[str]:
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from _all_strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _all_strings(v)


def test_the_shape_of_the_jobs_skills() -> None:
    job = job_ad("Engenheiro de Dados", PT_JOB)
    listed = skill_match(structured_profile(), job).as_list()
    assert listed[0] == {"nome": "Python", "tem": True}
    assert {"nome": "Delta Lake", "tem": False} in listed and {
        "nome": "pipelines de dados",
        "tem": False,
    } in listed


# ---------------- competencies ----------------


def test_competencies_come_from_what_the_job_asks_in_job_wording() -> None:
    data = structured_profile()
    data["skills"][0]["itens"] = "Python (Pandas, Polars, DuckDB), SQL, PL/SQL, Oracle, Postgres"
    job = job_ad("Backend Engineer", "Requirements\n- PostgreSQL and Python\n- Apache Airflow\n- Kubernetes")
    cv = build_resume(data, job, _fields(job))
    first = cv["competencias"][0]
    assert first["categoria"] == "Linguagens e Bancos" and first["itens"].startswith("PostgreSQL, Python")
    assert "Postgres," not in first["itens"]  # the job's name replaces the profile's one, never both
    assert cv["competencias"][1]["itens"].startswith("Apache Airflow")
    assert not any("Kubernetes" in s for s in _all_strings(cv))  # missing skills never appear
    assert len(cv["competencias"]) <= 4


def test_missing_skills_never_in_the_resume() -> None:
    for title, text in (("Engenheiro de Dados", PT_JOB), ("Senior AI Engineer", EN_JOB)):
        job = job_ad(title, text)
        match = skill_match(structured_profile(), job)
        cv = build_resume(structured_profile(), job, _fields(job))
        resume_text = "\n".join(_all_strings({k: v for k, v in cv.items() if k != "resumo"}))
        for s in match.missing:
            assert not re.search(rf"(?<!\w){re.escape(s)}(?!\w)", resume_text, re.I), s


def test_skills_with_job_keywords_go_first_and_other_categories_fill_up() -> None:
    ai = _resume("Senior AI Engineer", EN_JOB)
    assert [c["categoria"] for c in ai["competencias"]][:2] == ["Agentes de IA", "Linguagens e Bancos"]
    assert (
        ai["competencias"][0]["itens"]
        == "Anthropic Claude, tool calling, servidores MCP, orquestração multiagente"
    )
    data = _resume("Engenheiro de Dados", PT_JOB)
    assert data["competencias"][0] == {
        "categoria": "Engenharia de Dados",
        "itens": "Apache Airflow, dbt, Git, CI/CD, Spark, arquitetura Medallion",
    }
    assert data["competencias"][1]["itens"].startswith(
        "Python (Pandas, Polars, DuckDB), "
    )  # the person's own item


def test_skills_only_in_achievements_get_a_group_of_their_own() -> None:
    data: dict[str, Any] = {
        "skills": [{"categoria": "Linguagens", "itens": "Python"}],
        "experiencias": [
            {
                "cargo": "Dev",
                "conquistas": [{"resultado": "Criei agentes", "tecnologias": ["LangGraph", "Temporal"]}],
            }
        ],
    }
    job = job_ad("AI Engineer", "Requisitos:\n- Python, LangGraph e Temporal")
    cv = build_resume(data, job, _fields(job))
    assert cv["competencias"] == [
        {"categoria": "Linguagens", "itens": "Python"},
        {"categoria": "Outras competências", "itens": "LangGraph, Temporal"},
    ]


# ---------------- achievements ----------------


def test_old_xyz_keys_are_aliases() -> None:
    story = prof.normalize_achievement(
        {"x": "Reduzi o SLA", "y": "em 90%", "z": "reescrevendo a carga", "tecnologias": ["Python"]}
    )
    assert story == {
        "contexto": "",
        "acao": "reescrevendo a carga",
        "resultado": "Reduzi o SLA",
        "metrica": "em 90%",
        "tecnologias": ["Python"],
    }
    assert prof.normalize_achievement({"contexto": "só contexto"}) is None
    assert prof.normalize_achievement({"resultado": "[PREENCHER]", "acao": ""}) is None


def test_relevant_bullet_goes_first_perjob_ad() -> None:
    data_cv = _resume("Engenheiro de Dados", PT_JOB)
    ai_cv = _resume("Senior AI Engineer", EN_JOB)
    assert data_cv["experiencias"][0]["topicos"][0].startswith("Reduzi o SLA das tabelas fato")
    assert ai_cv["experiencias"][0]["topicos"][0].startswith("Automatizei a conferência de guias")
    assert (
        ai_cv["experiencias"][0]["topicos"].index(
            "Criei painéis executivos de receitas x despesas em Power BI para a diretoria"
        )
        >= 2
    )
    assert (
        ai_cv["experiencias"][1]["topicos"][0]
        == "Desenvolvi APIs REST para 40 clientes, usando FastAPI, Docker e PostgreSQL."
    )


def test_nothing_outside_the_profile_appears() -> None:
    for title, text in (("Engenheiro de Dados", PT_JOB), ("Senior AI Engineer", EN_JOB)):
        cv = _resume(title, text)
        for absent in (
            "Databricks e Delta Lake",
            "LangGraph",
            "pgvector",
            "Gympass",
            "RAG",
            "Delta Lake",
            "evals",
        ):
            assert not any(absent in s for s in _all_strings(cv)), absent
        assert not any("PREENCHER" in s or "auditoria" in s for s in _all_strings(cv))
        # the context of a story never goes into a bullet
        assert not any("levavam 12 h" in t for e in cv["experiencias"] for t in e["topicos"])


# ---------------- other sections ----------------


def test_resume_shape_contacts_education_languages_and_projects() -> None:
    cv = _resume("Senior AI Engineer", EN_JOB)
    assert set(cv) == {
        "nome",
        "subtitulo",
        "contatos",
        "resumo",
        "competencias",
        "experiencias",
        "projetos",
        "formacao",
        "certificacoes",
        "idiomas",
    }
    assert cv["contatos"] == [
        {"texto": "maria.exemplo@example.com", "url": "mailto:maria.exemplo@example.com"},
        {"texto": "(81) 99999-0000"},
        {"texto": "Recife, PE"},
        {"texto": "linkedin.com/in/maria-exemplo", "url": "https://linkedin.com/in/maria-exemplo"},
        {"texto": "github.com/maria-exemplo", "url": "https://github.com/maria-exemplo"},
    ]
    assert cv["formacao"] == [
        {
            "curso": "Bacharelado em Ciência da Computação",
            "instituicao": "Universidade Exemplo",
            "periodo": "2016 - 2020 (Concluído)",
        },
        {"curso": "MBA em Data Science & Analytics", "instituicao": "USP/ESALQ", "periodo": "(em andamento)"},
    ]
    assert cv["idiomas"] == ["Inglês — Intermediário", "Português — Nativo"]
    assert cv["certificacoes"] == ["Databricks Certified Data Engineer Associate"]
    assert cv["projetos"][0] == {
        "nome": "mcp-oracle",
        "descricao": "Servidor MCP em Python para consultar Oracle com tool calling "
        "(https://github.com/maria-exemplo/mcp-oracle)",
    }


def test_subtitle_and_summary_follow_the_job_language() -> None:
    pt = _resume("Engenheiro de Dados", PT_JOB)
    en = _resume("Senior AI Engineer", EN_JOB)
    assert pt["subtitulo"] == "Engenharia de Dados | Python · Pandas · Polars"
    assert en["subtitulo"] == "AI Engineering & Agents | Python · LLM · APIs"
    assert pt["resumo"].endswith("Experiência prática com Python, Pandas, Polars, Git e CI/CD.")
    assert en["resumo"].endswith("Hands-on experience with Python, LLM, APIs, Anthropic Claude and Docker.")
    assert en["resumo"].startswith("Engenheira de dados com foco")  # profile content is not translated


def test_at_most_five_bullets_and_sparse_profile() -> None:
    data = structured_profile()
    data["experiencias"][0]["conquistas"] = [f"Entrega {i} com Python" for i in range(9)]
    data["skills"].append({"categoria": "", "itens": "Excel"})
    data["experiencias"].append({"empresa": "", "cargo": ""})
    data["formacao"].append({"curso": "", "instituicao": ""})
    data["idiomas"].append({"idioma": "", "nivel": ""})
    data["projetos"].append({"nome": "", "descricao": "Script sem nome", "link": ""})
    data["contatos"].update(linkedin="https://www.linkedin.com/in/x/", email="", portfolio="maria.dev")
    cv = _resume("Engenheiro de Dados", PT_JOB, data)
    assert len(cv["experiencias"][0]["topicos"]) == 5
    assert len(cv["experiencias"]) == 2 and len(cv["formacao"]) == 2 and len(cv["idiomas"]) == 2
    assert {"texto": "linkedin.com/in/x", "url": "https://www.linkedin.com/in/x/"} in cv["contatos"]
    assert {"texto": "maria.dev", "url": "https://maria.dev"} in cv["contatos"]
    assert {"nome": "Script sem nome", "descricao": "Script sem nome"} in cv["projetos"]


def test_empty_profile_still_renders(tmp_path: Path) -> None:
    cv = _resume("Engenheiro de Dados", PT_JOB, {"resumo": "Sou dev."})
    assert (
        cv["resumo"] == "Sou dev."
        and cv["experiencias"] == []
        and cv["contatos"] == []
        and cv["competencias"] == []
    )
    assert (
        pdf.write_pdf(_resume("Engenheiro de Dados", PT_JOB), "pt", tmp_path / "cv.pdf").stat().st_size > 1000
    )


# ---------------- Sobre Mim ----------------


def test_about_me_is_written_from_the_profile_for_thejob_ad() -> None:
    job = job_ad("Engenheiro(a) de Dados Pleno", PT_JOB, company="SaúdeTech")
    text = write_about_me(structured_profile(), job, _fields(job), TODAY)
    assert text.startswith("Sou engenheira de dados com foco em pipelines em Python e SQL")
    assert (
        "Na empresa Operadora de Saúde Exemplo, reduzi o SLA das tabelas fato de 12 h para 11 min, "
        "reescrevendo a carga incremental com Python, Polars e Apache Airflow."
    ) in text
    assert text.endswith("para a vaga de Engenheiro(a) de Dados Pleno na empresa SaúdeTech.")


def test_without_sections_the_whole_description_says_what_the_job_asks() -> None:
    job = job_ad("Pessoa Desenvolvedora", "Buscamos alguém que conheça Kafka", company="")
    data: dict[str, Any] = {"resumo": "Sou dev.", "skills": [{"categoria": "", "itens": "Kafka"}]}
    fields = {"requisitos": "Não informado", "atividades": "", "idioma": "pt"}
    assert write_about_me(data, job, fields, TODAY) == (
        "Sou dev. Do que a vaga pede, também trabalho com Kafka. Quero levar essa experiência para a vaga de "
        "Pessoa Desenvolvedora."
    )


def test_generic_term_keeps_its_version_and_relevant_categories_fill_up() -> None:
    text = "Somos nativos em AWS.\nRequisitos:\n- Python, Terraform 1.5 e Pulumi 3"
    assert job_skills(job_ad("Dev", text)) == ["Python", "Terraform 1.5", "Pulumi 3"]
    data: dict[str, Any] = {
        "skills": [
            {"categoria": "Linguagens", "itens": "Python"},
            {"categoria": "Cloud", "itens": "AWS, GCP"},
            {"categoria": "Front", "itens": "React"},
        ]
    }
    cv = _resume("Dev", text, data)
    # what the job asks goes first; the person's other groups fill the room left
    assert [c["itens"] for c in cv["competencias"]] == ["Python", "AWS, GCP", "React"]


def test_competencies_never_add_a_version_the_profile_lacks() -> None:
    profile: dict[str, Any] = {
        "contatos": {"nome": "A"},
        "resumo": "",
        "skills": [{"categoria": "Linguagens", "itens": "Java, Python"}],
        "experiencias": [],
        "formacao": [],
        "certificacoes": [],
        "idiomas": [],
        "projetos": [],
    }
    job = job_ad("Desenvolvedor Java", "Requisitos: Java 17, Python, Spring Boot.")
    cv = build_resume(profile, job, {"idioma": "pt", "titulo": "Desenvolvedor Java"})
    items = " ".join(c["itens"] for c in cv["competencias"])
    assert "Java 17" not in items and "Java" in items and "Spring" not in items
