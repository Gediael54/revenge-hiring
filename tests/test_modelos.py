from datetime import datetime, timedelta, timezone

from falsos import vaga
from vagas import curriculo_pdf
from vagas.filtros import Filtro, modalidade_normalizada

CFG = {"incluir": "(dados)", "excluir": "(estagio)", "localizacao_ok": "(brasil)", "dias_max": 3}


def test_modalidade_normalizada():
    assert modalidade_normalizada("Home Office") == "Remoto"
    assert modalidade_normalizada("hybrid") == "Híbrido"
    assert modalidade_normalizada("On-site") == "Presencial"
    assert modalidade_normalizada(None) == "" and modalidade_normalizada("flexível") == ""


def test_filtro_recente_sem_data_e_data_sem_fuso():
    f = Filtro(CFG)
    assert f.recente(vaga())  # sem data: deixa passar
    assert f.recente(vaga(published_at=datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=1)))  # sem fuso = UTC
    assert not f.recente(vaga(published_at=datetime.now(timezone.utc) - timedelta(days=4)))


def test_filtro_vaga_da_busca_web_dispensa_localizacao():
    f = Filtro(CFG)
    assert not f.local_aceito(vaga(location="Berlin"))
    assert f.local_aceito(vaga(location="Berlin", extra={"via_web": True}))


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
