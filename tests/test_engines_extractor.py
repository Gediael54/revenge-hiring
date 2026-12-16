"""Deterministic field extraction (vagas.engines.extractor) on realistic PT and EN job descriptions."""
from pathlib import Path

import pytest

from falsos import vaga
from vagas.engines import extractor as ex
from vagas.engines.catalog import Catalog, default_catalog, normalize_title

FIX = Path(__file__).parent / "fixtures" / "engines"
PT_JOB = (FIX / "vaga_pt_dados.txt").read_text(encoding="utf-8")
EN_JOB = (FIX / "vaga_en_ai.txt").read_text(encoding="utf-8")


def _job(title="Engenheiro de Dados", description="", **kw):
    return vaga(title, empresa=kw.pop("empresa", "Acme"), descricao=description, **kw)


# ---------------- full fixtures ----------------

def test_pt_job_every_field():
    f = ex.extract_fields(_job("Engenheiro(a) de Dados Pleno", PT_JOB, localizacao="Brasil", empresa="SaúdeTech"))
    d = f.as_contract()
    assert d["titulo"] == "Engenheiro(a) de Dados Pleno" and d["empresa"] == "SaúdeTech"
    assert d["tipo"] == "Remoto" and f.work_mode_stated
    assert d["senioridade"] == "Pleno"
    assert d["salario"] == "R$ 9.000 a R$ 12.000 por mês"
    assert (f.salary.currency, f.salary.low, f.salary.high, f.salary.period) == ("BRL", 9000, 12000, "month")
    assert d["contrato"] == "CLT" and d["localizacao"] == "Brasil · CLT"
    assert d["plano_saude"] == "Sim"
    assert d["beneficios"].startswith("Plano de saúde e odontológico; Vale-refeição")
    assert "Gympass" in d["beneficios"]
    assert d["atividades"].startswith("Construir e manter pipelines de dados")
    assert d["atividades"].endswith("Prazo de inscrição: 20/12/2026")
    assert d["requisitos"].startswith("Experiência com Python (Pandas ou Polars) e SQL avançado;")
    assert "Diferenciais: dbt; Experiência no setor de saúde suplementar" in d["requisitos"]
    assert "Plano de saúde" not in d["requisitos"]
    assert d["idioma"] == "pt" and d["frente"] == "Engenharia de Dados"
    assert d["vaga_aberta"] is True and not f.abroad_only


def test_en_job_every_field():
    f = ex.extract_fields(_job("Senior AI Engineer", EN_JOB, localizacao="", empresa="FinAI"))
    d = f.as_contract()
    assert d["tipo"] == "Remoto"  # "remote-first"
    assert d["senioridade"] == "Sênior"
    assert d["salario"] == "USD 4,000 - 6,000 per month"
    assert (f.salary.currency, f.salary.low, f.salary.high) == ("USD", 4000, 6000)
    assert f.salary.monthly_brl_high() is None  # not BRL: never used to eliminate
    assert d["contrato"] == "PJ" and d["localizacao"] == "Não informado · PJ"
    assert d["plano_saude"] == "Sim"
    assert d["beneficios"] == "Health insurance for you and your family; Home office allowance; Paid time off"
    assert d["atividades"].startswith("Design and ship LLM-powered agents")
    assert d["requisitos"].startswith("5+ years of experience as a software engineer")
    assert "Diferenciais: MCP (Model Context Protocol) servers" in d["requisitos"]
    assert d["idioma"] == "en" and d["frente"] == "Agentes de IA"


# ---------------- work mode ----------------

@pytest.mark.parametrize("modalidade, text, expected", [
    ("remote", "", ("Remoto", True)),
    ("remote", "Modelo híbrido: 2x por semana no escritório.", ("Híbrido", True)),
    ("remote", "Opções flexíveis de trabalho (remoto ou híbrido).", ("Remoto", True)),   # the person chooses
    ("remote", "Hybrid or remote, your call.", ("Remoto", True)),
    ("", "Modelo: remoto/híbrido.", ("Remoto", True)),
    ("on-site", "100% remoto", ("Presencial", True)),  # the source's field wins
    ("", "Trabalho 100% remoto, de qualquer lugar do Brasil.", ("Remoto", True)),
    ("", "Vaga home office com auxílio internet.", ("Remoto", True)),
    ("", "Regime híbrido em São Paulo.", ("Híbrido", True)),
    ("", "We work 3 days a week from our office.", ("Híbrido", True)),
    ("", "Esta vaga não é remota: atuação presencial em Recife.", ("Presencial", True)),
    ("", "This is an on-site role in Austin.", ("Presencial", True)),
    ("", "Venha construir o futuro com a gente.", ("Não informado", False)),
])
def test_work_mode(modalidade, text, expected):
    assert ex.work_mode(_job(modalidade=modalidade), text) == expected


def test_work_mode_from_location_field():
    assert ex.work_mode(_job(localizacao="Remote - Brazil"), "Sem pistas no texto.") == ("Remoto", True)


# ---------------- seniority ----------------

@pytest.mark.parametrize("title, text, expected", [
    ("Engenheiro de Dados Jr", "", "Júnior"),
    ("Desenvolvedor Python Pl", "", "Pleno"),
    ("Pessoa Desenvolvedora Back-end Sênior", "", "Sênior"),
    ("Senior Software Engineer", "", "Sênior"),
    ("Staff Engineer, Data Platform", "", "Especialista"),
    ("Lead Data Engineer", "", "Especialista"),
    ("Engenheiro de Dados III", "", "Sênior"),
    ("Data Engineer II", "", "Pleno"),
    ("Analista de Sistemas I", "", "Júnior"),
    ("Engenheiro de Software Pleno/Sênior", "", "Pleno/Sênior"),
    ("Estágio em Dados", "", "Estágio"),
    ("PL/SQL Developer", "", "Não informado"),  # "PL/SQL" is not "Pleno"
    ("Engenheiro de Dados", "Nível: Sênior. Atuação com dados.", "Sênior"),
    ("Engenheiro de Dados", "Buscamos 5+ anos de experiência com Python.", "Sênior"),
    ("Data Engineer", "At least 3 years of experience in data.", "Pleno"),
    ("Data Engineer", "Experience of 1 year with SQL.", "Júnior"),
    ("Data Engineer", "Build pipelines.", "Não informado"),
])
def test_seniority(title, text, expected):
    assert ex.seniority(_job(title), text) == expected


def test_seniority_from_source_extra():
    assert ex.seniority(_job("Data Engineer", extra={"senioridade": "Mid-level"}), "") == "Pleno"


# ---------------- salary ----------------

@pytest.mark.parametrize("text, shown, currency, low, high, period", [
    ("Salário: R$ 8.500,00 mensais", "R$ 8.500,00 mensais", "BRL", 8500, 8500, "month"),
    ("Faixa: R$ 10k - R$ 14k", "R$ 10k - R$ 14k", "BRL", 10000, 14000, ""),
    ("Remuneração de R$ 120.000 por ano", "R$ 120.000 por ano", "BRL", 120000, 120000, "year"),
    ("Pay range: $90,000 to $120,000 per year", "$90,000 to $120,000 per year", "USD", 90000, 120000, "year"),
    ("Bolsa de R$ 2.000 a 2.500", "R$ 2.000 a 2.500", "BRL", 2000, 2500, ""),
    ("Salário: 7.000 a 9.000 por mês", "Salário: 7.000 a 9.000 por mês", "BRL", 7000, 9000, "month"),
    ("€ 4.000,50 / month", "€ 4.000,50 / month", "EUR", 4000.5, 4000.5, "month"),
    ("Valor hora: R$ 80/hora", "R$ 80/hora", "BRL", 80, 80, "hour"),
    ("Salário de 12 mil", "Salário de 12 mil", "BRL", 12000, 12000, ""),
])
def test_salary_parsing(text, shown, currency, low, high, period):
    s = ex.salary(_job(), text, "pt" if "Pay" not in text else "en")
    assert (s.text, s.currency, s.low, s.high, s.period) == (shown, currency, low, high, period)


def test_salary_skips_benefit_amounts_and_to_agree():
    assert ex.salary(_job(), "Auxílio home office de R$ 150\nVale-refeição R$ 900", "pt").text == "Não informado"
    assert ex.salary(_job(), "Salário: a combinar", "pt").text == "Não informado"


def test_salary_from_source_extra_and_dollar_sign_in_pt_job():
    s = ex.salary(_job(extra={"remuneracao": "$ 8.000"}), "", "pt")
    assert (s.currency, s.high) == ("BRL", 8000)


@pytest.mark.parametrize("currency, high, period, expected", [
    ("BRL", 9000, "month", 9000),
    ("BRL", 120000, "year", 10000),
    ("BRL", 96000, "", 8000),   # no period and a big value: yearly
    ("BRL", 9000, "", 9000),
    ("BRL", 80, "hour", None),
    ("USD", 9000, "month", None),
    ("BRL", None, "", None),
])
def test_monthly_brl_high(currency, high, period, expected):
    assert ex.Salary("x", currency, high, high, period).monthly_brl_high() == expected


# ---------------- contract, health plan, benefits, status ----------------

@pytest.mark.parametrize("title, text, extra, expected", [
    ("Dev", "Contratação CLT com benefícios.", {}, "CLT"),
    ("Dev", "Modelo de contratação: PJ.", {}, "PJ"),
    ("Dev", "Aceitamos CLT ou PJ.", {}, "CLT ou PJ"),
    ("Dev", "Regime cooperado.", {}, "Cooperado"),
    ("Estagiário de Dados", "Bolsa auxílio.", {}, "Estágio"),
    ("Dev", "Independent contractor agreement.", {}, "PJ"),
    ("Dev", "Venha com a gente.", {}, "Não informado"),
    ("Dev", "", {"contrato": "Efetivo"}, "CLT"),
])
def test_contract(title, text, extra, expected):
    assert ex.contract(_job(title, extra=extra), text) == expected


@pytest.mark.parametrize("text, expected", [
    ("Oferecemos assistência médica Bradesco.", "Sim"),
    ("Medical, dental and vision coverage.", "Sim"),
    ("Esta vaga não oferece plano de saúde.", "Não"),
    ("Vale-refeição e Gympass.", "Não informado"),
])
def test_health_plan(text, expected):
    assert ex.health_plan(text) == expected


def test_benefits_without_section_uses_benefit_sentences_and_source_extra():
    text = "Você vai criar APIs. Oferecemos vale-refeição e seguro de vida. Trabalho em equipe."
    assert ex.benefits(_job(), ex.split_sections(text), text) == "Oferecemos vale-refeição e seguro de vida"
    assert ex.benefits(_job(extra={"beneficios": ["VR", "VA"]}), {}, "") == "VR; VA"
    assert ex.benefits(_job(), {}, "Nada aqui.") == "Não informado"


@pytest.mark.parametrize("text, closed", [
    ("Esta vaga não está mais disponível.", True),
    ("We are no longer accepting applications.", True),
    ("Vaga aberta, venha!", False),
])
def test_is_closed(text, closed):
    assert ex.is_closed(text) is closed


@pytest.mark.parametrize("text, abroad", [
    ("Candidates must be based in the US.", True),
    ("Must be authorized to work in the United States.", True),
    ("US only.", True),
    ("We hire across Latin America.", False),
])
def test_abroad_only(text, abroad):
    assert ex.abroad_only(text) is abroad


# ---------------- language and deadline ----------------

def test_language():
    assert ex.language(PT_JOB) == "pt"
    assert ex.language(EN_JOB) == "en"
    assert ex.language("") == "pt"


@pytest.mark.parametrize("text, extra, expected", [
    ("Inscrições até 20/12/2026.", {}, "20/12/2026"),
    ("Candidaturas abertas até 5 de janeiro de 2027", {}, "5 de janeiro de 2027"),
    ("Apply by January 10, 2027", {}, "January 10, 2027"),
    ("Sem prazo.", {}, ""),
    ("", {"prazo": "31/01"}, "31/01"),
])
def test_deadline(text, extra, expected):
    assert ex.deadline(_job(extra=extra), text) == expected


# ---------------- sections ----------------

def test_sections_inline_headers_in_a_single_line():
    text = ("Somos uma fintech. O que você vai fazer: criar APIs em Go; manter serviços. "
            "Requisitos: Go e Kafka. Benefícios: VR e plano de saúde.")
    s = ex.split_sections(text)
    assert s["activities"] == ["criar APIs em Go; manter serviços."]
    assert s["requirements"] == ["Go e Kafka."]
    assert s["benefits"] == ["VR e plano de saúde."]


def test_sections_markdown_headers_and_role_fallback():
    text = "## About the role\nYou will build data products.\n**Qualifications**\n- SQL\n- Python\n"
    f = ex.extract_fields(_job("Data Engineer", text))
    assert f.activities == "You will build data products"
    assert f.requirements == "SQL; Python"


def test_without_sections_first_sentences_and_requirement_like_sentences():
    text = ("A Acme cresce rápido. Você vai cuidar das cargas noturnas. Experiência com Airflow é obrigatória. "
            "Conhecimento em SQL. Time pequeno.")
    acts, reqs = ex.activities_and_requirements(_job(), ex.split_sections(text), text)
    assert reqs == "Experiência com Airflow é obrigatória; Conhecimento em SQL"
    assert acts == "A Acme cresce rápido; Você vai cuidar das cargas noturnas; Time pequeno"


def test_requirements_from_source_extra_and_only_nice_to_have():
    acts, reqs = ex.activities_and_requirements(_job(extra={"criterios": "Python; SQL"}), {}, "")
    assert (acts, reqs) == ("Não informado", "Python; SQL")
    text = "Diferenciais:\n- dbt\n"
    acts, reqs = ex.activities_and_requirements(_job(), ex.split_sections(text), text)
    assert reqs == "Diferenciais: dbt"


def test_long_fields_are_cut_at_item_boundaries():
    items = [f"- Item número {i} " + "x" * 80 for i in range(30)]
    text = "Requisitos:\n" + "\n".join(items)
    _, reqs = ex.activities_and_requirements(_job(), ex.split_sections(text), text)
    assert len(reqs) <= ex.MAX_FIELD and reqs.startswith("Item número 0") and reqs.count(";") >= 5
    huge = "Requisitos:\n- " + "palavra " * 300
    _, reqs = ex.activities_and_requirements(_job(), ex.split_sections(huge), huge)
    assert len(reqs) <= ex.MAX_FIELD and reqs.endswith("…")


def test_deadline_alone_becomes_activities():
    f = ex.extract_fields(_job("Dev", "Inscrições até 10/01."))
    assert f.as_contract()["atividades"].endswith("Prazo de inscrição: 10/01")


# ---------------- track ----------------

def test_track_rules():
    cat = default_catalog()
    assert cat.track_of("Desenvolvedor Backend Go", "APIs em Go com gRPC e RabbitMQ") == "Backend"
    assert cat.track_of("Vaga de tecnologia", "") == "Misto"
    mixed = "Airflow, Spark, Databricks, dbt, LangChain, RAG, embeddings, agentes de IA, LangGraph"
    assert cat.track_of("Engenheiro de Software", mixed) == "Misto"


def test_catalog_built_from_a_small_dict():
    cat = Catalog.build({
        "backend": {"titulos": ["Desenvolvedor(a) Backend"], "palavras_chave": ["Go", "Python"]},
        "engenharia_de_dados": {"titulos": ["Engenheiro/a de Dados"], "palavras_chave": ["Airflow", "Python"]},
        "nova_area": {"titulos": ["Cargo Novo"], "palavras_chave": ["Coisa"]},
    })
    assert cat.title_area("Desenvolvedora Backend Pleno") is None  # gender variants must be in the catalog
    assert cat.title_area("Desenvolvedor Backend Sr") == "backend"
    assert cat.title_area("Engenheiro de Dados") == "engenharia_de_dados"
    assert "python" not in cat.track_keywords["Backend"]  # shared keyword does not tell tracks apart
    assert cat.track_of("Cargo Novo", "") == "Misto"
    assert cat.label("Cargo Novo", "Misto", "en") == "Software & Data Engineering"
    assert cat.label("Desenvolvedor Backend", "Backend", "pt") == "Desenvolvimento Backend"


def test_catalog_skips_titles_that_normalize_to_nothing():
    cat = Catalog.build({"backend": {"titulos": ["(a)", "Desenvolvedor Backend"], "palavras_chave": ["Go"]}})
    assert [t for t, _ in cat.titles] == [normalize_title("Desenvolvedor Backend")]
