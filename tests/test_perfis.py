import re

from falsos import vaga
from vagas.perfis import Perfil, juntar_termos, palavras_para_regex

CFG_FILTRO = {"incluir": "(dados)", "excluir": "(estagio)", "localizacao_ok": "(brasil|brazil)", "dias_max": 7}


def test_palavras_para_regex_vazio():
    assert palavras_para_regex([]) == ""
    assert palavras_para_regex(["", "  ", None]) == ""


def test_palavras_para_regex_palavra_inteira_e_caracteres_especiais():
    r = re.compile(palavras_para_regex([" python ", "back-end", "c++"]), re.I)
    assert r.search("Dev PYTHON Pleno")
    assert r.search("Desenvolvedor Back-End")
    assert r.search("Programador C++ sênior")
    assert not r.search("pythonista")  # não acha pedaço de palavra
    assert not r.search("xback-end")
    assert not r.search("backend")


def _linha(**kw):
    base = {"id": "p1", "nome": "Ana", "perfil": "Sou engenheira de dados", "cargos": "Eng. de Dados",
            "nao_quero": "vendas", "modalidades": ["Remoto"], "salario_minimo": 8000,
            "beneficios_desejados": "VR", "termos_busca": ["dbt"], "max_vagas_dia": "12",
            "palavras_incluir": [], "palavras_excluir": []}
    base.update(kw)
    return base


def test_do_banco_reads_the_accepted_cities_and_the_declared_groups():
    p = Perfil.do_banco(_linha(cidades_aceitas=["Recife"], grupos_afirmativos=["women"]), CFG_FILTRO)
    assert p.preferencias["cidades_aceitas"] == ["Recife"] and p.preferencias["grupos_afirmativos"] == ["women"]


def test_do_banco_sem_palavras_usa_o_filtro_padrao():
    p = Perfil.do_banco(_linha(), CFG_FILTRO)
    assert (p.id, p.nome, p.texto) == ("p1", "Ana", "Sou engenheira de dados")
    assert p.preferencias == {"cargos": "Eng. de Dados", "nao_quero": "vendas", "modalidades": ["Remoto"],
                              "salario_minimo": 8000, "beneficios_desejados": "VR", "cidades_aceitas": [],
                              "grupos_afirmativos": []}
    assert p.termos_busca == ["dbt"] and p.max_vagas == 12
    assert p.filtro.incluir.pattern == "(dados)" and p.filtro.excluir.pattern == "(estagio)"
    assert p.filtro.modalidades == {"Remoto"}


def test_do_banco_palavras_do_perfil_substituem_o_padrao_sem_mexer_no_config():
    cfg = dict(CFG_FILTRO)
    p = Perfil.do_banco(_linha(palavras_incluir=["golang"], palavras_excluir=["júnior"]), cfg)
    assert p.filtro.titulo_ok(vaga("Dev Golang"))
    assert not p.filtro.titulo_ok(vaga("Engenheiro de Dados"))  # "dados" deixou de valer
    assert not p.filtro.titulo_ok(vaga("Dev Golang Júnior"))
    assert cfg == CFG_FILTRO


def test_do_banco_campos_ausentes_tem_padrao():
    p = Perfil.do_banco({"id": "p2", "nome": "Bia"}, CFG_FILTRO)
    assert p.texto == "" and p.termos_busca == [] and p.max_vagas == 30
    assert p.preferencias["modalidades"] == [] and p.preferencias["salario_minimo"] == 0
    assert p.filtro.modalidades == set()


def test_local_usa_preferencias_do_config():
    cfg = {"filtro": CFG_FILTRO, "preferencias": {"modalidades": ["Híbrido"], "cargos": "x"}, "max_vagas_por_execucao": 5}
    p = Perfil.local("texto", cfg)
    assert (p.id, p.nome, p.texto, p.max_vagas) == ("local", "local", "texto", 5)
    assert p.preferencias is cfg["preferencias"]
    assert p.filtro.modalidades == {"Híbrido"}


def test_local_sem_preferencias():
    p = Perfil.local("", {"filtro": CFG_FILTRO})
    assert p.preferencias == {} and p.max_vagas == 60 and p.filtro.modalidades == set()


def _perfil(termos):
    p = Perfil.do_banco(_linha(termos_busca=termos), CFG_FILTRO)
    return p


def test_juntar_termos_sem_extras_devolve_o_mesmo_config():
    cfg = {"linkedin": {"termos": ["a"]}}
    assert juntar_termos(cfg, [_perfil([])]) is cfg


def test_juntar_termos_soma_sem_duplicar_e_sem_alterar_o_original():
    cfg = {
        "linkedin": {"termos": ["dados", "python"], "geo_id": 1},
        "gupy": {"empresas": ["x"]},
        "workday_termos": ["data"],
    }
    novo = juntar_termos(cfg, [_perfil(["python", "dbt"]), _perfil(["airflow", "dbt"])])
    assert novo["linkedin"] == {"termos": ["dados", "python", "dbt", "airflow"], "geo_id": 1}
    assert novo["gupy"] == {"empresas": ["x"], "termos": ["python", "dbt", "airflow"]}
    assert "solides" not in novo  # fonte fora do config continua fora
    assert novo["workday_termos"] == ["data", "python", "dbt", "airflow"]
    assert novo["termos_portais"] == ["python", "dbt", "airflow"]
    assert cfg["linkedin"]["termos"] == ["dados", "python"] and "termos_portais" not in cfg
