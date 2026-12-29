from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

from vagas import curriculo_pdf
from app.modules.collection.base_sites import base_sites
from app.modules.collection.job_filter import JobFilter
from app.modules.collection.sources.job_ad import DIRECT, JobAd

CFG = yaml.safe_load((Path(__file__).parents[1] / "config" / "fontes.yaml").read_text(encoding="utf-8"))


def _vaga(titulo, local="Brazil", source="Greenhouse (x)", dias=1):
    return JobAd(source, DIRECT, titulo, "X", "https://x", location=local,
                published_at=datetime.now(timezone.utc) - timedelta(days=dias))


def test_filtro():
    f = JobFilter(CFG["filtro"])
    assert f.accepts(_vaga("Senior Data Engineer"))
    assert f.accepts(_vaga("AI Engineer - Agents & MCP"))
    assert f.accepts(_vaga("Engenheiro de Agentes de IA"))
    assert not f.accepts(_vaga("Agente Stone - Consultor(a) Comercial Externo"))
    assert f.accepts(_vaga("Engenheiro de Inteligência Artificial Pleno - Setor Marketing", source="Gupy"))
    assert f.accepts(_vaga("Product Designer, AI"))  # da área (IA): o Claude decide
    assert not f.accepts(_vaga("Vendedor Interno"))
    assert not f.accepts(_vaga("Estágio em Dados", source="Gupy"))
    assert not f.accepts(_vaga("Data Engineer", local="Berlin, Germany"))
    assert f.accepts(_vaga("Data Engineer", local="Berlin", source="LinkedIn Vagas"))
    # how recent a job is belongs to the collection window (app.modules.collection.daily), not to the profile filter
    assert f.accepts(_vaga("Data Engineer", dias=30)) and not f.is_recent(_vaga("Data Engineer", dias=30))


def test_the_real_config_covers_the_whole_base():
    base = base_sites(CFG)
    assert len(base) > 100
    assert all(x["url"].startswith("https://") and x["empresa"] for x in base)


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
    f = JobFilter(CFG["filtro"], CFG["preferencias"]["modalidades"])
    assert f.accepts(_vaga("Desenvolvedor Python Pleno", source="Gupy"))
    assert f.accepts(_vaga("Senior Applied AI Engineer - Sales Agents"))
    # filtro rápido só barra o que é claramente de fora; BI e front-end ficam para o Claude e a página
    assert f.accepts(_vaga("Analista de BI Sênior", source="Gupy"))
    assert f.accepts(_vaga("Desenvolvedor Front-end React", source="Gupy"))
    assert not f.accepts(_vaga("Recepcionista", source="Gupy"))
    remoto = _vaga("Engenheiro de Dados", source="Gupy")
    remoto.work_mode = "Remoto"
    hibrido = _vaga("Engenheiro de Dados", source="Gupy")
    hibrido.work_mode = "Híbrido"
    sem_info = _vaga("Engenheiro de Dados", source="Gupy")
    assert f.accepts(remoto) and not f.accepts(hibrido) and f.accepts(sem_info)

