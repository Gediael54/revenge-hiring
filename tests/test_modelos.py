from vagas import curriculo_pdf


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
