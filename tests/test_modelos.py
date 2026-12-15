from datetime import datetime, timedelta, timezone

from falsos import vaga
from vagas import curriculo_pdf
from vagas.filtros import Filtro, modalidade_normalizada
from vagas.modelos import data_iso, limpar_html, normalizar_url

CFG = {"incluir": "(dados)", "excluir": "(estagio)", "localizacao_ok": "(brasil)", "dias_max": 3}


def test_chaves_da_vaga():
    v = vaga("Engenheiro de Dados — Sênior", empresa="Itaú", url="https://www.linkedin.com/jobs/view/eng-42?trk=1")
    assert v.chave_url == "linkedin.com/jobs/view/42"
    assert v.chave_titulo == "itau|engenheiro de dados senior"


def test_normalizar_url_vazia_e_linkedin_sem_id():
    assert normalizar_url("") == "" and normalizar_url(None) == "" and normalizar_url("   ") == ""
    assert normalizar_url("https://br.linkedin.com/company/acme/") == "linkedin.com/company/acme"


def test_data_iso():
    assert data_iso(None) is None and data_iso("") is None
    assert data_iso("ontem") is None
    assert data_iso("2026-12-14T10:00:00Z") == datetime(2026, 12, 14, 10, tzinfo=timezone.utc)
    assert data_iso("2026-12-14") == datetime(2026, 12, 14)


def test_limpar_html_vazio_e_script():
    assert limpar_html("") == "" and limpar_html(None) == ""
    assert limpar_html("<p>a</p><script>alert(1)</script><style>p{}</style><p>b&nbsp; c</p>") == "a\nb c"


def test_modalidade_normalizada():
    assert modalidade_normalizada("Home Office") == "Remoto"
    assert modalidade_normalizada("hybrid") == "Híbrido"
    assert modalidade_normalizada("On-site") == "Presencial"
    assert modalidade_normalizada(None) == "" and modalidade_normalizada("flexível") == ""


def test_filtro_recente_sem_data_e_data_sem_fuso():
    f = Filtro(CFG)
    assert f.recente(vaga())  # sem data: deixa passar
    assert f.recente(vaga(publicada_em=datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=1)))  # sem fuso = UTC
    assert not f.recente(vaga(publicada_em=datetime.now(timezone.utc) - timedelta(days=4)))


def test_filtro_vaga_da_busca_web_dispensa_localizacao():
    f = Filtro(CFG)
    assert not f.local_aceito(vaga(localizacao="Berlin"))
    assert f.local_aceito(vaga(localizacao="Berlin", extra={"via_web": True}))


def test_pdf_com_projetos_certificacoes_e_ingles(tmp_path):
    cv = {
        "nome": "John Doe", "subtitulo": "Data Engineer", "contatos": [], "resumo": "Summary",
        "competencias": [], "experiencias": [{"cargo": "Dev", "empresa": "Acme", "periodo": "2020", "local": "Remote",
                                              "topicos": ["Built ETL"]}],
        "projetos": [{"nome": "Lakehouse", "descricao": "Delta & Spark"}],
        "formacao": [{"curso": "CS", "instituicao": "Uni", "periodo": "2015-2019"}],
        "certificacoes": ["AWS SAA"], "idiomas": [],
    }
    destino = curriculo_pdf.gerar(cv, "en", tmp_path / "sub" / "cv.pdf")
    dados = destino.read_bytes()
    assert dados.startswith(b"%PDF") and b"John Doe" in dados


def test_pdf_idioma_desconhecido_usa_portugues(tmp_path):
    destino = curriculo_pdf.gerar({"nome": "Ana"}, "es", tmp_path / "cv.pdf")
    assert destino.exists()
