from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

from vagas import curriculo_pdf
from vagas.filtros import Filtro
from vagas.fontes import gupy, linkedin
from vagas.google_api import COLUNAS, _achar_coluna
from vagas.modelos import PORTAL_DIRETO, Vaga, chave_empresa_titulo, limpar_html, normalizar_url

FIX = Path(__file__).parent / "fixtures"
CFG = yaml.safe_load((Path(__file__).parents[1] / "config" / "fontes.yaml").read_text(encoding="utf-8"))


def test_normalizar_url_linkedin_ignora_slug_e_rastreio():
    a = normalizar_url("https://br.linkedin.com/jobs/view/engenheiro-de-dados-123456789?trk=x")
    b = normalizar_url("https://www.linkedin.com/jobs/view/123456789/")
    assert a == b == "linkedin.com/jobs/view/123456789"


def test_normalizar_url_tira_query_e_www():
    assert normalizar_url("https://www.Exemplo.gupy.io/jobs/99?jobBoardSource=x#a") == "exemplo.gupy.io/jobs/99"


def test_chave_empresa_titulo_ignora_acento_e_caixa():
    assert chave_empresa_titulo("Itaú", "Engenheiro de IA") == chave_empresa_titulo("ITAU", "engenheiro de ia")


def test_limpar_html():
    assert limpar_html("&lt;p&gt;Olá&lt;/p&gt;&lt;ul&gt;&lt;li&gt;SQL&lt;/li&gt;&lt;/ul&gt;") == "Olá\n- SQL"


def test_linkedin_cartoes():
    (v,) = linkedin.ler_cartoes((FIX / "linkedin_busca.html").read_text())
    assert v.titulo == "Engenheiro de Dados Pleno"
    assert v.empresa == "Empresa & Cia"
    assert v.url == "https://www.linkedin.com/jobs/view/123456789"
    assert v.publicada_em == datetime(2026, 12, 14)


def test_linkedin_detalhe():
    html = """<div class="show-more-less-html__markup">Vaga <b>remota</b><br>Python</div>
    <h3 class="description__job-criteria-subheader">Nível de experiência</h3>
    <span class="description__job-criteria-text description__job-criteria-text--criteria">Pleno</span>"""
    desc, crit = linkedin.ler_detalhe(html)
    assert "remota" in desc and "Python" in desc
    assert crit == {"Nível de experiência": "Pleno"}


def test_gupy_next_data():
    (v,) = gupy.ler_pagina((FIX / "gupy_busca.html").read_text())
    assert v.empresa == "Exemplo"
    assert v.modalidade == "Remoto"
    assert v.url == "https://exemplo.gupy.io/job/abc"
    assert v.descricao == "SQL e Python"


def _vaga(titulo, local="Brazil", fonte="Greenhouse (x)", dias=1):
    return Vaga(fonte, PORTAL_DIRETO, titulo, "X", "https://x", localizacao=local,
                publicada_em=datetime.now(timezone.utc) - timedelta(days=dias))


def test_filtro():
    f = Filtro(CFG["filtro"])
    assert f.passa(_vaga("Senior Data Engineer"))
    assert f.passa(_vaga("AI Engineer - Agents & MCP"))
    assert f.passa(_vaga("Engenheiro de Agentes de IA"))
    assert not f.passa(_vaga("Agente Stone - Consultor(a) Comercial Externo"))
    assert f.passa(_vaga("Engenheiro de Inteligência Artificial Pleno - Setor Marketing", fonte="Gupy"))
    assert not f.passa(_vaga("Product Designer, AI"))
    assert not f.passa(_vaga("Estágio em Dados", fonte="Gupy"))
    assert not f.passa(_vaga("Data Engineer", local="Berlin, Germany"))
    assert f.passa(_vaga("Data Engineer", local="Berlin", fonte="LinkedIn Vagas"))
    assert not f.passa(_vaga("Data Engineer", dias=30))


def test_achar_coluna_por_prefixo_sem_acento():
    cab = ["Data da Coleta", "Titulo da Vaga", "Atividades (O que sera realizado)", "Curriculo PDF"]
    assert _achar_coluna(cab, "Título da Vaga") == 1
    assert _achar_coluna(cab, COLUNAS[6]) == 2
    assert _achar_coluna(cab, "Currículo PDF (Link)") == 3
    assert _achar_coluna(cab, "Benefícios") is None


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


def test_solides_payload_next():
    from vagas.fontes import solides

    (v,) = solides.ler_pagina((FIX / "solides_busca.html").read_text())
    assert v.titulo == "Engenheiro(a) de Dados Pleno"
    assert v.empresa == "Empresa Exemplo"
    assert v.url == "https://vagas.solides.com.br/vaga/123"
    assert v.localizacao == "Recife, PE"
    assert v.modalidade == "Híbrido"
    assert v.extra["beneficios"] == "Plano de saúde"


def test_inhire_lista(monkeypatch):
    from vagas.fontes import inhire

    resposta = {"tenantName": "Empresa X", "jobsPage": [
        {"jobId": "abc", "displayName": "Analista de Dados", "status": "published", "workplaceType": "Remote", "location": "Brasil"},
        {"jobId": "old", "displayName": "Vaga fechada", "status": "closed"},
    ]}
    chamadas = []

    def falso_get_json(url, headers=None):
        chamadas.append(headers)
        return resposta

    monkeypatch.setattr(inhire, "get_json", falso_get_json)
    (v,) = inhire.coletar(["empresax"])
    assert chamadas == [{"X-Tenant": "empresax"}]
    assert v.url == "https://empresax.inhire.app/vagas/abc"
    assert v.modalidade == "Remoto" and v.empresa == "Empresa X"


def test_filtro_perfil_backend_e_remoto():
    f = Filtro(CFG["filtro"], CFG["preferencias"]["modalidades"])
    assert f.passa(_vaga("Desenvolvedor Python Pleno", fonte="Gupy"))
    assert f.passa(_vaga("Senior Applied AI Engineer - Sales Agents"))
    assert not f.passa(_vaga("Analista de BI Sênior", fonte="Gupy"))
    assert not f.passa(_vaga("Desenvolvedor Front-end React", fonte="Gupy"))
    remoto = _vaga("Engenheiro de Dados", fonte="Gupy")
    remoto.modalidade = "Remoto"
    hibrido = _vaga("Engenheiro de Dados", fonte="Gupy")
    hibrido.modalidade = "Híbrido"
    sem_info = _vaga("Engenheiro de Dados", fonte="Gupy")
    assert f.passa(remoto) and not f.passa(hibrido) and f.passa(sem_info)


def test_gupy_board_ignora_banco_de_talentos():
    (v,) = gupy.ler_board((FIX / "gupy_board.html").read_text(), "bancoexemplo")
    assert v.url == "https://bancoexemplo.gupy.io/jobs/1"
    assert v.empresa == "Banco Exemplo" and v.modalidade == "Remoto" and v.localizacao == "Recife, PE"
