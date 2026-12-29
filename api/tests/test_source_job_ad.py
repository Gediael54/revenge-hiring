"""A job as the sources give it: its keys, dates and text."""

from datetime import UTC, datetime

from app.modules.collection.sources.job_ad import clean_html, company_title_key, iso_date, normalize_url
from tests.source_fakes import job_ad


def test_a_linkedin_link_is_its_number() -> None:
    a = normalize_url("https://br.linkedin.com/jobs/view/engenheiro-de-dados-123456789?trk=x")
    b = normalize_url("https://www.linkedin.com/jobs/view/123456789/")
    assert a == b == "linkedin.com/jobs/view/123456789"


def test_a_link_without_query_and_www() -> None:
    assert (
        normalize_url("https://www.Exemplo.gupy.io/jobs/99?jobBoardSource=x#a") == "exemplo.gupy.io/jobs/99"
    )


def test_the_title_key_ignores_accents_and_case() -> None:
    assert company_title_key("Itaú", "Engenheiro de IA") == company_title_key("ITAU", "engenheiro de ia")


def test_clean_html() -> None:
    assert clean_html("&lt;p&gt;Olá&lt;/p&gt;&lt;ul&gt;&lt;li&gt;SQL&lt;/li&gt;&lt;/ul&gt;") == "Olá\n- SQL"


def test_the_keys_of_a_job() -> None:
    v = job_ad(
        title="Engenheiro de Dados — Sênior",
        company="Itaú",
        url="https://www.linkedin.com/jobs/view/eng-42?trk=1",
    )
    assert v.url_key == "linkedin.com/jobs/view/42"
    assert v.title_key == "itau|engenheiro de dados senior"


def test_an_empty_link_and_linkedin_without_a_number() -> None:
    assert normalize_url("") == "" and normalize_url(None) == "" and normalize_url("   ") == ""
    assert normalize_url("https://br.linkedin.com/company/acme/") == "linkedin.com/company/acme"


def test_iso_date() -> None:
    assert iso_date(None) is None and iso_date("") is None
    assert iso_date("ontem") is None
    assert iso_date("2026-12-14T10:00:00Z") == datetime(2026, 12, 14, 10, tzinfo=UTC)
    assert iso_date("2026-12-14") == datetime(2026, 12, 14)


def test_clean_html_empty_and_script() -> None:
    assert clean_html("") == "" and clean_html(None) == ""
    assert clean_html("<p>a</p><script>alert(1)</script><style>p{}</style><p>b&nbsp; c</p>") == "a\nb c"
