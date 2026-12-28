from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

from vagas import curriculo_pdf
from vagas.filtros import Filtro
from app.modules.collection.sources.job_ad import DIRECT, JobAd

CFG = yaml.safe_load((Path(__file__).parents[1] / "config" / "fontes.yaml").read_text(encoding="utf-8"))


def _vaga(titulo, local="Brazil", source="Greenhouse (x)", dias=1):
    return JobAd(source, DIRECT, titulo, "X", "https://x", location=local,
                published_at=datetime.now(timezone.utc) - timedelta(days=dias))


def test_filtro():
    f = Filtro(CFG["filtro"])
    assert f.passa(_vaga("Senior Data Engineer"))
    assert f.passa(_vaga("AI Engineer - Agents & MCP"))
    assert f.passa(_vaga("Engenheiro de Agentes de IA"))
    assert not f.passa(_vaga("Agente Stone - Consultor(a) Comercial Externo"))
    assert f.passa(_vaga("Engenheiro de Inteligência Artificial Pleno - Setor Marketing", source="Gupy"))
    assert f.passa(_vaga("Product Designer, AI"))  # da área (IA): o Claude decide
    assert not f.passa(_vaga("Vendedor Interno"))
    assert not f.passa(_vaga("Estágio em Dados", source="Gupy"))
    assert not f.passa(_vaga("Data Engineer", local="Berlin, Germany"))
    assert f.passa(_vaga("Data Engineer", local="Berlin", source="LinkedIn Vagas"))
    # how recent a job is belongs to the collection window (vagas.collection), not to the profile filter
    assert f.passa(_vaga("Data Engineer", dias=30)) and not f.recente(_vaga("Data Engineer", dias=30))


def test_pdf(tmp_path):
    cv = {
        "nome": "Maria Exemplo", "subtitulo": "Engenheira de Dados",
        "contatos": [{"texto": "maria@example.com", "url": "mailto:maria@example.com"}, {"texto": "Recife, PE"}],
        "resumo": "Resumo & detalhes <com> caracteres especiais.",
        "competencias": [{"categoria": "Linguagens", "itens": "SQL, Python"}],
        "experiencias": [{"cargo": "Analista", "empresa": "Exemplo", "periodo": "2023 - atual", "topicos": ["Reduzi SLA", "Montei Lakehouse"]}],
        "formacao": [{"curso": "Ciência da Computação", "instituicao": "Universidade"}],
        "idiomas": ["Inglês intermediário"],
    }
    nome = curriculo_pdf.nome_arquivo("CI&T", "Data Engineer, Brazil", "2026-12-15")
    assert nome == "Curriculo_CI_T_Data_Engineer_Brazil_2026-12-15.pdf"
    destino = curriculo_pdf.gerar(cv, "pt", tmp_path / nome)
    assert destino.read_bytes().startswith(b"%PDF")


def test_filtro_perfil_backend_e_remoto():
    f = Filtro(CFG["filtro"], CFG["preferencias"]["modalidades"])
    assert f.passa(_vaga("Desenvolvedor Python Pleno", source="Gupy"))
    assert f.passa(_vaga("Senior Applied AI Engineer - Sales Agents"))
    # filtro rápido só barra o que é claramente de fora; BI e front-end ficam para o Claude e a página
    assert f.passa(_vaga("Analista de BI Sênior", source="Gupy"))
    assert f.passa(_vaga("Desenvolvedor Front-end React", source="Gupy"))
    assert not f.passa(_vaga("Recepcionista", source="Gupy"))
    remoto = _vaga("Engenheiro de Dados", source="Gupy")
    remoto.work_mode = "Remoto"
    hibrido = _vaga("Engenheiro de Dados", source="Gupy")
    hibrido.work_mode = "Híbrido"
    sem_info = _vaga("Engenheiro de Dados", source="Gupy")
    assert f.passa(remoto) and not f.passa(hibrido) and f.passa(sem_info)

