"""Job-tailored resume (vagas.engines.resume), job skills and have/missing, achievement stories and "Sobre Mim"."""
import re
from datetime import date
from pathlib import Path

import pytest

from falsos import perfil_estruturado, vaga
from vagas import curriculo_pdf
from vagas.engines import extract_fields, job_skills, match_skills
from vagas.engines import profile as prof
from vagas.engines.about_me import MAX_CHARS, write_about_me
from vagas.engines.resume import MAX_BULLETS, build_resume, compose_achievement, job_wording, skill_match

FIX = Path(__file__).parent / "fixtures" / "engines"
PT_JOB = (FIX / "vaga_pt_dados.txt").read_text(encoding="utf-8")
EN_JOB = (FIX / "vaga_en_ai.txt").read_text(encoding="utf-8")
TODAY = date(2026, 12, 15)
SLA = perfil_estruturado()["experiencias"][0]["conquistas"][0]
GUIAS = perfil_estruturado()["experiencias"][0]["conquistas"][3]


def _job(title, description, empresa="Acme"):
    return vaga(title, empresa=empresa, descricao=description)


def _fields(job):
    return extract_fields(job).as_contract()


def _resume(title, description, data=None):
    job = _job(title, description)
    return build_resume(data or perfil_estruturado(), job, _fields(job))


def _all_strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from _all_strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _all_strings(v)


def _story(**kw):
    return prof.normalize_achievement({"contexto": "", "acao": "", "resultado": "", "metrica": "", "tecnologias": [], **kw})


# ---------------- job skills ----------------

def test_job_skills_pt_in_importance_order_and_job_wording():
    skills = job_skills(_job("Engenheiro(a) de Dados Pleno", PT_JOB))
    assert skills[:7] == ["Python", "Pandas", "Polars", "SQL avançado", "Airflow", "Git", "CI/CD"]  # requirements first
    assert skills.index("pipelines de dados") > skills.index("CI/CD")  # then activities
    assert skills[-1] == "dbt"  # nice-to-have last
    assert "Gympass" not in skills and "SaúdeTech" not in skills  # benefits are not skills


def test_job_skills_en():
    skills = job_skills(_job("Senior AI Engineer", EN_JOB, empresa="FinAI"))
    assert skills[:4] == ["Python", "LLM", "APIs", "OpenAI"]
    for s in ("Anthropic Claude", "prompt engineering", "Docker", "tool calling", "RAG", "FastAPI", "PostgreSQL",
              "pgvector", "evals", "guardrails", "MCP", "LangGraph"):
        assert s in skills, s
    assert "Model" not in skills and "Model Context Protocol" not in skills  # synonym of MCP, counted once


def test_job_skills_generic_detector_versions_and_products():
    text = ("Requisitos:\n- Java 17 e Spring Boot\n- Experiência com Terraform, Snowflake e dbt Cloud\n"
            "- Node.js, C# e .NET\n- Postgres e SQL Server\n- 3 anos com Python\nDiferenciais:\n- AWS Lambda e k8s\n"
            "Benefícios:\n- VR, PLR e Gympass")
    skills = job_skills(_job("Desenvolvedor Java", text, empresa="Acme Snowflakes"))
    assert skills == ["Java 17", "Spring Boot", "Terraform", "Snowflake", "dbt Cloud", "Node.js", "C#", ".NET",
                      "Postgres", "SQL Server", "Python", "AWS", "Lambda", "k8s"]


def test_job_skills_without_sections_and_from_source_extra():
    assert job_skills(_job("Dev", "Buscamos alguém com Kafka e Redis para o time.")) == ["Kafka", "Redis"]
    j = vaga("Dev Go", empresa="X", descricao="", extra={"skills": ["gRPC", "Kubernetes"]})
    assert job_skills(j) == ["Go", "gRPC", "Kubernetes"]


# ---------------- have / missing ----------------

def test_match_skills_with_synonyms_versions_tags_and_implied_skills():
    data = {"skills": [{"categoria": "", "itens": "Postgres, JS, Apache Airflow, Java"}],
            "experiencias": [{"cargo": "Dev", "conquistas": [
                "Configurei pipelines no GitLab CI",
                {"resultado": "Migrei a carga", "tecnologias": ["Golang"]}]}],
            "certificacoes": ["AWS Certified Cloud Practitioner"], "projetos": [{"nome": "Bot", "descricao": "usa Redis"}]}
    asked = ["PostgreSQL", "JavaScript", "Airflow", "CI/CD", "Java 17", "Go", "AWS", "Redis", "SQL", "Rust"]
    have, missing = match_skills(asked, data)
    assert have == ["PostgreSQL", "JavaScript", "Airflow", "CI/CD", "Java 17", "Go", "AWS", "Redis", "SQL"]
    assert missing == ["Rust"]
    # text-only profile
    assert match_skills(["Python", "Kafka"], "Sei Python e SQL") == (["Python"], ["Kafka"])


def test_competencias_vaga_shape():
    job = _job("Engenheiro de Dados", PT_JOB)
    lista = skill_match(perfil_estruturado(), job).as_list()
    assert lista[0] == {"nome": "Python", "tem": True}
    assert {"nome": "Delta Lake", "tem": False} in lista and {"nome": "pipelines de dados", "tem": False} in lista


# ---------------- competencies ----------------

def test_competencies_come_from_what_the_job_asks_in_job_wording():
    data = perfil_estruturado()
    data["skills"][0]["itens"] = "Python (Pandas, Polars, DuckDB), SQL, PL/SQL, Oracle, Postgres"
    job = _job("Backend Engineer", "Requirements\n- PostgreSQL and Python\n- Apache Airflow\n- Kubernetes")
    cv = build_resume(data, job, _fields(job))
    first = cv["competencias"][0]
    assert first["categoria"] == "Linguagens e Bancos" and first["itens"].startswith("PostgreSQL, Python")
    assert "Postgres," not in first["itens"]  # the job's name replaces the profile's one, never both
    assert cv["competencias"][1]["itens"].startswith("Apache Airflow")
    assert not any("Kubernetes" in s for s in _all_strings(cv))  # missing skills never appear
    assert len(cv["competencias"]) <= 4


def test_missing_skills_never_in_the_resume():
    for title, text in (("Engenheiro de Dados", PT_JOB), ("Senior AI Engineer", EN_JOB)):
        job = _job(title, text)
        match = skill_match(perfil_estruturado(), job)
        cv = build_resume(perfil_estruturado(), job, _fields(job))
        resume_text = "\n".join(_all_strings({k: v for k, v in cv.items() if k != "resumo"}))
        for s in match.missing:
            assert not re.search(rf"(?<!\w){re.escape(s)}(?!\w)", resume_text, re.I), s


def test_skills_with_job_keywords_go_first_and_other_categories_fill_up():
    ai = _resume("Senior AI Engineer", EN_JOB)
    assert [c["categoria"] for c in ai["competencias"]][:2] == ["Linguagens e Bancos", "Agentes de IA"]
    assert ai["competencias"][1]["itens"] == "LLM, Anthropic Claude, tool calling, MCP, orquestração multiagente"
    data = _resume("Engenheiro de Dados", PT_JOB)
    assert data["competencias"][1] == {"categoria": "Engenharia de Dados",
                                       "itens": "Airflow, Git, CI/CD, Databricks, dbt, Spark, arquitetura Medallion"}


def test_skill_only_in_achievements_gets_a_track_or_other_category():
    data = {"skills": [{"categoria": "Linguagens", "itens": "Python"}],
            "experiencias": [{"cargo": "Dev", "conquistas": [{"resultado": "Criei agentes", "tecnologias": ["LangGraph", "Temporal"]}]}]}
    job = _job("AI Engineer", "Requisitos:\n- Python, LangGraph e Temporal")
    cv = build_resume(data, job, _fields(job))
    assert cv["competencias"] == [{"categoria": "Linguagens", "itens": "Python"},
                                  {"categoria": "Engenharia de IA e Agentes", "itens": "LangGraph"},
                                  {"categoria": "Outras competências", "itens": "Temporal"}]


# ---------------- achievements ----------------

def test_same_story_gives_different_bullets_for_different_jobs():
    pt = compose_achievement(_story(**GUIAS), job_skills(_job("Engenheiro de Dados", PT_JOB)))
    en = compose_achievement(_story(**GUIAS), job_skills(_job("Senior AI Engineer", EN_JOB)))
    assert pt == "Automatizei a conferência de guias, criando um agente de IA com tool calling, usando Python."
    assert en == ("Automatizei a conferência de guias, criando um agente de IA com tool calling, usando Python, "
                  "Anthropic Claude e PostgreSQL.")  # tag "Postgres" written as the job writes it
    sla_pt = compose_achievement(_story(**SLA), job_skills(_job("Engenheiro de Dados", PT_JOB)))
    sla_en = compose_achievement(_story(**SLA), job_skills(_job("Senior AI Engineer", EN_JOB)))
    assert sla_pt == ("Reduzi o SLA das tabelas fato de 12 h para 11 min, reescrevendo a carga incremental com "
                      "Python, Polars e Airflow.")
    assert sla_en == "Reduzi o SLA das tabelas fato de 12 h para 11 min, reescrevendo a carga incremental com Python."


def test_compose_achievement_variants():
    none_match = _story(resultado="Reduzi custos", metrica="em 30%", acao="migrando jobs", tecnologias=["Spark", "EMR", "S3"])
    assert compose_achievement(none_match, ["Java"]) == "Reduzi custos em 30%, migrando jobs com Spark e EMR."  # first two tags
    no_result = _story(acao="Reescrevi a carga", metrica="40 tabelas", tecnologias=["Python"])
    assert compose_achievement(no_result, ["Python"]) == "Reescrevi a carga com Python (40 tabelas)."
    only_result = _story(resultado="Automatizei o fechamento.", tecnologias=["Python"])
    assert compose_achievement(only_result, []) == "Automatizei o fechamento, usando Python."
    no_tags = _story(resultado="Organizei o backlog", acao="conduzindo rituais")
    assert compose_achievement(no_tags, ["Scrum"]) == "Organizei o backlog, conduzindo rituais."
    already = _story(resultado="Criei APIs", acao="usando FastAPI", tecnologias=["FastAPI", "Postgres"])
    assert compose_achievement(already, ["PostgreSQL", "FastAPI"]) == "Criei APIs, usando FastAPI e PostgreSQL."
    english = _story(resultado="Cut latency", metrica="by 40%", acao="rewriting the cache", tecnologias=["Redis"])
    assert compose_achievement(english, ["Redis"], "en") == "Cut latency by 40%, rewriting the cache with Redis."
    only_tags = _story(acao="Monitorei", tecnologias=[])
    assert compose_achievement(only_tags, []) == "Monitorei."


def test_old_xyz_keys_are_aliases():
    story = prof.normalize_achievement({"x": "Reduzi o SLA", "y": "em 90%", "z": "reescrevendo a carga", "tecnologias": ["Python"]})
    assert story == {"contexto": "", "acao": "reescrevendo a carga", "resultado": "Reduzi o SLA", "metrica": "em 90%",
                     "tecnologias": ["Python"]}
    assert prof.normalize_achievement({"contexto": "só contexto"}) is None
    assert prof.normalize_achievement({"resultado": "[PREENCHER]", "acao": ""}) is None


def test_plain_string_keeps_text_with_exact_synonym_swaps_only():
    text = "Criei APIs em Golang com Postgres e Apache Airflow"
    assert job_wording(text, ["Go", "PostgreSQL", "Airflow", "Java 17"]) == "Criei APIs em Go com PostgreSQL e Airflow"
    assert job_wording("Usei Java", ["Java 17"]) == "Usei Java"  # never adds a version
    assert job_wording("Usei GitHub Actions", ["CI/CD"]) == "Usei GitHub Actions"  # implied skills are not swapped


def test_relevant_bullet_goes_first_per_job():
    data_cv = _resume("Engenheiro de Dados", PT_JOB)
    ai_cv = _resume("Senior AI Engineer", EN_JOB)
    assert data_cv["experiencias"][0]["topicos"][0].startswith("Reduzi o SLA das tabelas fato")
    assert ai_cv["experiencias"][0]["topicos"][0].startswith("Automatizei a conferência de guias")
    assert ai_cv["experiencias"][0]["topicos"].index(
        "Criei painéis executivos de receitas x despesas em Power BI para a diretoria") >= 2
    assert ai_cv["experiencias"][1]["topicos"][0] == "Desenvolvi APIs REST para 40 clientes, usando FastAPI, Docker e PostgreSQL."


def test_nothing_outside_the_profile_appears():
    for title, text in (("Engenheiro de Dados", PT_JOB), ("Senior AI Engineer", EN_JOB)):
        cv = _resume(title, text)
        for absent in ("Databricks e Delta Lake", "LangGraph", "pgvector", "Gympass", "RAG", "Delta Lake", "evals"):
            assert not any(absent in s for s in _all_strings(cv)), absent
        assert not any("PREENCHER" in s or "auditoria" in s for s in _all_strings(cv))
        # the context of a story never goes into a bullet
        assert not any("levavam 12 h" in t for e in cv["experiencias"] for t in e["topicos"])


# ---------------- other sections ----------------

def test_resume_shape_contacts_education_languages_and_projects():
    cv = _resume("Senior AI Engineer", EN_JOB)
    assert set(cv) == {"nome", "subtitulo", "contatos", "resumo", "competencias", "experiencias", "projetos",
                       "formacao", "certificacoes", "idiomas"}
    assert cv["contatos"] == [
        {"texto": "maria.exemplo@example.com", "url": "mailto:maria.exemplo@example.com"},
        {"texto": "(81) 99999-0000"},
        {"texto": "Recife, PE"},
        {"texto": "linkedin.com/in/maria-exemplo", "url": "https://linkedin.com/in/maria-exemplo"},
        {"texto": "github.com/maria-exemplo", "url": "https://github.com/maria-exemplo"},
    ]
    assert cv["formacao"] == [
        {"curso": "Bacharelado em Ciência da Computação", "instituicao": "Universidade Exemplo", "periodo": "2016 - 2020 (Concluído)"},
        {"curso": "MBA em Data Science & Analytics", "instituicao": "USP/ESALQ", "periodo": "(em andamento)"},
    ]
    assert cv["idiomas"] == ["Inglês — Intermediário", "Português — Nativo"]
    assert cv["certificacoes"] == ["Databricks Certified Data Engineer Associate"]
    assert cv["projetos"][0] == {"nome": "mcp-oracle", "descricao": "Servidor MCP em Python para consultar Oracle com tool calling "
                                 "(https://github.com/maria-exemplo/mcp-oracle)"}


def test_subtitle_and_summary_follow_the_job_language():
    pt = _resume("Engenheiro de Dados", PT_JOB)
    en = _resume("Senior AI Engineer", EN_JOB)
    assert pt["subtitulo"] == "Engenharia de Dados | Python · Pandas · Polars"
    assert en["subtitulo"] == "AI Engineering & Agents | Python · LLM · APIs"
    assert pt["resumo"].endswith("Experiência prática com Python, Pandas, Polars, Airflow e Git.")
    assert en["resumo"].endswith("Hands-on experience with Python, LLM, APIs, Anthropic Claude and Docker.")
    assert en["resumo"].startswith("Engenheira de dados com foco")  # profile content is not translated


def test_at_most_five_bullets_and_sparse_profile():
    data = perfil_estruturado()
    data["experiencias"][0]["conquistas"] = [f"Entrega {i} com Python" for i in range(9)]
    data["skills"].append({"categoria": "", "itens": "Excel"})
    data["experiencias"].append({"empresa": "", "cargo": ""})
    data["formacao"].append({"curso": "", "instituicao": ""})
    data["idiomas"].append({"idioma": "", "nivel": ""})
    data["projetos"].append({"nome": "", "descricao": "Script sem nome", "link": ""})
    data["contatos"].update(linkedin="https://www.linkedin.com/in/x/", email="", portfolio="maria.dev")
    cv = _resume("Engenheiro de Dados", PT_JOB, data)
    assert len(cv["experiencias"][0]["topicos"]) == MAX_BULLETS
    assert len(cv["experiencias"]) == 2 and len(cv["formacao"]) == 2 and len(cv["idiomas"]) == 2
    assert {"texto": "linkedin.com/in/x", "url": "https://www.linkedin.com/in/x/"} in cv["contatos"]
    assert {"texto": "maria.dev", "url": "https://maria.dev"} in cv["contatos"]
    assert {"nome": "Script sem nome", "descricao": "Script sem nome"} in cv["projetos"]


def test_empty_profile_still_renders(tmp_path):
    cv = _resume("Engenheiro de Dados", PT_JOB, {"resumo": "Sou dev."})
    assert cv["resumo"] == "Sou dev." and cv["experiencias"] == [] and cv["contatos"] == [] and cv["competencias"] == []
    assert curriculo_pdf.gerar(_resume("Engenheiro de Dados", PT_JOB), "pt", tmp_path / "cv.pdf").stat().st_size > 1000


# ---------------- Sobre Mim ----------------

def test_about_me_pt_uses_the_best_story_with_its_context():
    job = _job("Engenheiro(a) de Dados Pleno", PT_JOB, empresa="SaúdeTech")
    text = write_about_me(perfil_estruturado(), job, _fields(job), TODAY)
    assert text.startswith("Atuo como Analista de Dados na empresa Operadora de Saúde Exemplo e somo 6 anos de experiência")
    assert "No dia a dia trabalho com Python, Pandas e Polars, pontos centrais desta vaga." in text
    assert ("Num cenário em que as tabelas fato levavam 12 h para carregar e atrasavam os relatórios da diretoria, "
            "reduzi o SLA das tabelas fato de 12 h para 11 min, reescrevendo a carga incremental com Python, Polars e Airflow.") in text
    assert text.endswith("para a vaga de Engenheiro(a) de Dados Pleno na empresa SaúdeTech.")
    assert 3 <= len(re.findall(r"[.!?](\s|$)", text)) <= 5 and len(text) <= MAX_CHARS


def test_about_me_en():
    job = _job("Senior AI Engineer", EN_JOB, empresa="FinAI")
    text = write_about_me(perfil_estruturado(), job, _fields(job), TODAY)
    assert text.startswith("I work as Analista de Dados at Operadora de Saúde Exemplo and have 6 years of experience")
    assert "In a situation where a conferência de guias médicas era manual e levava dias: automatizei" in text
    assert text.endswith("I would like to bring this experience to the Senior AI Engineer role at FinAI.")
    assert len(text) <= MAX_CHARS


def test_about_me_with_plain_string_and_story_without_context():
    data = perfil_estruturado()
    data["experiencias"] = [{"cargo": "Dev", "periodo": "2020 - 2024", "conquistas": ["Usei Golang e Postgres em produção"]}]
    job = _job("Backend Engineer", "Requirements\n- Go and PostgreSQL")
    text = write_about_me(data, job, _fields(job), TODAY)
    assert "A result that sums up my work: Usei Go e PostgreSQL em produção." in text
    data["experiencias"][0]["conquistas"] = [{"resultado": "Migrei o monólito", "tecnologias": ["Go"]}]
    text = write_about_me(data, job, _fields(job), TODAY)
    assert "A result that sums up my work: Migrei o monólito, usando Go." in text


@pytest.mark.parametrize("story", [False, True])
def test_about_me_stays_under_the_limit_with_a_huge_achievement(story):
    data = perfil_estruturado()
    long = "Reescrevi a carga em Python e Airflow " + "com cuidado " * 120
    data["experiencias"][0]["conquistas"] = [{"contexto": long, "resultado": "Reduzi o SLA"} if story else long]
    job = _job("Engenheiro de Dados", PT_JOB)
    text = write_about_me(data, job, _fields(job), TODAY)
    assert len(text) <= MAX_CHARS and "…" in text and text.endswith("na empresa Acme.")


def test_about_me_without_experience_without_matches_and_without_company():
    data = {"skills": [{"categoria": "", "itens": "Cobol, Fortran"}], "experiencias": [{"cargo": "Programador", "periodo": "2026"}]}
    job = vaga("Engenheiro de Dados", empresa="", descricao="Requisitos:\n- Airflow")
    text = write_about_me(data, job, _fields(job), TODAY)
    assert text == ("Atuo como Programador. Minha base técnica inclui Cobol e Fortran. "
                    "Quero levar essa experiência para a vaga de Engenheiro de Dados.")
    bare = write_about_me({"resumo": "x"}, job, {**_fields(job), "idioma": "en"}, TODAY)
    assert bare == "I have experience in Data Engineering. I would like to bring this experience to the Engenheiro de Dados role."


def test_generic_term_keeps_its_version_and_relevant_categories_fill_up():
    text = "Somos nativos em AWS.\nRequisitos:\n- Python, Terraform 1.5 e Pulumi 3"
    assert job_skills(_job("Dev", text)) == ["Python", "Terraform 1.5", "Pulumi 3"]
    data = {"skills": [{"categoria": "Linguagens", "itens": "Python"}, {"categoria": "Cloud", "itens": "AWS, GCP"},
                       {"categoria": "Front", "itens": "React"}]}
    cv = _resume("Dev", text, data)
    # AWS is not asked (it is in the intro) but the job mentions it: its category joins; Front does not
    assert cv["competencias"] == [{"categoria": "Linguagens", "itens": "Python"}, {"categoria": "Cloud", "itens": "AWS, GCP"}]


def test_competencies_never_add_a_version_the_profile_lacks():
    from vagas.engines import resume as r
    from vagas.engines.resume import build_resume
    from vagas.modelos import PLATAFORMA, Vaga

    profile = {"contatos": {"nome": "A"}, "resumo": "", "skills": [{"categoria": "Linguagens", "itens": "Java, Python"}],
               "experiencias": [], "formacao": [], "certificacoes": [], "idiomas": [], "projetos": []}
    job = Vaga("Gupy", PLATAFORMA, "Desenvolvedor Java", "X", "https://x", descricao="Requisitos: Java 17, Python, Spring Boot.")
    cv = build_resume(profile, job, {"idioma": "pt", "titulo": "Desenvolvedor Java"})
    items = " ".join(c["itens"] for c in cv["competencias"])
    assert "Java 17" not in items and "Java" in items and "Spring" not in items
    assert r is not None
