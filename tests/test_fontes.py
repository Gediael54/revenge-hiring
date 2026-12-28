"""Fontes de vagas com payloads sintéticos no formato das APIs reais (sem rede)."""
import json
from datetime import date, datetime, timezone

import pytest

from falsos import Resposta, bloquear_rede, falso_get_json  # noqa: F401
from vagas import http
from vagas.fontes import ats, corporativos, gupy, inhire, linkedin, solides, web
from vagas.llm import ErroLLM
from vagas.modelos import PLATAFORMA, PORTAL_DIRETO

pytestmark = pytest.mark.usefixtures("bloquear_rede")


def falso_pedir(respostas, chamadas=None):
    """pedir falso: respostas é função (metodo, url, kw) -> Resposta|None."""

    def _pedir(metodo, url, **kw):
        if chamadas is not None:
            chamadas.append((metodo, url, kw))
        return respostas(metodo, url, kw)

    return _pedir


# ---------------- Greenhouse ----------------

def test_greenhouse(monkeypatch):
    chamadas = []
    respostas = {
        "https://boards-api.greenhouse.io/v1/boards/nubank/jobs?content=true": {"jobs": [
            {"title": "Data Engineer", "company_name": "Nubank", "absolute_url": "https://boards.greenhouse.io/nubank/jobs/1",
             "location": {"name": "São Paulo, Brazil"}, "first_published": "2026-12-14T10:00:00Z",
             "updated_at": "2026-12-15T00:00:00Z", "content": "&lt;p&gt;SQL&lt;/p&gt;"},
            {"title": "Sem empresa", "absolute_url": "https://x/2", "location": None, "updated_at": "2026-12-13T00:00:00-03:00"},
        ]},
        # board fora do ar: get_json devolve None
    }
    monkeypatch.setattr(ats, "get_json", falso_get_json(respostas, chamadas))
    a, b = ats.greenhouse(["nubank", "fora"])
    assert len(chamadas) == 2
    assert (a.fonte, a.tipo_fonte, a.empresa, a.localizacao, a.descricao) == (
        "Greenhouse (Nubank)", PORTAL_DIRETO, "Nubank", "São Paulo, Brazil", "SQL")
    assert a.publicada_em == datetime(2026, 12, 14, 10, tzinfo=timezone.utc)
    # sem company_name herda a empresa da vaga anterior do mesmo board
    assert b.empresa == "Nubank" and b.localizacao == "" and b.publicada_em.day == 13


# ---------------- Lever ----------------

def test_lever(monkeypatch):
    dados = [
        {"text": "Backend Engineer", "hostedUrl": "https://jobs.lever.co/acme/1", "workplaceType": "remote",
         "createdAt": 1765800000000, "categories": {"allLocations": ["Recife", "Remote - Brazil"], "location": "Recife"},
         "descriptionPlain": "Sobre a vaga", "lists": [{"text": "Requisitos", "content": "<li>Python</li>"}],
         "additionalPlain": "Benefícios"},
        {"text": "Sem data", "hostedUrl": "https://jobs.lever.co/acme/2", "categories": {"location": "Lisboa"}},
    ]
    monkeypatch.setattr(ats, "get_json", falso_get_json(
        lambda url, kw: dados if "acme" in url else {"ok": False, "error": "Document not found"}))
    a, b = ats.lever(["acme", "inexistente"])
    assert a.fonte == "Lever (acme)" and a.empresa == "acme" and a.modalidade == "remote"
    assert a.localizacao == "Recife, Remote - Brazil"
    assert a.publicada_em == datetime.fromtimestamp(1765800000, timezone.utc)
    assert a.descricao == "Sobre a vaga\nRequisitos:\n- Python\nBenefícios"
    assert b.localizacao == "Lisboa" and b.publicada_em is None and b.descricao == ""


# ---------------- Ashby ----------------

def test_ashby(monkeypatch):
    dados = {"jobs": [
        {"title": "AI Engineer", "jobUrl": "https://jobs.ashbyhq.com/acme/1", "location": "São Paulo",
         "secondaryLocations": [{"location": "Remote - Brazil"}, {}], "workplaceType": "Hybrid",
         "publishedAt": "2026-12-14T12:00:00.000+00:00", "descriptionPlain": "desc",
         "compensation": {"compensationTierSummary": "R$ 20k"}},
        {"title": "Oculta", "isListed": False},
        {"title": "Remota", "jobUrl": "https://jobs.ashbyhq.com/acme/3", "isRemote": True},
    ]}
    monkeypatch.setattr(ats, "get_json", falso_get_json({
        "https://api.ashbyhq.com/posting-api/job-board/acme?includeCompensation=true": dados}))
    a, c = ats.ashby(["acme", "vazia"])
    assert a.localizacao == "São Paulo, Remote - Brazil" and a.modalidade == "Hybrid"
    assert a.extra == {"remuneracao": "R$ 20k"} and a.descricao == "desc"
    assert a.publicada_em == datetime(2026, 12, 14, 12, tzinfo=timezone.utc)
    assert c.titulo == "Remota" and c.modalidade == "Remote" and c.extra == {"remuneracao": None}


# ---------------- SmartRecruiters ----------------

def test_smartrecruiters_lista_e_completa(monkeypatch):
    lista = {"content": [
        {"id": "744", "name": "Engenheiro de Dados", "company": {"name": "Visa"}, "releasedDate": "2026-12-14T09:00:00.000Z",
         "location": {"city": "São Paulo", "region": "SP", "remote": True}},
        {"id": "745", "name": "Analista", "location": {"hybrid": True}},
        {"id": "746", "name": "Presencial"},
    ]}
    detalhe = {"jobAd": {"sections": {
        "jobDescription": {"title": "Descrição", "text": "<p>Pipelines</p>"},
        "qualifications": {"title": "Requisitos", "text": "SQL"},
        "videos": [],  # seção que não é dict é ignorada
    }}}
    respostas = {
        "https://api.smartrecruiters.com/v1/companies/visa/postings?country=br&limit=100": lista,
        "https://api.smartrecruiters.com/v1/companies/visa/postings/744": detalhe,
    }
    monkeypatch.setattr(ats, "get_json", falso_get_json(respostas))
    a, b, c = ats.smartrecruiters(["visa", "fora"])
    assert a.url == "https://jobs.smartrecruiters.com/visa/744" and a.empresa == "Visa"
    assert a.localizacao == "São Paulo, SP, Brasil" and a.modalidade == "Remote"
    assert b.empresa == "visa" and b.localizacao == "Brasil" and b.modalidade == "Hybrid"
    assert c.modalidade == ""

    ats.smartrecruiters_completar(a)
    assert a.descricao == "Descrição\nPipelines\nRequisitos\nSQL"
    b.descricao = "intacta"
    ats.smartrecruiters_completar(b)  # detalhe fora do ar: não mexe
    assert b.descricao == "intacta"


# ---------------- Workday ----------------

WD = {"empresa": "PwC", "host": "pwc.wd3.myworkdayjobs.com", "tenant": "pwc", "site": "Global_Experienced_Careers"}


def test_workday_busca_por_termo_e_dedup(monkeypatch):
    chamadas = []
    base = "https://pwc.wd3.myworkdayjobs.com/wday/cxs/pwc/Global_Experienced_Careers"

    def resp(metodo, url, kw):
        if kw["json"]["searchText"] == "python Brazil":
            return None  # busca que falhou
        return Resposta({"jobPostings": [
            {"title": "Data Engineer", "externalPath": "/job/Sao-Paulo/Data-Engineer_R1", "locationsText": "São Paulo",
             "postedOn": "Posted Today"},
        ]})

    monkeypatch.setattr(ats, "pedir", falso_pedir(resp, chamadas))
    (v,) = ats.workday([WD], ["data", "python", "dados"])
    assert [c[2]["json"]["searchText"] for c in chamadas] == ["data Brazil", "python Brazil", "dados Brazil"]
    assert all(c[0] == "POST" and c[1] == f"{base}/jobs" for c in chamadas)
    assert chamadas[0][2]["json"] == {"appliedFacets": {}, "limit": 20, "offset": 0, "searchText": "data Brazil"}
    assert v.url == "https://pwc.wd3.myworkdayjobs.com/Global_Experienced_Careers/job/Sao-Paulo/Data-Engineer_R1"
    assert v.fonte == "Workday (PwC)" and v.localizacao == "São Paulo"
    assert v.extra == {"detalhe": f"{base}/job/Sao-Paulo/Data-Engineer_R1", "postado": "Posted Today"}


def test_workday_site_com_buscas_proprias_ignora_termos(monkeypatch):
    chamadas = []
    monkeypatch.setattr(ats, "pedir", falso_pedir(lambda m, u, kw: Resposta({}), chamadas))
    assert ats.workday([{**WD, "buscas": ["Brasil"]}], ["data", "python"]) == []
    assert [c[2]["json"]["searchText"] for c in chamadas] == ["Brasil"]


def test_workday_completar(monkeypatch):
    from falsos import vaga

    v = vaga(localizacao="São Paulo", extra={"detalhe": "https://wd/job/1"})
    monkeypatch.setattr(ats, "get_json", falso_get_json({"https://wd/job/1": {"jobPostingInfo": {
        "jobDescription": "<p>Spark</p>", "location": "Brazil - Remote", "startDate": "2026-12-14"}}}))
    ats.workday_completar(v)
    assert v.descricao == "Spark" and v.localizacao == "Brazil - Remote" and v.publicada_em == datetime(2026, 12, 14)

    w = vaga(localizacao="SP", extra={"detalhe": "https://wd/job/fora"})
    ats.workday_completar(w)  # detalhe indisponível: mantém local e data
    assert w.descricao == "" and w.localizacao == "SP" and w.publicada_em is None


# ---------------- Workable / Recruitee ----------------

def test_workable(monkeypatch):
    dados = {"name": "Acme", "jobs": [
        {"title": "Data Engineer", "url": "https://apply.workable.com/acme/j/1", "telecommuting": True,
         "locations": [{"city": "Recife", "country": "Brazil"}, {"country": "Portugal"}],
         "published_on": "2026-12-14", "description": "<p>dbt</p>"},
        {"title": "Outra", "shortlink": "https://apply.workable.com/j/2", "telecommuting": "false",
         "country": "Brazil", "city": None},
    ]}
    monkeypatch.setattr(ats, "get_json", falso_get_json(
        {"https://apply.workable.com/api/v1/widget/accounts/acme?details=true": dados}))
    a, b = ats.workable(["acme", "nada"])
    assert a.fonte == "Workable (Acme)" and a.localizacao == "Recife, Brazil; Portugal"
    assert a.modalidade == "Remote" and a.descricao == "dbt" and a.publicada_em == datetime(2026, 12, 14)
    assert b.url == "https://apply.workable.com/j/2" and b.localizacao == "Brazil" and b.modalidade == ""


def test_workable_sem_nome_usa_a_conta(monkeypatch):
    monkeypatch.setattr(ats, "get_json", falso_get_json(lambda u, kw: {"jobs": [{"title": "x", "url": "https://w/1"}]}))
    (v,) = ats.workable(["conta"])
    assert v.empresa == "conta" and v.localizacao == ""


def test_recruitee(monkeypatch):
    dados = {"offers": [
        {"title": "Engenheiro", "company_name": "Acme BR", "careers_url": "https://acme.recruitee.com/o/eng",
         "city": "Recife", "country": "Brazil", "remote": True, "published_at": "2026-12-14 10:00:00 UTC",
         "description": "<p>Python</p>", "requirements": None},
        {"title": "Híbrida", "careers_url": "https://acme.recruitee.com/o/h", "hybrid": True},
    ]}
    monkeypatch.setattr(ats, "get_json", falso_get_json({"https://acme.recruitee.com/api/offers/": dados}))
    a, b = ats.recruitee(["acme", "nada"])
    assert a.fonte == "Recruitee (Acme BR)" and a.localizacao == "Recife, Brazil" and a.modalidade == "Remote"
    assert a.descricao == "Python"
    assert b.empresa == "acme" and b.modalidade == "Hybrid" and b.localizacao == ""


# ---------------- Corporativos ----------------

EF = {"empresa": "Mercado Livre", "host": "mercadolibre.eightfold.ai", "dominio": "mercadolibre.com"}


def test_eightfold_busca_dedup_e_completa(monkeypatch):
    chamadas = []

    def resp(url, kw):
        if url.endswith("/search"):
            if kw["params"]["query"] == "ruim":
                return None
            return {"data": {"positions": [
                {"id": 99, "name": "Data Engineer", "locations": ["São Paulo, Brazil", "Remote"],
                 "workLocationOption": "remote_local", "postedTs": 1765800000},
                {"id": 100, "name": "Sem data", "workLocationOption": "lua"},
            ]}}
        return {"data": {"jobDescription": "<p>Kafka</p>"}}

    monkeypatch.setattr(corporativos, "get_json", falso_get_json(resp, chamadas))
    a, b = corporativos.eightfold([EF], ["dados", "ruim", "python"])
    busca = chamadas[0]
    assert busca[0] == "https://mercadolibre.eightfold.ai/api/pcsx/search"
    assert busca[1]["params"] == {"domain": "mercadolibre.com", "query": "dados", "location": "Brazil", "start": 0}
    assert len(chamadas) == 3
    assert a.url == "https://mercadolibre.eightfold.ai/careers/job/99" and a.fonte == "Portal Mercado Livre"
    assert a.localizacao == "São Paulo, Brazil; Remote" and a.modalidade == "Remoto"
    assert a.publicada_em == datetime.fromtimestamp(1765800000, timezone.utc)
    assert a.extra == {"eightfold": ("mercadolibre.eightfold.ai", "mercadolibre.com", 99)}
    assert b.modalidade == "" and b.publicada_em is None

    corporativos.eightfold_completar(a)
    assert a.descricao == "Kafka"
    assert chamadas[-1] == ("https://mercadolibre.eightfold.ai/api/pcsx/position_details",
                            {"params": {"position_id": 99, "domain": "mercadolibre.com"}})


def test_eightfold_completar_sem_resposta(monkeypatch):
    from falsos import vaga

    v = vaga(descricao="antiga", extra={"eightfold": ("h", "d", 1)})
    monkeypatch.setattr(corporativos, "get_json", falso_get_json({}))
    corporativos.eightfold_completar(v)
    assert v.descricao == ""


def test_amazon(monkeypatch):
    chamadas = []
    job = {"title": "Data Engineer", "job_path": "/en/jobs/123/data-engineer", "posted_date": "December 14, 2026",
           "normalized_location": "São Paulo, BRA", "description": "<p>AWS</p>", "basic_qualifications": "SQL",
           "preferred_qualifications": ""}
    sem_data = {"title": "Outra", "job_path": "/en/jobs/124/x", "posted_date": "ontem"}

    monkeypatch.setattr(corporativos, "get_json", falso_get_json(
        lambda u, kw: {"jobs": [job, sem_data]} if kw["params"]["base_query"] == "dados" else None, chamadas))
    a, b = corporativos.amazon(["dados", "python"])
    assert chamadas[0] == ("https://www.amazon.jobs/en/search.json", {"params": {
        "normalized_country_code[]": "BRA", "result_limit": 50, "offset": 0, "base_query": "dados"}})
    assert a.url == "https://www.amazon.jobs/en/jobs/123/data-engineer" and a.empresa == "Amazon"
    assert a.publicada_em == datetime(2026, 12, 14)
    assert a.descricao == "Descrição:\nAWS\nRequisitos:\nSQL"
    assert b.publicada_em is None and b.descricao == ""


def _capgemini_api(monkeypatch, answer):
    monkeypatch.setattr(http, "get_json", answer)
    monkeypatch.setattr(corporativos, "get_json", answer)


def test_capgemini_pagina_ate_lote_incompleto(monkeypatch):
    chamadas = []
    cheio = [{"title": f"Vaga {i}", "apply_job_url": f"https://cg/{i}", "location": "São Paulo",
              "indexed_at": "2026-12-14T10:00:00Z", "description_stripped": "texto"} for i in range(50)]
    ultimo = [{"title": "Última", "apply_job_url": "https://cg/x", "description": "<b>html</b>"}]
    paginas = {1: {"data": cheio}, 2: {"data": ultimo}}
    _capgemini_api(monkeypatch, falso_get_json(lambda u, kw: paginas.get(kw["params"]["page"]), chamadas))
    vagas = corporativos.capgemini()
    assert [c[1]["params"]["page"] for c in chamadas] == [1, 2]
    assert len(vagas) == 51
    assert vagas[0].publicada_em == datetime(2026, 12, 14, 10, tzinfo=timezone.utc) and vagas[0].descricao == "texto"
    assert vagas[-1].descricao == "html" and vagas[-1].publicada_em is None


def test_capgemini_fora_do_ar(monkeypatch):
    _capgemini_api(monkeypatch, falso_get_json({}))  # an error of the source, not "0 jobs"
    with pytest.raises(http.SourceDown, match="sem resposta de cg-jobstream-api"):
        corporativos.capgemini()


def test_ibm(monkeypatch):
    chamadas = []
    hits = {"hits": {"hits": [{"_source": {"title": "Data Engineer", "url": "https://ibm.com/j/1",
                                           "field_keyword_19": "São Paulo, BR", "description": "<p>DB2</p>"}}, {}]}}
    monkeypatch.setattr(corporativos, "pedir", falso_pedir(lambda m, u, kw: Resposta(hits), chamadas))
    a, b = corporativos.ibm()
    (metodo, url, kw), = chamadas
    assert metodo == "POST" and url == "https://www-api.ibm.com/search/api/v2"
    assert kw["json"]["post_filter"] == {"term": {"field_keyword_05": "Brazil"}}
    assert (a.titulo, a.empresa, a.localizacao, a.descricao) == ("Data Engineer", "IBM", "São Paulo, BR", "DB2")
    assert b.url == ""


def test_ibm_fora_do_ar(monkeypatch):
    monkeypatch.setattr(corporativos, "pedir", falso_pedir(lambda *a: None))
    with pytest.raises(http.SourceDown, match="ibm"):
        corporativos.ibm()


# ---------------- Busca web (Claude) ----------------

def test_para_vagas_descarta_link_que_nao_e_http():
    itens = [
        {"url": "https://acme.com/vagas/1", "titulo": "Eng", "empresa": "Acme", "origem": "Página de Carreiras - Acme",
         "portal_direto": True, "localizacao": "Recife", "resumo": "Python"},
        {"url": "/vagas/2", "titulo": "relativa"},
        {"titulo": "sem url"},
        {"url": "http://remotar.com.br/job/3", "portal_direto": False},
    ]
    a, b = web._para_vagas(itens)
    assert (a.fonte, a.tipo_fonte, a.localizacao, a.descricao, a.extra) == (
        "Página de Carreiras - Acme", PORTAL_DIRETO, "Recife", "Python", {"via_web": True})
    assert b.fonte == "Busca web" and b.tipo_fonte == PLATAFORMA and b.titulo == ""


def test_paginas_carreira_em_lotes_e_lote_com_erro_nao_para_os_outros(monkeypatch):
    prompts = []

    def falso_claude_json(prompt, schema, ferramentas=None):
        prompts.append((prompt, ferramentas))
        if "Empresa2" in prompt:
            raise ErroLLM("tempo esgotado")
        # of each batch only the first page is read; alone, Empresa1 answers and Empresa3 has no job
        first = prompt.split("\n- ")[1].split(":")[0]
        if first == "Empresa3":
            return {"vagas": []}
        return {"vagas": [{"url": f"https://x/{first}", "titulo": "Eng", "empresa": "E", "portal_direto": True,
                           "origem": f"Página de Carreiras - {first}"}]}

    monkeypatch.setattr(web, "claude_json", falso_claude_json)
    paginas = [{"empresa": f"Empresa{i}", "url": f"https://e{i}/carreiras"} for i in range(5)]
    erros = {}
    vagas = web.paginas_carreira(paginas, por_chamada=2, erros=erros)
    assert len(prompts) == 6  # 3 batches, then the 3 pages without jobs, one by one
    assert "- Empresa0: https://e0/carreiras\n- Empresa1: https://e1/carreiras" in prompts[0][0]
    assert prompts[0][1] == ["WebFetch", "WebSearch"]
    assert [v.url for v in vagas] == ["https://x/Empresa0", "https://x/Empresa4", "https://x/Empresa1"]
    assert list(erros) == ["https://e2/carreiras"]  # Empresa3 failed in the batch and was read alone: just no job
    assert len(web.paginas_carreira(paginas[:1])) == 1  # without the errors' dict


def test_paginas_carreira_vazia_nao_chama_claude(monkeypatch):
    monkeypatch.setattr(web, "claude_json", lambda *a, **k: pytest.fail("não devia chamar"))
    assert web.paginas_carreira([]) == []


def test_busca_aberta_monta_prompt_com_preferencias(monkeypatch):
    recebido = {}

    def falso_claude_json(prompt, schema, ferramentas=None, tempo_max=None):
        recebido.update(prompt=prompt, ferramentas=ferramentas, tempo_max=tempo_max)
        return {"vagas": [{"url": "https://nerdin.com.br/vaga/1", "titulo": "Dev", "empresa": "Y", "origem": "Nerdin",
                           "portal_direto": False}]}

    monkeypatch.setattr(web, "claude_json", falso_claude_json)
    cfg = {"empresas_prioritarias": ["Itaú", "Nubank"], "sites": ["Remotar", "Nerdin"]}
    pref = {"cargos": "Engenheiro de Dados", "nao_quero": "BI", "modalidades": ["Remoto", "Híbrido"]}
    (v,) = web.busca_aberta(cfg, pref)
    p = recebido["prompt"]
    assert f"Hoje é {date.today():%d/%m/%Y}" in p
    assert "modalidade: Remoto, Híbrido" in p and "para estes cargos: Engenheiro de Dados" in p
    assert "Não inclua: BI" in p and "Itaú, Nubank" in p and "Remotar, Nerdin" in p
    assert recebido["ferramentas"] == ["WebSearch", "WebFetch"] and recebido["tempo_max"] == 1800
    assert v.fonte == "Nerdin" and v.extra["via_web"]


def test_busca_aberta_sem_preferencias_aceita_qualquer_modalidade(monkeypatch):
    prompts = []
    monkeypatch.setattr(web, "claude_json", lambda p, s, **k: prompts.append(p) or {"vagas": []})
    assert web.busca_aberta({}) == []
    assert "modalidade: remoto, híbrido ou presencial" in prompts[0]


def test_busca_aberta_desabilitada_nao_chama_claude(monkeypatch):
    monkeypatch.setattr(web, "claude_json", lambda *a, **k: pytest.fail("não devia chamar"))
    assert web.busca_aberta({"habilitada": False}, {"cargos": "x"}) == []


def test_busca_aberta_erro_do_claude_devolve_vazio(monkeypatch):
    def falha(*a, **k):
        raise ErroLLM("caiu")

    monkeypatch.setattr(web, "claude_json", falha)
    assert web.busca_aberta({}, {}) == []


# ---------------- Gupy ----------------

def _next_data(dados) -> str:
    return f'<html><script id="__NEXT_DATA__" type="application/json">{json.dumps(dados)}</script></html>'


def test_gupy_sem_next_data():
    assert gupy.ler_pagina("<html></html>") == []
    assert gupy.ler_board("<html></html>", "x") == []


def test_gupy_pagina_campos_opcionais():
    html = _next_data({"props": {"pageProps": {"initialJobList": {"data": [
        {"name": "Dev", "careerPageName": "Acme", "jobUrl": "https://acme.gupy.io/job/1", "city": "Recife", "state": "PE",
         "workplaceType": "outro", "applicationDeadline": "2026-12-31"},
    ]}}}})
    (v,) = gupy.ler_pagina(html)
    assert v.localizacao == "Recife, PE" and v.modalidade == "outro" and v.publicada_em is None
    assert v.empresa == "Acme" and v.extra == {"prazo": "2026-12-31"}


def test_gupy_coletar_por_termo_sem_repetir(monkeypatch):
    chamadas = []
    html = _next_data({"props": {"pageProps": {"initialJobList": {"data": [
        {"name": "Dev", "careerPageName": "Carreiras Acme", "jobUrl": "https://acme.gupy.io/job/1?x=1"}]}}}})
    monkeypatch.setattr(gupy, "pedir", falso_pedir(
        lambda m, u, kw: None if "falha" in u else Resposta(text=html), chamadas))
    (v,) = gupy.coletar({"termos": ["engenheiro de dados", "falha", "python"]})
    assert chamadas[0][1] == "https://portal.gupy.io/job-search/term=engenheiro%20de%20dados"
    assert len(chamadas) == 3
    assert v.url == "https://acme.gupy.io/job/1" and v.empresa == "Acme"


def test_gupy_coletar_empresas(monkeypatch):
    chamadas = []
    html = _next_data({"props": {"pageProps": {"jobs": [
        {"id": 5, "title": "Analista", "type": "vacancy_type_effective", "workplace": {"workplaceType": "hybrid"}}]}}})
    monkeypatch.setattr(gupy, "pedir", falso_pedir(lambda m, u, kw: Resposta(text=html) if "acme" in u else None, chamadas))
    (v,) = gupy.coletar_empresas(["acme", "fora"])
    assert [c[1] for c in chamadas] == ["https://acme.gupy.io/", "https://fora.gupy.io/"]
    # sem careerPage o nome é o slug; sem endereço, "Brasil"
    assert (v.empresa, v.fonte, v.localizacao, v.modalidade) == ("acme", "Gupy (acme)", "Brasil", "Híbrido")


# ---------------- InHire ----------------

def test_inhire_tenant_fora_do_ar(monkeypatch):
    monkeypatch.setattr(inhire, "get_json", falso_get_json({}))
    assert inhire.coletar(["x"]) == []


def test_inhire_completar(monkeypatch):
    from falsos import vaga

    chamadas = []
    d = {"description": "<p>Airflow</p>", "publishedAt": "2026-12-10T00:00:00Z",
         "lastPublishedAt": "2026-12-14T00:00:00Z", "contractType": ["CLT", "PJ"]}
    monkeypatch.setattr(inhire, "get_json", falso_get_json(lambda u, kw: d if u.endswith("/abc") else None, chamadas))
    v = vaga(extra={"inhire": ("acme", "abc")})
    inhire.completar(v)
    assert chamadas[0] == ("https://api.inhire.app/job-posts/public/pages/abc", {"headers": {"X-Tenant": "acme"}})
    assert v.descricao == "Airflow" and v.publicada_em == datetime(2026, 12, 14, tzinfo=timezone.utc)
    assert v.extra["contrato"] == "CLT, PJ"

    w = vaga(descricao="antes", extra={"inhire": ("acme", "zzz")})
    inhire.completar(w)
    assert w.descricao == "antes"


def test_inhire_completar_sem_contrato_usa_publishedat(monkeypatch):
    from falsos import vaga

    monkeypatch.setattr(inhire, "get_json", falso_get_json(lambda u, kw: {"publishedAt": "2026-12-10T00:00:00Z"}))
    v = vaga(extra={"inhire": ("a", "b")})
    inhire.completar(v)
    assert v.publicada_em.day == 10 and "contrato" not in v.extra


# ---------------- LinkedIn ----------------

def _cartao(i: int) -> str:
    return (f'<div data-entity-urn="urn:li:jobPosting:{i}"><h3 class="base-search-card__title">Vaga {i}</h3>'
            f'<h4 class="base-search-card__subtitle">Empresa {i}</h4></div>')


@pytest.fixture
def sem_pausa(monkeypatch):
    pausas = []
    monkeypatch.setattr(linkedin.time, "sleep", pausas.append)
    monkeypatch.setattr(linkedin.random, "uniform", lambda a, b: (a, b))
    return pausas


def test_linkedin_cartao_sem_id_e_ignorado():
    html = 'x data-entity-urn="urn:li:jobPosting:abc">' + _cartao(7)
    (v,) = linkedin.ler_cartoes(html)
    assert v.extra == {"linkedin_id": "7"} and v.titulo == "Vaga 7" and v.publicada_em is None


def test_linkedin_coletar_pagina_e_para_no_lote_incompleto(monkeypatch, sem_pausa):
    chamadas = []
    pagina_cheia = "".join(_cartao(i) for i in range(25))
    pagina_curta = _cartao(3) + "".join(_cartao(i) for i in range(100, 123))  # 24 cartões, o 3 repetido

    def resp(m, url, kw):
        if "keywords=dados" in url:
            return Resposta(text=pagina_cheia if "start=0" in url else pagina_curta)
        return Resposta(text="   ")  # LinkedIn devolve vazio quando acaba

    monkeypatch.setattr(linkedin, "pedir", falso_pedir(resp, chamadas))
    cfg = {"termos": ["dados", "python"], "paginas_por_termo": 3, "geo_id": 1, "periodo_segundos": 3600,
           "so_remoto": True, "pausa_segundos": [1, 2]}
    vagas = linkedin.coletar(cfg)
    urls = [c[1] for c in chamadas]
    assert len(urls) == 3  # dados p0, dados p1 (curta, para), python p0 (vazia, para)
    assert "keywords=dados&geoId=1&f_TPR=r3600&start=0&f_WT=2" in urls[0]
    assert "start=25" in urls[1]
    assert len(vagas) == 25 + 23 and all(v.modalidade == "Remoto" for v in vagas)
    assert sem_pausa == [(1, 2)] * 3  # pausa depois de cada requisição


def test_linkedin_coletar_falha_para_o_termo_e_padroes(monkeypatch, sem_pausa):
    chamadas = []
    monkeypatch.setattr(linkedin, "pedir", falso_pedir(lambda *a: None, chamadas))
    assert linkedin.coletar({"termos": ["x"]}) == []
    url = chamadas[0][1]
    assert "geoId=106057199" in url and "f_TPR=r86400" in url and "f_WT" not in url
    assert sem_pausa == [(2, 5)]


def test_linkedin_completar(monkeypatch, sem_pausa):
    from falsos import vaga

    chamadas = []
    html = """<div class="show-more-less-html__markup">Vaga <b>remota</b></div>
    <h3 class="description__job-criteria-subheader">Tipo de emprego</h3>
    <span class="description__job-criteria-text">Tempo integral</span>"""
    monkeypatch.setattr(linkedin, "pedir", falso_pedir(lambda *a: Resposta(text=html), chamadas))
    v = vaga(fonte="LinkedIn Vagas", extra={"linkedin_id": "55"})
    linkedin.completar(v, {})
    assert chamadas[0][1] == "https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/55"
    assert v.descricao == "Vaga remota" and v.extra["criterios"] == {"Tipo de emprego": "Tempo integral"}


def test_linkedin_completar_sem_criterios_e_fora_do_ar(monkeypatch, sem_pausa):
    from falsos import vaga

    monkeypatch.setattr(linkedin, "pedir", falso_pedir(lambda *a: Resposta(text="<p>nada</p>")))
    v = vaga(descricao="antes", extra={"linkedin_id": "1"})
    linkedin.completar(v, {})
    assert v.descricao == "" and "criterios" not in v.extra

    monkeypatch.setattr(linkedin, "pedir", falso_pedir(lambda *a: None))
    w = vaga(descricao="antes", extra={"linkedin_id": "2"})
    linkedin.completar(w, {})
    assert w.descricao == "antes"


# ---------------- Solides ----------------

def _solides(dados: dict) -> str:
    payload = '0:["$","div",null,{"initialData":' + json.dumps(dados) + "}]"
    return f'<script>self.__next_f.push([1,{json.dumps(payload)}])</script>'


def test_solides_sem_payload():
    assert solides.ler_pagina("<html>sem dados</html>") == []


def test_solides_home_office_e_campos_vazios():
    html = _solides({"totalPages": 1, "data": [
        {"id": 9, "title": " Dev ", "companyName": "Acme", "jobType": "presencial", "homeOffice": True,
         "hardSkills": [{"name": "Python"}, "texto solto", {"name": "SQL"}], "benefits": [{"name": ""}]},
        {"id": 10, "jobType": None, "city": None, "state": None},
    ]})
    a, b = solides.ler_pagina(html)
    assert a.titulo == "Dev" and a.modalidade == "Remoto" and a.localizacao == "Brasil"
    assert a.extra == {"skills": "Python, SQL"}
    assert b.modalidade == "" and b.titulo == "" and b.publicada_em is None and b.extra == {}


def test_solides_coletar_pagina_ate_acabar(monkeypatch):
    chamadas = []
    cheia = _solides({"totalPages": 3, "data": [{"id": 1, "title": "A"}, {"id": 2, "title": "B"}]})
    vazia = _solides({"totalPages": 3, "data": []})

    def resp(m, url, kw):
        if "falha" in url:
            return None
        return Resposta(text=cheia if url.endswith("page=1") else vazia)

    monkeypatch.setattr(solides, "pedir", falso_pedir(resp, chamadas))
    vagas = solides.coletar({"termos": ["Engenheiro de Dados!", "falha"], "paginas_por_termo": 5})
    assert [c[1] for c in chamadas] == [
        "https://vagas.solides.com.br/vagas/engenheiro-de-dados?page=1",
        "https://vagas.solides.com.br/vagas/engenheiro-de-dados?page=2",
        "https://vagas.solides.com.br/vagas/falha?page=1",
    ]
    assert [v.url for v in vagas] == ["https://vagas.solides.com.br/vaga/1", "https://vagas.solides.com.br/vaga/2"]


def test_capgemini_stops_after_five_full_pages(monkeypatch):
    calls = []
    full = [{"title": f"Job {i}", "apply_job_url": f"https://cg/{i}"} for i in range(50)]
    _capgemini_api(monkeypatch, falso_get_json(lambda u, kw: {"data": full}, calls))
    assert len(corporativos.capgemini()) == 250
    assert [c[1]["params"]["page"] for c in calls] == [1, 2, 3, 4, 5]


def test_linkedin_reads_every_page_of_a_term_when_all_are_full(monkeypatch, sem_pausa):
    calls = []
    full = "".join(_cartao(i) for i in range(25))
    monkeypatch.setattr(linkedin, "pedir", falso_pedir(lambda m, url, kw: Resposta(text=full), calls))
    jobs = linkedin.coletar({"termos": ["dados"], "paginas_por_termo": 2})
    assert len(calls) == 2 and len(jobs) == 25  # same cards on both pages: kept once
    assert all(v.modalidade != "Remoto" for v in jobs)  # so_remoto off: the source's work mode stays


def test_solides_stops_at_the_page_limit(monkeypatch):
    calls = []
    page = _solides({"totalPages": 9, "data": [{"id": 1, "title": "A"}]})
    monkeypatch.setattr(solides, "pedir", falso_pedir(lambda m, url, kw: Resposta(text=page), calls))
    assert len(solides.coletar({"termos": ["dados"], "paginas_por_termo": 2})) == 1
    assert len(calls) == 2
