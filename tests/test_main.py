"""Orquestração (python -m vagas) com fontes, Claude e banco falsos."""
import json
import sys
import threading
from datetime import datetime, timedelta, timezone

import pytest
import yaml

from app.modules.jobs import Labeler
from falsos import bloquear_rede, label_rules, vaga  # noqa: F401
from vagas import __main__ as m
from app.modules.enrichment import EnrichedJob
from app.shared.claude import ClaudeError
from app.modules.collection.sources.job_ad import DIRECT, PLATFORM
from app.modules.enrichment import SearchProfile

pytestmark = pytest.mark.usefixtures("bloquear_rede")

FILTRO = {"incluir": "(dados|engenheiro)", "excluir": "(est[aá]gio)", "localizacao_ok": "(brasil|brazil)", "dias_max": 7}
AGORA = datetime.now(timezone.utc)


def _perfil(id="p1", nome="Ana", max_vagas=30, **linha):
    return SearchProfile.from_row({"id": id, "nome": nome, "perfil": f"perfil de {nome}", "max_vagas_dia": max_vagas,
                            "cargos": "Eng. de Dados", **linha}, FILTRO)


def _dados(aderente=True, aberta=True, **kw):
    d = {
        "aderente": aderente, "vaga_aberta": aberta, "motivo": "combina" if aderente else "é de vendas",
        "idioma": "pt", "frente": "Engenharia de Dados", "salario": "Não informado", "plano_saude": "Sim",
        "contrato": "CLT", "titulo": "", "empresa": "", "tipo": "Remoto", "localizacao": "Recife",
        "senioridade": "Pleno", "atividades": "pipelines", "requisitos": "SQL", "beneficios": "VR",
        "sobre_mim": "Sou engenheira.", "curriculo": {"nome": "Ana"},
    }
    d.update(kw)
    return d


def _v(title="Engenheiro de Dados", company="Acme", url=None, dias=1, source="Greenhouse (Acme)", **kw):
    if url is None:
        url = f"https://acme.example/{abs(hash((title, company, dias))) % 10**8}"
    publicada = AGORA - timedelta(days=dias) if dias is not None else None
    return vaga(title, company=company, url=url, source=source, published_at=publicada, **kw)


# ---------------- selecionar ----------------

def test_selecionar_filtra_deduplica_e_ordena(monkeypatch):
    monkeypatch.setattr(m, "completar_descricoes", lambda vagas, cfg: None)
    p = _perfil()
    antiga = _v("Engenheiro de Dados", company="A", dias=5)
    nova = _v("Engenheiro de Dados", company="B", dias=0)
    sem_data = _v("Engenheiro de Dados", company="C", dias=None)
    brutas = [
        antiga,
        _v("Engenheiro de Dados", company="SemLink", url=""),           # sem link
        _v("Vendedor", company="D"),                                     # título fora do filtro
        _v("Engenheiro de Dados", company="Velha", dias=30),             # antiga demais
        _v("Engenheiro de Dados", company="NoBanco", url="https://ja.example/1/"),  # link já gravado
        _v("Engenheiro de Dados", company="Título Já"),                  # empresa+título já gravados
        nova,
        _v("Engenheiro de Dados", company="B", url="https://outra.example/2"),  # repetida na mesma coleta
        sem_data,
    ]
    ja = ({"ja.example/1"}, {"titulo ja|engenheiro de dados"})
    copia_ja = (set(ja[0]), set(ja[1]))

    escolhidas = m.selecionar(p, brutas, ja, {}, None)

    assert escolhidas == [nova, antiga, sem_data]  # mais recentes primeiro; sem data no fim
    assert ja == copia_ja  # não altera os conjuntos do banco


def test_selecionar_respeita_limite_e_max_do_perfil(monkeypatch):
    monkeypatch.setattr(m, "completar_descricoes", lambda vagas, cfg: None)
    brutas = [_v("Engenheiro de Dados", company=f"E{i}", dias=i % 5) for i in range(10)]
    assert len(m.selecionar(_perfil(max_vagas=4), brutas, (set(), set()), {}, None)) == 4
    assert len(m.selecionar(_perfil(max_vagas=4), brutas, (set(), set()), {}, 7)) == 7
    assert len(m.selecionar(_perfil(max_vagas=4), brutas, (set(), set()), {}, 0)) == len(brutas)  # 0 = sem limite


def test_selecionar_busca_data_de_inhire_e_workday_antes_de_ordenar(monkeypatch):
    """InHire/Workday só dão a data no detalhe: completa antes e descarta as antigas."""
    completadas = []

    def falso_inhire(v):
        completadas.append(v.title)
        v.published_at = AGORA - timedelta(days=20 if "Velha" in v.title else 0)

    monkeypatch.setattr(m.inhire, "complete", falso_inhire)
    monkeypatch.setattr(m.ats, "complete_workday", lambda v: completadas.append(v.title))
    gh = _v("Engenheiro de Dados GH", dias=2)
    inh = _v("Engenheiro de Dados InHire", dias=None, source="InHire (Acme)", extra={"inhire": ("a", "1")})
    velha = _v("Engenheiro de Dados Velha", dias=None, source="InHire (Acme)", extra={"inhire": ("a", "2")})
    wd = _v("Engenheiro de Dados WD", dias=None, source="Workday (Acme)", extra={"detalhe": "x"})
    sem_data_gh = _v("Engenheiro de Dados GH2", dias=None)

    escolhidas = m.selecionar(_perfil(), [gh, inh, velha, wd, sem_data_gh], (set(), set()), {}, None)

    assert sorted(completadas) == sorted([inh.title, velha.title, wd.title])  # Greenhouse não
    assert escolhidas[0] is inh and escolhidas[1] is gh
    assert velha not in escolhidas
    assert inh.extra["_completada"] is True


# ---------------- completar descrições ----------------

def test_completar_despacha_por_fonte_e_engole_erro(monkeypatch):
    feitos = []
    monkeypatch.setattr(m.linkedin, "complete", lambda v, cfg: feitos.append(("linkedin", cfg)))
    monkeypatch.setattr(m.ats, "complete_smartrecruiters", lambda v: feitos.append("sr"))
    monkeypatch.setattr(m.ats, "complete_workday", lambda v: feitos.append("wd"))
    monkeypatch.setattr(m.inhire, "complete", lambda v: feitos.append("inhire"))

    def eightfold_quebrado(v):
        raise ValueError("portal mudou")

    monkeypatch.setattr(m.companies, "complete_eightfold", eightfold_quebrado)
    cfg = {"linkedin": {"pausa_segundos": [0, 0]}}
    vagas = [
        _v(source="LinkedIn Vagas"),
        _v(source="LinkedIn Vagas", description="já tem"),  # LinkedIn com descrição não busca de novo
        _v(source="SmartRecruiters (x)"),
        _v(source="Workday (x)"),
        _v(source="InHire (x)"),
        _v(source="Portal Microsoft", extra={"eightfold": ("h", "d", 1)}),
        _v(source="Gupy"),
    ]
    m.completar_descricoes(vagas, cfg)
    assert sorted(map(str, feitos)) == sorted(map(str, [("linkedin", cfg["linkedin"]), "sr", "wd", "inhire"]))
    assert all(v.extra["_completada"] for v in vagas)

    feitos.clear()
    m.completar_descricoes(vagas, cfg)  # já completadas: não busca de novo
    assert feitos == []


# ---------------- linha_banco ----------------

def test_linha_banco_aderente():
    v = _v("Data Engineer", company="Acme", url="https://www.Acme.example/j/1/", source="Lever (acme)")
    linha = m.linha_banco("p1", EnrichedJob(v, _dados(titulo="Engenheiro de Dados", empresa="")))
    assert linha["perfil_id"] == "p1"
    assert linha["chave_url"] == "acme.example/j/1" and linha["chave_titulo"] == "acme|data engineer"
    assert linha["titulo"] == "Engenheiro de Dados"  # o do Claude tem prioridade
    assert linha["empresa"] == "Acme"  # vazio no Claude: usa o da fonte
    assert linha["origem"] == "Lever (acme)" and linha["tipo_fonte"] == DIRECT
    assert linha["aderente"] is True and linha["status"] == "Nova"
    assert linha["sobre_mim"] == "Sou engenheira." and linha["curriculo"] == {"nome": "Ana"}
    campos = {"tipo", "localizacao", "senioridade", "atividades", "requisitos", "beneficios", "salario",
              "plano_saude", "contrato", "frente", "idioma", "motivo"}
    assert all(linha[c] == _dados()[c] for c in campos)


@pytest.mark.parametrize("aderente, aberta", [(False, True), (True, False)])
def test_linha_banco_nao_aderente_ou_encerrada_sem_curriculo(aderente, aberta):
    linha = m.linha_banco("p1", EnrichedJob(_v(), _dados(aderente=aderente, aberta=aberta)))
    assert linha["aderente"] is False and linha["status"] == "Não aderente"
    assert linha["sobre_mim"] == "" and linha["curriculo"] is None


def test_linha_banco_manual_entra_como_nova_mesmo_nao_aderente():
    linha = m.linha_banco("p1", EnrichedJob(_v(), _dados(aderente=False)), manual=True)
    assert linha["aderente"] is False  # o selo continua verdadeiro
    assert linha["status"] == "Nova" and linha["curriculo"] == {"nome": "Ana"} and linha["sobre_mim"]


# ---------------- resumo_markdown ----------------

def test_resumo_sem_vagas():
    r = m.Resultado(_perfil(nome="Ana"), descartadas=[object(), object()], falhas=1)
    assert m.resumo_markdown(r, "15/12/2026") == (
        "## p1 — 15/12/2026\n\nNenhuma vaga nova aderente (2 descartadas, 1 com erro).\n")


def test_resumo_com_vagas_conta_e_monta_tabela():
    a = EnrichedJob(_v(url="https://a/1", source="Gupy", source_type=PLATFORM),
                        _dados(titulo="Eng A", empresa="EA", frente="Backend", salario="R$ 10k"))
    b = EnrichedJob(_v(url="https://b/2", source="Gupy", source_type=PLATFORM), _dados(titulo="Eng B", empresa="EB"))
    c = EnrichedJob(_v(url="https://c/3", source="Lever (c)"), _dados(titulo="Eng C", empresa="EC"))
    r = m.Resultado(_perfil(nome="Ana"), aceitas=[a, b, c], descartadas=[object()], falhas=2)
    md = m.resumo_markdown(r, "15/12/2026")
    linhas = md.splitlines()
    assert linhas[0] == "## p1 — 15/12/2026: 3 vagas novas"
    assert "**Por tipo de fonte:** Plataforma de vagas: 2, Portal direto: 1" in linhas
    assert "**Por fonte:** Gupy (2), Lever (c) (1)" in linhas
    assert "**Por frente:** Engenharia de Dados: 2, Backend: 1" in linhas
    assert "| EA | [Eng A](https://a/1) | Pleno | Backend | R$ 10k | Sim | CLT | Gupy |" in linhas
    assert sum(1 for l in linhas if l.startswith("| E") and "](" in l) == 3
    assert linhas[-1] == "_1 vagas lidas pelo Claude e descartadas por não serem aderentes; 2 com erro._"
    assert md.endswith("\n")


# ---------------- processar ----------------

def test_processar_separa_aceitas_descartadas_e_falhas_e_mantem_a_ordem(monkeypatch):
    p1, p2 = _perfil("p1", "Ana"), _perfil("p2", "Bia")
    v1, v2, v3, v4, v5 = (_v(f"Engenheiro {i}", url=f"https://x/{i}") for i in range(1, 6))
    ultima_liberada = threading.Event()
    recebidos = []

    def falso_enriquecer(vaga, texto, pref):
        recebidos.append((vaga.title, texto, pref["cargos"]))
        if vaga is v1:  # a primeira termina por último
            assert ultima_liberada.wait(5)
            return EnrichedJob(vaga, _dados())
        if vaga is v2:
            raise ClaudeError("tempo esgotado")
        if vaga is v3:
            return EnrichedJob(vaga, _dados(aberta=False))
        if vaga is v5:
            ultima_liberada.set()
        return EnrichedJob(vaga, _dados())

    monkeypatch.setattr(m, "enrich", falso_enriquecer)
    monkeypatch.setenv("LLM_PARALELO", "5")
    resultados = {"p1": m.Resultado(p1), "p2": m.Resultado(p2)}
    m.processar([(p1, v1), (p1, v2), (p1, v3), (p1, v4), (p2, v5)], resultados)

    r1, r2 = resultados["p1"], resultados["p2"]
    assert [e.job for e in r1.aceitas] == [v1, v4]  # ordem de entrada, não de término
    assert [e.job for e in r1.descartadas] == [v3] and r1.falhas == 1
    assert [e.job for e in r2.aceitas] == [v5] and r2.falhas == 0
    assert ("Engenheiro 5", "perfil de Bia", "Eng. de Dados") in recebidos


def test_processar_sem_pares():
    resultados = {"p1": m.Resultado(_perfil())}
    m.processar([], resultados)
    assert resultados["p1"].aceitas == [] and resultados["p1"].falhas == 0


# ---------------- processar_pedidos ----------------

class BancoFalso:
    def __init__(self, pedidos=(), perfis=(), chaves=None, sites=()):
        self.pedidos = list(pedidos)
        self.perfis = list(perfis)
        self._chaves = chaves or {}
        self.sites = list(sites)
        self.concluidos = []
        self.inseridas = []
        self.lotes = []
        self.execucoes = []

    def pedidos_pendentes(self):
        return self.pedidos

    def concluir_pedido(self, pedido_id, *, vaga_id=None, erro=""):
        self.concluidos.append((pedido_id, vaga_id, erro))

    def inserir_vaga(self, linha):
        self.inseridas.append(linha)
        return 100 + len(self.inseridas)

    def perfis_ativos(self):
        return self.perfis

    def track_rules(self):
        from falsos import track_rules
        return track_rules()

    def eligibility(self):
        from app.modules.matching import EligibilityRules
        return EligibilityRules()

    def catalog(self):
        from conftest import CATALOG
        self.catalogos_lidos = getattr(self, "catalogos_lidos", 0) + 1
        return CATALOG

    def chaves(self, perfil_id):
        return self._chaves.get(perfil_id, (set(), set()))

    def sites_carreira(self):
        return self.sites

    def inserir_vagas(self, linhas):
        self.lotes.append(linhas)

    def registrar_execucao(self, perfil_id, iniciada, novas, descartadas, falhas, resumo):
        self.execucoes.append((perfil_id, novas, descartadas, falhas, resumo))

    # the job list's labels (refresh_job_labels): only this run's jobs lack them
    labels_down = False

    def label_rules(self):
        if self.labels_down:
            raise RuntimeError("database down")
        return label_rules()

    def label_versions(self):
        return getattr(self, "versions", {})

    def jobs_to_label(self, ids):
        return [{"id": i, "titulo": "Data Engineer", "requisitos": "Python"} for i in ids]

    def save_job_labels(self, rows):
        self.label_batches = [*getattr(self, "label_batches", []), rows]

    # reliable collection (app.modules.collection.daily): no history, sightings in memory
    historico = ()
    ajustes = ()

    def collection_settings(self):
        return list(self.ajustes)

    def source_history(self, since):
        return list(self.historico)

    def recent_sightings(self, since):
        return {}

    def record_sightings(self, rows):
        self.avistadas = rows
        return {r["chave_url"]: r["backlog"] for r in rows}

    def record_source_runs(self, rows):
        self.fontes_registradas = rows

    def record_sample_checks(self, rows):
        self.amostras = rows


def _pedido(id, perfil_id="p1", **kw):
    p = {"id": id, "perfil_id": perfil_id, "titulo": "Engenheiro de Dados", "empresa": "Acme", "url": "",
         "descricao": "Vaga boa", "observacoes": None}
    p.update(kw)
    return p


def test_processar_pedidos(monkeypatch):
    vistas = []

    def falso_enriquecer(vaga, texto, pref):
        vistas.append(vaga)
        if vaga.title == "Quebra":
            raise RuntimeError("claude fora do ar")
        return EnrichedJob(vaga, _dados(aderente=False))

    monkeypatch.setattr(m, "enrich", falso_enriquecer)
    banco = BancoFalso(pedidos=[
        _pedido(1, url="https://acme.example/j/1", observacoes="indicação do João"),
        _pedido(2, perfil_id="inativo"),
        _pedido(3, titulo="Quebra"),
        _pedido(4, descricao=None),
    ])
    feitos = m.processar_pedidos(banco, {"p1": _perfil()})

    assert feitos == 2
    assert banco.concluidos == [
        (1, 101, ""),
        (2, None, "perfil inativo ou sem Meu Perfil preenchido"),
        (3, None, "claude fora do ar"),
        (4, 102, ""),
    ]
    v1, v3, v4 = vistas
    assert v1.source == "Adicionada manualmente" and v1.source_type == PLATFORM
    assert v1.url == "https://acme.example/j/1"
    assert v1.description == "Vaga boa\nObservações: indicação do João"
    assert v4.url == "manual:4" and v4.description == ""
    # manual: entra como Nova mesmo com o Claude achando não aderente
    assert [l["status"] for l in banco.inseridas] == ["Nova", "Nova"]
    # normalizar_url("manual:4") perde o prefixo: a chave fica só o id do pedido (único, então não colide)
    assert banco.inseridas[1]["chave_url"] == "4" and banco.inseridas[1]["url"] == "manual:4"


def test_processar_pedidos_sem_pendentes():
    assert m.processar_pedidos(BancoFalso(), {}) == 0


# ---------------- coletar ----------------

@pytest.fixture
def fontes_falsas(monkeypatch):
    """Cada fonte devolve uma vaga com o próprio nome; anota os argumentos recebidos."""
    args = {}

    def fonte(nome, n=1):
        def f(*a, **kw):
            args[nome] = a
            return [_v(f"{nome} {i}", url=f"https://{nome}/{i}") for i in range(n)]
        return f

    for mod, nome in [(m.linkedin, "collect"), (m.inhire, "collect"), (m.solides, "collect")]:
        monkeypatch.setattr(mod, nome, fonte(mod.__name__.split(".")[-1]))
    monkeypatch.setattr(m.gupy, "collect", fonte("gupy"))
    monkeypatch.setattr(m.gupy, "collect_companies", fonte("gupy_empresas"))
    for nome in ("greenhouse", "lever", "ashby", "smartrecruiters", "workable", "recruitee", "workday"):
        monkeypatch.setattr(m.ats, nome, fonte(nome))
    for nome in ("eightfold", "amazon", "capgemini", "ibm"):
        monkeypatch.setattr(m.companies, nome, fonte(nome))
    monkeypatch.setattr(m.web_search, "career_pages", fonte("carreiras"))
    monkeypatch.setattr(m.web_search, "open_search", fonte("web"))
    return args


def test_coletar_todas_as_fontes(fontes_falsas):
    cfg = {"linkedin": {"termos": ["a"]}, "gupy": {"termos": ["b"], "empresas": ["acme"]}, "greenhouse": ["nubank"],
           "workday": [{"empresa": "x"}], "eightfold": [{"empresa": "ml"}], "termos_portais": ["dados"],
           "amazon": True, "capgemini": True, "ibm": True, "paginas_carreira": [{"url": "u"}], "busca_web": {"sites": []}}
    perfis = [_perfil("p1", "Ana"), _perfil("p2", "Bia", cargos="Backend")]
    vagas = m.coletar(cfg, None, perfis)
    titulos = {v.title.rsplit(" ", 1)[0] for v in vagas}
    assert titulos == {"linkedin", "gupy", "gupy_empresas", "greenhouse", "lever", "ashby", "smartrecruiters",
                       "inhire", "solides", "workable", "recruitee", "workday", "eightfold", "amazon", "capgemini",
                       "ibm", "carreiras", "web"}
    assert sum(v.title.startswith("web") for v in vagas) == 2  # uma busca web por perfil
    a = fontes_falsas
    assert a["linkedin"] == ({"termos": ["a"]},)
    assert a["gupy_empresas"] == (["acme"],)
    assert a["greenhouse"] == (["nubank"],) and a["lever"] == ([],)
    assert a["workday"] == ([{"empresa": "x"}], ["data"])  # termos padrão do Workday
    assert a["eightfold"] == ([{"empresa": "ml"}], ["dados"]) and a["amazon"] == (["dados"],)
    assert a["carreiras"] == ([{"url": "u"}],)
    assert a["web"][0] == {"sites": []} and a["web"][1]["cargos"] == "Backend"


def test_coletar_so_as_fontes_pedidas_e_portais_desligados(fontes_falsas):
    vagas = m.coletar({}, {"gupy", "amazon", "capgemini", "ibm", "eightfold"}, [])
    assert {v.title for v in vagas} == {"gupy 0", "gupy_empresas 0", "eightfold 0"}
    assert set(fontes_falsas) == {"gupy", "gupy_empresas", "eightfold"}
    assert fontes_falsas["eightfold"] == ([], ["python"])


def test_coletar_fonte_que_falha_nao_derruba_as_outras(fontes_falsas, monkeypatch, caplog):
    def quebrada(*a):
        raise ConnectionError("fora do ar")

    monkeypatch.setattr(m.ats, "lever", quebrada)
    vagas = m.coletar({}, {"lever", "greenhouse"}, [])
    assert [v.title for v in vagas] == ["greenhouse 0"]
    assert "fonte lever falhou" in caplog.text


def test_coletar_fonte_desconhecida_devolve_vazio(fontes_falsas):
    assert m.coletar({}, {"linkdin"}, []) == []
    report = {}
    m.coletar({"greenhouse": ["acme"]}, {"greenhouse"}, [], report)
    assert list(report) == ["greenhouse"]


def test_coletar_reports_each_configured_source_and_career_page(fontes_falsas, monkeypatch):
    from app.modules.collection import daily

    def pages(paginas, errors=None):
        errors["https://sap"] = "tempo esgotado"
        return [_v("Eng EY", url="https://ey/1", source="Página de Carreiras - EY"),
                _v("Eng ?", url="https://x/1", source="Página de Carreiras - Outra")]

    def broken(*a):
        raise ConnectionError()

    monkeypatch.setattr(m.web_search, "career_pages", pages)
    monkeypatch.setattr(m.ats, "lever", broken)
    cfg = {"greenhouse": ["acme"], "lever": ["x"], "paginas_carreira": [{"empresa": "EY", "url": "https://ey"},
                                                                         {"empresa": "SAP", "url": "https://sap"}]}
    report = {}
    vagas = m.coletar(cfg, {"greenhouse", "lever", "ashby", "carreiras"}, [], report)
    assert {k: (r.found, r.error, r.alert_on_zero) for k, r in report.items()} == {
        "greenhouse": (1, None, True),
        "lever": (0, "ConnectionError", True),
        "carreiras": (2, None, False),           # the pages are alerted one by one
        "carreiras:https://ey": (1, None, True),
        "carreiras:https://sap": (0, "tempo esgotado", True),
    }  # ashby has nothing configured: no row, no alert
    assert sorted(daily.source_of(v) for v in vagas) == ["ashby", "carreiras", "carreiras:https://ey", "greenhouse"]


def test_coletar_whole_career_page_task_crash_has_no_page_rows(fontes_falsas, monkeypatch):
    def broken(paginas, errors=None):
        raise RuntimeError("claude não instalado")

    monkeypatch.setattr(m.web_search, "career_pages", broken)
    report = {}
    m.coletar({"paginas_carreira": [{"empresa": "EY", "url": "https://ey"}]}, {"carreiras"}, [], report)
    assert list(report) == ["carreiras"] and report["carreiras"].error == "claude não instalado"


# ---------------- main ----------------

@pytest.fixture
def ambiente(tmp_path, monkeypatch):
    """Config mínimo, perfil em arquivo, saída em tmp e as fases pesadas trocadas por falsos."""
    # runs as outside GitHub Actions unless a test says otherwise (CI sets GITHUB_ACTIONS=true for every test)
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    cfg = {"filtro": FILTRO, "preferencias": {"cargos": "Eng. de Dados", "modalidades": []},
           "max_vagas_por_execucao": 10, "paginas_carreira": [{"empresa": "Cfg", "url": "https://cfg/carreiras"}]}
    config = tmp_path / "fontes.yaml"
    config.write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    perfil = tmp_path / "perfil.md"
    perfil.write_text("Sou engenheira de dados.", encoding="utf-8")
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)

    estado = {"coletar": [], "pdfs": [], "relatorio": {}, "brutas": [
        _v("Engenheiro de Dados", company="Boa", url="https://boa/1", dias=0),
        _v("Engenheiro de Dados", company="Fraca", url="https://fraca/1", dias=1),
        _v("Engenheiro de Dados", company="Erro", url="https://erro/1", dias=2),
        _v("Vendedor", company="Fora", url="https://fora/1"),
    ]}

    def falso_coletar(cfg, fontes, perfis, report=None):
        estado["coletar"].append((cfg, fontes, perfis))
        if report is not None:
            report.update(estado["relatorio"])
        return estado["brutas"]

    def falso_enriquecer(vaga, texto, pref):
        if vaga.company == "Erro":
            raise ClaudeError("caiu")
        return EnrichedJob(vaga, _dados(aderente=vaga.company == "Boa", titulo=f"Eng {vaga.company}",
                                            empresa=vaga.company))

    def falso_gerar(cv, idioma, destino):
        estado["pdfs"].append((cv, idioma, destino))
        return destino

    monkeypatch.setattr(m, "coletar", falso_coletar)
    monkeypatch.setattr(m, "enrich", falso_enriquecer)
    monkeypatch.setattr(m.pdf, "write_pdf", falso_gerar)
    # triagem: deixa tudo passar (os testes de triagem ficam em test_triagem.py)
    monkeypatch.setattr(m.triage, "triage_jobs", lambda vagas, pref: {i: (True, "") for i in range(len(vagas))})
    # --seco and --so-coletar still read the catalog from the database; the tests that use it replace this one
    import vagas.banco
    leitor = BancoFalso()
    monkeypatch.setattr(vagas.banco, "Banco", lambda: leitor)
    estado.update(config=config, perfil=perfil, saida=tmp_path / "saida", leitor=leitor)
    return estado


def _args(amb, *extra):
    return ["--config", str(amb["config"]), "--saida", str(amb["saida"]), *extra]


def test_main_so_coletar_lista_sem_claude(ambiente, monkeypatch, capsys):
    monkeypatch.setattr(m, "enrich", lambda *a: pytest.fail("--so-coletar não chama o Claude"))
    assert m.main(_args(ambiente, "--so-coletar")) == 0
    (cfg, fontes, perfis), = ambiente["coletar"]
    assert fontes == m.SEM_CLAUDE and "web" not in fontes and "carreiras" not in fontes
    assert [p.id for p in perfis] == ["local"] and perfis[0].text == ""
    saida = capsys.readouterr().out.splitlines()
    assert len(saida) == 3  # o "Vendedor" não passa no filtro
    assert saida[0].startswith("local      | Greenhouse (Acme)") and saida[0].endswith("| https://boa/1")
    assert not (ambiente["saida"] / "resumo.md").exists()


def test_main_so_coletar_com_fontes_e_max(ambiente, capsys):
    assert m.main(_args(ambiente, "--so-coletar", "--fontes", "gupy,lever", "--max", "1")) == 0
    assert ambiente["coletar"][0][1] == {"gupy", "lever"}
    assert len(capsys.readouterr().out.splitlines()) == 1


def test_main_seco_sem_perfil_falha(ambiente):
    assert m.main(_args(ambiente, "--seco")) == 2
    assert ambiente["coletar"] == []


def test_main_seco_grava_linhas_resumo_e_pdfs(ambiente, monkeypatch, capsys, tmp_path):
    resumo_gh = tmp_path / "step_summary.md"
    resumo_gh.write_text("antes\n", encoding="utf-8")
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(resumo_gh))

    assert m.main(_args(ambiente, "--seco", "--perfil", str(ambiente["perfil"]))) == 0

    (cfg, fontes, perfis), = ambiente["coletar"]
    assert fontes is None and perfis[0].text == "Sou engenheira de dados."
    pasta = ambiente["saida"] / "local"
    linhas = json.loads((pasta / "linhas.json").read_text(encoding="utf-8"))
    assert [(l["empresa"], l["status"]) for l in linhas] == [("Boa", "Nova"), ("Fraca", "Não aderente")]
    assert all(l["perfil_id"] == "local" for l in linhas)

    (cv, idioma, destino), = ambiente["pdfs"]  # só a aderente ganha currículo
    assert cv == {"nome": "Ana"} and idioma == "pt"
    assert destino.parent == pasta / "curriculos"
    assert destino.name.startswith("Curriculo_Boa_Eng_Boa_") and destino.suffix == ".pdf"

    md = (ambiente["saida"] / "resumo.md").read_text(encoding="utf-8")
    assert md.startswith("## local — ") and ": 1 vagas novas" in md
    assert "_1 vagas lidas pelo Claude e descartadas por não serem aderentes; 1 com erro._" in md
    assert resumo_gh.read_text(encoding="utf-8") == "antes\n" + md
    assert md in capsys.readouterr().out


def test_main_com_banco_sem_perfis_ativos(ambiente, monkeypatch):
    import vagas.banco

    banco = BancoFalso(perfis=[{"id": "p1", "nome": "Ana", "perfil": "   "}])
    monkeypatch.setattr(vagas.banco, "Banco", lambda: banco)
    assert m.main(_args(ambiente)) == 2
    assert ambiente["coletar"] == []


def test_refresh_job_labels_only_the_missing_and_the_outdated_in_batches(monkeypatch):
    monkeypatch.setattr(m, "LABELS_BATCH", 2)
    current = Labeler(label_rules()).version
    banco = BancoFalso()
    banco.versions = {1: current, 2: None, 3: "older", 4: None}
    assert m.refresh_job_labels(banco) == 3
    assert [[r["job_id"] for r in rows] for rows in banco.label_batches] == [[2, 3], [4]]
    row = banco.label_batches[0][0]
    assert row["version"] == current and row["labels"]["stack"] == ["Python"]


def test_refresh_job_labels_never_stops_the_run(caplog):
    banco = BancoFalso()
    banco.labels_down = True
    assert m.refresh_job_labels(banco) == 0
    assert "could not store the job labels" in caplog.text


def test_main_com_banco_so_pedidos(ambiente, monkeypatch):
    import vagas.banco

    banco = BancoFalso(perfis=[{"id": "p1", "nome": "Ana", "perfil": "texto"}], pedidos=[_pedido(1, descricao="d")])
    banco.versions = {101: None}  # the job just added
    monkeypatch.setattr(vagas.banco, "Banco", lambda: banco)
    monkeypatch.setattr(m, "enrich", lambda v, t, p: EnrichedJob(v, _dados()))
    assert m.main(_args(ambiente, "--so-pedidos")) == 0
    assert banco.concluidos == [(1, 101, "")]
    assert ambiente["coletar"] == []
    assert [r["job_id"] for r in banco.label_batches[0]] == [101]


def test_main_com_banco_completo(ambiente, monkeypatch, caplog, capsys):
    import vagas.banco

    caplog.set_level("INFO")
    banco = BancoFalso(
        perfis=[{"id": "p1", "nome": "Ana", "perfil": "texto", "termos_busca": ["dbt"]},
                {"id": "p2", "nome": "Bia", "perfil": ""}],  # sem Meu Perfil: fica de fora
        chaves={"p1": ({"fraca/1"}, set())},  # a "Fraca" já está no banco
        sites=[{"empresa": "Cfg", "url": "https://cfg/carreiras"}, {"empresa": "Nova", "url": "https://nova/carreiras"}],
    )
    monkeypatch.setattr(vagas.banco, "Banco", lambda: banco)

    assert m.main(_args(ambiente)) == 0

    (cfg, fontes, perfis), = ambiente["coletar"]
    assert [p.id for p in perfis] == ["p1"] and fontes is None
    assert cfg["paginas_carreira"] == [{"empresa": "Cfg", "url": "https://cfg/carreiras"},
                                       {"empresa": "Nova", "url": "https://nova/carreiras"}]  # sem repetir o do config
    assert cfg["termos_portais"] == ["dbt"]
    (linhas,) = banco.lotes
    assert [l["empresa"] for l in linhas] == ["Boa"]
    (exec_,) = banco.execucoes
    # "Erro" was published 2 days ago: outside the 1-day window of a source with no history (collection_settings)
    assert exec_[:4] == ("p1", 1, 0, 0) and exec_[4].startswith("## p1 — ")
    assert ambiente["pdfs"] == []  # com banco o PDF não é gerado aqui
    assert (ambiente["saida"] / "p1" / "linhas.json").exists()
    # the logs and the summary of a run are public: profiles by code, never by name
    assert "perfis ativos: p1" in caplog.text
    assert "Ana" not in caplog.text and "Ana" not in capsys.readouterr().out


def test_main_daily_window_alerts_and_sample_check(ambiente, monkeypatch, capsys, caplog):
    import vagas.banco
    from app.modules.collection import daily

    agora = datetime.now(timezone.utc)
    for v in ambiente["brutas"]:
        v.extra[daily.SOURCE] = "greenhouse"
    sem_data = _v("Engenheiro de Dados IBM", company="IBM", url="https://ibm/1", dias=None, source="Portal IBM")
    sem_data.extra[daily.SOURCE] = "ibm"
    ambiente["brutas"].append(sem_data)
    ambiente["relatorio"].update(greenhouse=daily.SourceResult("greenhouse", 4),
                                 ibm=daily.SourceResult("ibm", 1),
                                 eightfold=daily.SourceResult("eightfold", 0),
                                 lever=daily.SourceResult("lever", error="HTTP 500"))
    cfg = yaml.safe_load(ambiente["config"].read_text(encoding="utf-8"))
    cfg.update(greenhouse=["acme"], lever=["lev"], empresas_excluir="unimed caruaru")
    ambiente["config"].write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")

    banco = BancoFalso(perfis=[{"id": "p1", "nome": "Ana", "perfil": "texto"}])
    tres_dias = (agora - timedelta(days=3)).isoformat()
    banco.historico = [{"source": "greenhouse", "run_started_at": tres_dias, "found": 9},  # missed two days
                       {"source": "ibm", "run_started_at": tres_dias, "found": 2},
                       {"source": "eightfold", "run_started_at": tres_dias, "found": 12}]
    banco.ajustes = [{"key": "sample_jobs_per_site", "value": 3}, {"key": "sample_min_coverage_pct", "value": 90}]
    monkeypatch.setattr(vagas.banco, "Banco", lambda: banco)
    lidos = []

    def list_jobs(site, cfg_):
        lidos.append(site["url"])
        return [_v("Engenheiro de Dados", company="Boa", url="https://boa/1"),
                _v("Engenheiro de Dados", company="Sumiu", url="https://sumiu/1"),
                _v("Engenheiro de Dados", company="Unimed Caruaru", url="https://unimed/1"),
                _v("Vendedor", company="Fora", url="https://fora/2")]

    monkeypatch.setattr(m.health, "list_jobs", list_jobs)
    salvos = []
    banco.record_site_status = salvos.append
    monkeypatch.setenv("GITHUB_ACTIONS", "true")

    assert m.main(_args(ambiente)) == 0

    (linhas,) = banco.lotes
    # the window of greenhouse reaches back to its last good run; IBM's undated job is new and its source is known
    assert sorted(l["empresa"] for l in linhas) == ["Boa", "Fraca", "IBM"]
    assert banco.avistadas == [{"chave_url": "ibm/1", "source": "ibm", "backlog": False}]
    rows = {r["source"]: r for r in banco.fontes_registradas}
    assert rows["eightfold"]["alert"].startswith("eightfold: 0 vagas sem erro (em ")
    assert rows["lever"]["error"] == "HTTP 500" and rows["greenhouse"]["alert"] is None
    assert sorted(lidos) == ["https://job-boards.greenhouse.io/acme", "https://jobs.lever.co/lev"]
    (amostra, _) = sorted(banco.amostras, key=lambda r: r["site_url"])
    assert amostra["sampled"] == 2 and amostra["missing"] == ["https://sumiu/1"]  # Unimed Caruaru is never searched
    assert salvos == [[]]  # no career page in this run's report
    out = capsys.readouterr().out
    assert "::warning title=Coleta de vagas::lever: falhou (HTTP 500)" in out
    assert "::warning title=Coleta de vagas::eightfold: 0 vagas sem erro" in out
    assert "::warning title=Coleta de vagas::Conferência por amostra em Acme: 1 de 2 vagas chegaram (50%25)" in out  # % escaped for GitHub
    md = (ambiente["saida"] / "resumo.md").read_text(encoding="utf-8")
    assert "### Alertas da coleta" in md and "- eightfold: 0 vagas sem erro" in md

    # bookkeeping that fails is logged; the run still ends well
    def quebra(rows):
        raise RuntimeError("source_runs fora do ar")

    banco.record_source_runs = quebra
    banco.lotes.clear()
    assert m.main(_args(ambiente)) == 0
    assert "não consegui gravar o registro da coleta" in caplog.text


def test_selecionar_ignora_empresas_excluidas():
    from app.modules.collection.job_filter import JobFilter
    from app.modules.collection.sources.job_ad import DIRECT, JobAd
    from app.modules.enrichment import SearchProfile

    cfg = {"filtro": {"incluir": "dados", "excluir": "estagio", "localizacao_ok": "brasil"}, "empresas_excluir": r"unimed\s*caruaru"}
    perfil = SearchProfile("p", "P", "texto", {}, JobFilter(cfg["filtro"]))
    vagas = [
        JobAd("Gupy", DIRECT, "Engenheiro de Dados", "Unimed Caruaru", "https://a/1"),
        JobAd("Gupy", DIRECT, "Analista de Dados", "UNIMED  CARUARU", "https://a/3"),
        JobAd("Gupy", DIRECT, "Engenheiro de Dados", "Unimed Recife", "https://a/2"),
    ]
    assert [v.company for v in m.selecionar(perfil, vagas, (set(), set()), cfg, None)] == ["Unimed Recife"]


def test_selecionar_zero_e_sem_limite():
    from app.modules.collection.job_filter import JobFilter
    from app.modules.collection.sources.job_ad import DIRECT, JobAd
    from app.modules.enrichment import SearchProfile

    cfg = {"filtro": {"incluir": "dados", "excluir": "estagio", "localizacao_ok": "brasil"}}
    vagas = [JobAd("Gupy", DIRECT, f"Engenheiro de Dados {i}", f"E{i}", f"https://a/{i}") for i in range(5)]
    sem_limite = SearchProfile("p", "P", "t", {}, JobFilter(cfg["filtro"]), max_jobs=0)
    assert len(m.selecionar(sem_limite, vagas, (set(), set()), cfg, None)) == 5
    assert len(m.selecionar(sem_limite, vagas, (set(), set()), cfg, 2)) == 2
    assert len(m.selecionar(sem_limite, vagas, (set(), set()), cfg, 0)) == 5


def test_triar_selecao_descartadas_viram_nao_aderente_sem_curriculo(monkeypatch):
    from app.modules.collection.job_filter import JobFilter
    from app.modules.enrichment import SearchProfile

    p = SearchProfile("p", "P", "t", {"cargos": "dados"}, JobFilter(FILTRO))
    boa, ruim = _v("Engenheiro de Dados", company="Boa"), _v("Vendas", company="Ruim", url="https://r/1")
    monkeypatch.setattr(m.triage, "triage_jobs", lambda vagas, pref: {0: (True, ""), 1: (False, "fora da área")})
    selecao = {"p": [boa, ruim]}
    resultados = {"p": m.Resultado(p)}
    m.triar_selecao(selecao, [p], resultados)
    assert selecao["p"] == [boa]
    (d,) = resultados["p"].descartadas
    assert d.job is ruim and d.data["motivo"] == "fora da área" and d.data["curriculo"] is None
    linha = m.linha_banco("p", d)
    assert linha["status"] == "Não aderente" and linha["curriculo"] is None and linha["sobre_mim"] == ""
    # perfil sem vagas não chama a triagem
    monkeypatch.setattr(m.triage, "triage_jobs", lambda *a: pytest.fail("não devia triar"))
    m.triar_selecao({"p": []}, [p], {"p": m.Resultado(p)})


def test_main_rejects_an_unknown_source(ambiente, capsys):
    with pytest.raises(SystemExit) as exit_:
        m.main(_args(ambiente, "--so-coletar", "--fontes", "gupy,orkut"))
    assert exit_.value.code == 2
    assert "fonte desconhecida: orkut" in capsys.readouterr().err
    assert ambiente["coletar"] == []


def test_running_the_module_calls_main(monkeypatch):
    import runpy

    monkeypatch.setattr(sys, "argv", ["vagas", "--help"])
    monkeypatch.delitem(sys.modules, "vagas.__main__")  # run it fresh, as `python -m vagas` does
    with pytest.raises(SystemExit) as exit_:
        runpy.run_module("vagas.__main__", run_name="__main__")
    assert exit_.value.code == 0
