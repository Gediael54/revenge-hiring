"""The skills a job asks for, in its own wording and order of importance (app.modules.jobs.job_skills)."""

from app.modules.jobs import JobPosting, job_skills

from .engine_samples import CATALOG, EN_JOB, PT_JOB, job


def skills_of(posting: JobPosting) -> list[str]:
    return job_skills(posting, CATALOG)


# ---------------- job skills ----------------


def test_job_skills_pt_in_importance_order_and_job_wording() -> None:
    skills = skills_of(job("Engenheiro(a) de Dados Pleno", PT_JOB))
    assert skills[:7] == [
        "Python",
        "Pandas",
        "Polars",
        "SQL avançado",
        "Airflow",
        "Git",
        "CI/CD",
    ]  # requirements first
    assert skills.index("pipelines de dados") > skills.index("CI/CD")  # then activities
    assert skills[-1] == "dbt"  # nice-to-have last
    assert "Gympass" not in skills and "SaúdeTech" not in skills  # benefits are not skills


def test_job_skills_en() -> None:
    skills = skills_of(job("Senior AI Engineer", EN_JOB, company="FinAI"))
    assert skills[:4] == ["Python", "LLM", "APIs", "OpenAI"]
    for s in (
        "Anthropic Claude",
        "prompt engineering",
        "Docker",
        "tool calling",
        "RAG",
        "FastAPI",
        "PostgreSQL",
        "pgvector",
        "evals",
        "guardrails",
        "MCP",
        "LangGraph",
    ):
        assert s in skills, s
    assert "Model" not in skills and "Model Context Protocol" not in skills  # synonym of MCP, counted once


def test_job_skills_generic_detector_versions_and_products() -> None:
    text = (
        "Requisitos:\n- Java 17 e Spring Boot\n- Experiência com Terraform, Snowflake e dbt Cloud\n"
        "- Node.js, C# e .NET\n- Postgres e SQL Server\n- 3 anos com Python\n"
        "Diferenciais:\n- AWS Lambda e k8s\n"
        "Benefícios:\n- VR, PLR e Gympass"
    )
    skills = skills_of(job("Desenvolvedor Java", text, company="Acme Snowflakes"))
    assert skills == [
        "Java 17",
        "Spring Boot",
        "Terraform",
        "Snowflake",
        "dbt Cloud",
        "Node.js",
        "C#",
        ".NET",
        "Postgres",
        "SQL Server",
        "Python",
        "AWS",
        "Lambda",
        "k8s",
    ]


def test_job_skills_without_sections_and_from_source_extra() -> None:
    assert skills_of(job("Dev", "Buscamos alguém com Kafka e Redis para o time.")) == ["Kafka", "Redis"]
    from_extra = job("Dev Go", company="X", extra={"skills": ["gRPC", "Kubernetes"]})
    assert skills_of(from_extra) == ["Go", "gRPC", "Kubernetes"]


def test_a_generic_term_keeps_its_version() -> None:
    text = "Somos nativos em AWS.\nRequisitos:\n- Python, Terraform 1.5 e Pulumi 3"
    assert skills_of(job("Dev", text)) == ["Python", "Terraform 1.5", "Pulumi 3"]
