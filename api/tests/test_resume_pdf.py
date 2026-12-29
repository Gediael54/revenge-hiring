from pathlib import Path

from app.modules.resumes import pdf


def test_projects_certifications_and_english_titles(tmp_path: Path) -> None:
    cv = {
        "nome": "John Doe",
        "subtitulo": "Data Engineer",
        "contatos": [],
        "resumo": "Summary",
        "competencias": [],
        "experiencias": [
            {
                "cargo": "Dev",
                "empresa": "Acme",
                "periodo": "2020",
                "local": "Remote",
                "topicos": ["Built ETL"],
            }
        ],
        "projetos": [{"nome": "Lakehouse", "descricao": "Delta & Spark"}],
        "formacao": [{"curso": "CS", "instituicao": "Uni", "periodo": "2015-2019"}],
        "certificacoes": ["AWS SAA"],
        "idiomas": [],
    }
    target = pdf.write_pdf(cv, "en", tmp_path / "sub" / "cv.pdf")
    content = target.read_bytes()
    assert content.startswith(b"%PDF") and b"John Doe" in content


def test_an_unknown_language_uses_portuguese(tmp_path: Path) -> None:
    target = pdf.write_pdf({"nome": "Ana"}, "es", tmp_path / "cv.pdf")
    assert target.exists()


def test_the_file_and_its_name(tmp_path: Path) -> None:
    cv = {
        "nome": "Maria Exemplo",
        "subtitulo": "Engenheira de Dados",
        "contatos": [
            {"texto": "maria@example.com", "url": "mailto:maria@example.com"},
            {"texto": "Recife, PE"},
        ],
        "resumo": "Resumo & detalhes <com> caracteres especiais.",
        "competencias": [{"categoria": "Linguagens", "itens": "SQL, Python"}],
        "experiencias": [
            {
                "cargo": "Analista",
                "empresa": "Exemplo",
                "periodo": "2023 - atual",
                "topicos": ["Reduzi SLA", "Montei Lakehouse"],
            }
        ],
        "formacao": [{"curso": "Ciência da Computação", "instituicao": "Universidade"}],
        "idiomas": ["Inglês intermediário"],
    }
    name = pdf.file_name("CI&T", "Data Engineer, Brazil", "2026-12-15")
    assert name == "Curriculo_CI_T_Data_Engineer_Brazil_2026-12-15.pdf"
    target = pdf.write_pdf(cv, "pt", tmp_path / name)
    assert target.read_bytes().startswith(b"%PDF")
