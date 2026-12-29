from datetime import datetime

import pytest
import requests

from falsos import Resposta, bloquear_rede  # noqa: F401
from vagas import banco as banco_mod
from vagas.banco import LOTE, Banco

pytestmark = pytest.mark.usefixtures("bloquear_rede")

URL = "https://proj.supabase.co"
REST = URL + "/rest/v1"


class SessaoFalsa:
    """Anota cada chamada; responde com o que estiver em `respostas` (lista consumida na ordem)."""

    def __init__(self, *respostas):
        self.headers = {}
        self.respostas = list(respostas)
        self.chamadas = []

    def _responder(self, metodo, url, **kw):
        self.chamadas.append({"metodo": metodo, "url": url, **kw})
        return self.respostas.pop(0) if self.respostas else Resposta([])

    def get(self, url, **kw):
        return self._responder("GET", url, **kw)

    def post(self, url, **kw):
        return self._responder("POST", url, **kw)

    def patch(self, url, **kw):
        return self._responder("PATCH", url, **kw)

    def delete(self, url, **kw):
        return self._responder("DELETE", url, **kw)


def _banco(*respostas):
    s = SessaoFalsa(*respostas)
    return Banco(URL + "/", "chave-secreta", sessao=s), s


def test_autenticacao_e_url_base():
    b, s = _banco()
    assert b.url == REST  # barra final some
    assert s.headers == {"apikey": "chave-secreta", "Authorization": "Bearer chave-secreta"}


def test_le_url_e_chave_do_ambiente(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://env.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "k-env")
    s = SessaoFalsa()
    b = Banco(sessao=s)
    assert b.url == "https://env.supabase.co/rest/v1"
    assert s.headers["apikey"] == "k-env"


def test_sem_ambiente_falha_cedo(monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    with pytest.raises(KeyError):
        Banco(sessao=SessaoFalsa())


def test_sem_sessao_cria_requests_session(monkeypatch):
    b = Banco(URL, "k")
    assert isinstance(b.http, requests.Session)
    assert b.http.headers["Authorization"] == "Bearer k"


def test_perfis_ativos_uma_pagina():
    b, s = _banco(Resposta([{"id": "a"}, {"id": "b"}]))
    assert b.perfis_ativos() == [{"id": "a"}, {"id": "b"}]
    (c,) = s.chamadas
    assert c["metodo"] == "GET" and c["url"] == f"{REST}/perfis"
    assert c["params"] == {"ativo": "eq.true", "select": "*", "order": "criado_em"}
    assert c["headers"] == {"Range-Unit": "items", "Range": "0-999"}
    assert c["timeout"] == 60


def test_paginacao_passa_de_1000_linhas():
    pag1 = [{"chave_url": f"u{i}", "chave_titulo": f"t{i}"} for i in range(LOTE)]
    pag2 = [{"chave_url": f"u{i}", "chave_titulo": f"t{i}"} for i in range(LOTE, 2 * LOTE)]
    pag3 = [{"chave_url": "ultima", "chave_titulo": ""}]
    b, s = _banco(Resposta(pag1), Resposta(pag2), Resposta(pag3))

    links, titulos = b.chaves("perfil-1")

    assert [c["headers"]["Range"] for c in s.chamadas] == ["0-999", "1000-1999", "2000-2999"]
    assert all(c["params"] == {"perfil_id": "eq.perfil-1", "select": "chave_url,chave_titulo"} for c in s.chamadas)
    assert all(c["url"] == f"{REST}/vagas" for c in s.chamadas)
    assert len(links) == 2 * LOTE + 1 and "ultima" in links
    assert len(titulos) == 2 * LOTE and "" not in titulos  # chave_titulo vazia não entra


def test_paginacao_exatamente_1000_pede_mais_uma_pagina_vazia():
    b, s = _banco(Resposta([{"id": i} for i in range(LOTE)]), Resposta([]))
    assert len(b.pedidos_pendentes()) == LOTE
    assert len(s.chamadas) == 2
    assert s.chamadas[0]["url"] == f"{REST}/pedidos"
    assert s.chamadas[0]["params"] == {"status": "eq.Pendente", "select": "*", "order": "criado_em"}


def test_get_com_erro_http_levanta():
    b, _ = _banco(Resposta(status_code=401))
    with pytest.raises(requests.HTTPError):
        b.perfis_ativos()


def test_sites_carreira():
    b, s = _banco(Resposta([{"empresa": "X", "url": "https://x/carreiras"}]))
    assert b.sites_carreira() == [{"empresa": "X", "url": "https://x/carreiras"}]
    assert s.chamadas[0]["url"] == f"{REST}/sites_carreira"
    # só as páginas que o Claude lê; as fontes com API são coletadas direto
    assert s.chamadas[0]["params"] == {"ativo": "eq.true", "sistema": "eq.Página (Claude)", "select": "empresa,url"}


def test_inserir_vagas_em_lotes_de_200_ignorando_duplicadas():
    linhas = [{"chave_url": f"u{i}"} for i in range(450)]
    b, s = _banco()
    b.inserir_vagas(linhas)
    assert [len(c["json"]) for c in s.chamadas] == [200, 200, 50]
    assert [c["json"][0]["chave_url"] for c in s.chamadas] == ["u0", "u200", "u400"]
    for c in s.chamadas:
        assert c["metodo"] == "POST" and c["url"] == f"{REST}/vagas"
        assert c["params"] == {"on_conflict": "perfil_id,chave_url"}
        assert c["headers"] == {"Prefer": "resolution=ignore-duplicates,return=minimal"}


def test_inserir_vagas_vazio_nao_chama_a_api():
    b, s = _banco()
    b.inserir_vagas([])
    assert s.chamadas == []


def test_inserir_vagas_erro_http_levanta():
    b, _ = _banco(Resposta(status_code=400))
    with pytest.raises(requests.HTTPError):
        b.inserir_vagas([{"chave_url": "x"}])


def test_registrar_execucao():
    b, s = _banco(Resposta(status_code=201))
    b.registrar_execucao("p1", "2026-12-15T10:00:00+00:00", 3, 2, 1, "## resumo")
    (c,) = s.chamadas
    assert c["url"] == f"{REST}/execucoes" and c["headers"] == {"Prefer": "return=minimal"}
    corpo = dict(c["json"])
    terminada = datetime.fromisoformat(corpo.pop("terminada_em"))
    assert terminada.tzinfo is not None
    assert corpo == {"perfil_id": "p1", "iniciada_em": "2026-12-15T10:00:00+00:00", "novas": 3,
                     "descartadas": 2, "falhas": 1, "resumo": "## resumo"}


def test_inserir_vaga_faz_upsert_e_devolve_id():
    b, s = _banco(Resposta([{"id": 42, "titulo": "x"}], status_code=201))
    assert b.inserir_vaga({"chave_url": "x"}) == 42
    (c,) = s.chamadas
    assert c["url"] == f"{REST}/vagas" and c["json"] == {"chave_url": "x"}
    assert c["params"] == {"on_conflict": "perfil_id,chave_url"}
    assert c["headers"] == {"Prefer": "resolution=merge-duplicates,return=representation"}


def test_concluir_pedido_ok():
    b, s = _banco()
    b.concluir_pedido(7, vaga_id=42)
    (c,) = s.chamadas
    assert c["metodo"] == "PATCH" and c["url"] == f"{REST}/pedidos" and c["params"] == {"id": "eq.7"}
    assert c["json"]["status"] == "Processado" and c["json"]["erro"] == "" and c["json"]["vaga_id"] == 42
    assert datetime.fromisoformat(c["json"]["processado_em"]).tzinfo is not None


def test_concluir_pedido_com_erro_corta_em_500_caracteres():
    b, s = _banco()
    b.concluir_pedido(8, erro="x" * 900)
    corpo = s.chamadas[0]["json"]
    assert corpo["status"] == "Erro" and len(corpo["erro"]) == 500 and corpo["vaga_id"] is None


def test_lote_e_o_limite_padrao_do_postgrest():
    assert banco_mod.LOTE == 1000


def test_sincronizar_sites_grava_a_base_sem_autor_em_lotes():
    sites = [{"empresa": f"E{i}", "url": f"https://x/{i}", "sistema": "Greenhouse"} for i in range(250)]
    b, s = _banco()
    b.sincronizar_sites(sites)
    assert [len(c["json"]) for c in s.chamadas] == [200, 50]
    c = s.chamadas[0]
    assert c["url"] == f"{REST}/sites_carreira"
    assert c["params"] == {"on_conflict": "url"}
    assert c["headers"]["Prefer"] == "resolution=merge-duplicates,return=minimal"
    assert c["json"][0] == {"empresa": "E0", "url": "https://x/0", "sistema": "Greenhouse", "da_base": True, "criado_por": None}


def test_arquivar_antigas_so_mexe_em_nova_e_nao_aderente(monkeypatch):
    class Data(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 12, 31, 12, 0, tzinfo=tz)

    monkeypatch.setattr(banco_mod, "datetime", Data)
    b, s = _banco()
    b.arquivar_antigas(21, 90)
    arquivar, apagar = s.chamadas
    assert arquivar["metodo"] == "PATCH" and arquivar["url"] == f"{REST}/vagas"
    assert arquivar["params"] == {"status": "eq.Nova", "coletada_em": "lt.2026-12-10"}
    assert arquivar["json"] == {"status": "Arquivada"}
    assert apagar["metodo"] == "DELETE"
    assert apagar["params"] == {"status": "eq.Não aderente", "coletada_em": "lt.2026-10-02"}


def test_track_rules_reads_the_five_tables():
    b, s = _banco(
        Resposta([{"id": "other", "label": "Outras", "is_fallback": True},
                  {"id": "data", "label": "Dados", "is_fallback": False}]),
        Resposta([{"track_id": "data", "position": 1, "pattern": "dados"}]),
        Resposta([{"track_id": "other", "neighbor_id": "data", "closeness": "related"}]),
        Resposta([]),
        Resposta([{"key": "related_penalty", "value": "10"}]),
    )
    rules = b.track_rules()
    assert [c["url"].rsplit("/", 1)[1] for c in s.chamadas] == [
        "tracks", "track_rules", "track_neighbors", "track_promotions", "track_settings"]
    assert rules.fallback == "Outras" and rules.related == {"Outras": frozenset({"Dados"})}
    assert rules.related_penalty == 10


def test_eligibility_reads_the_groups_and_the_match_settings():
    b, s = _banco(
        Resposta([{"id": "women", "position": 10, "label": "Mulheres", "pattern": r"\bmulheres\b"}]),
        Resposta([{"key": "placeless_location_pattern", "value": "brasil"}]),
    )
    rules = b.eligibility()
    assert [c["url"].rsplit("/", 1)[1] for c in s.chamadas] == ["affirmative_groups", "match_settings"]
    assert [g.id for g in rules.reserved_for("Dev - vaga para mulheres")] == ["women"]
    assert not rules.names_a_place("Brasil")


def test_catalog_reads_the_catalog_tables():
    import json

    from app.modules.rules import CATALOG_TABLES
    from conftest import CATALOG_ROWS

    rows = json.loads(CATALOG_ROWS.read_text(encoding="utf-8"))
    b, s = _banco(*(Resposta(rows[t]) for t in CATALOG_TABLES))
    catalog = b.catalog()
    assert [c["url"].rsplit("/", 1)[1] for c in s.chamadas] == list(CATALOG_TABLES)
    assert catalog.fallback_group == "Misto" and len(catalog.areas) == 8


def test_vagas_do_perfil_e_atualizar_vaga():
    b, s = _banco(Resposta([{"id": 1}]), Resposta(None))
    assert b.vagas_do_perfil("p1", "id,status") == [{"id": 1}]
    b.atualizar_vaga(7, {"status": "Nova"})
    get, patch = s.chamadas
    assert get["params"] == {"perfil_id": "eq.p1", "select": "id,status"}
    assert patch["metodo"] == "PATCH" and patch["params"] == {"id": "eq.7"} and patch["json"] == {"status": "Nova"}


# ---------------------------------------------------------------- reliable collection

def test_collection_settings_and_source_history():
    from datetime import timezone

    b, s = _banco(Resposta([{"key": "window_max_days", "value": 7}]), Resposta([{"source": "lever"}]))
    assert b.collection_settings() == [{"key": "window_max_days", "value": 7}]
    since = datetime(2026, 12, 1, tzinfo=timezone.utc)
    assert b.source_history(since) == [{"source": "lever"}]
    assert s.chamadas[0]["url"] == f"{REST}/collection_settings"
    assert s.chamadas[1]["url"] == f"{REST}/source_runs"
    assert s.chamadas[1]["params"] == {"run_started_at": "gte.2026-12-01T00:00:00+00:00",
                                       "select": "source,run_started_at,found,error,alert"}


def test_recent_sightings_leave_the_backlog_out():
    from datetime import timezone

    b, s = _banco(Resposta([{"chave_url": "a/1", "first_seen_at": "2026-12-16T11:00:00Z"}]))
    seen = b.recent_sightings(datetime(2026, 12, 16, tzinfo=timezone.utc))
    assert seen == {"a/1": datetime(2026, 12, 16, 11, tzinfo=timezone.utc)}
    assert s.chamadas[0]["url"] == f"{REST}/job_sightings"
    assert s.chamadas[0]["params"]["backlog"] == "is.false"
    assert s.chamadas[0]["params"]["first_seen_at"] == "gte.2026-12-16T00:00:00+00:00"


def test_record_sightings_keeps_existing_rows_and_returns_only_the_new_ones():
    rows = [{"chave_url": f"a/{i}", "source": "ibm", "backlog": False} for i in range(250)]
    b, s = _banco(Resposta([{"chave_url": "a/1", "backlog": False}]), Resposta([{"chave_url": "a/240", "backlog": True}]))
    assert b.record_sightings(rows) == {"a/1": False, "a/240": True}
    assert [len(c["json"]) for c in s.chamadas] == [200, 50]
    assert s.chamadas[0]["params"] == {"on_conflict": "chave_url", "select": "chave_url,backlog"}
    assert s.chamadas[0]["headers"]["Prefer"] == "resolution=ignore-duplicates,return=representation"


def test_record_source_runs_and_sample_checks_skip_empty_lists():
    b, s = _banco()
    b.record_source_runs([])
    b.record_sample_checks([])
    assert s.chamadas == []
    b.record_source_runs([{"source": "lever"}])
    b.record_sample_checks([{"site_url": "u"}])
    assert [(c["url"], c["json"]) for c in s.chamadas] == [(f"{REST}/source_runs", [{"source": "lever"}]),
                                                         (f"{REST}/sample_checks", [{"site_url": "u"}])]
    b, s = _banco(Resposta(status_code=500))
    with pytest.raises(requests.HTTPError):
        b.record_source_runs([{"source": "lever"}])


def test_label_rules_reads_every_table():
    from app.modules.jobs import LABEL_TABLES

    b, s = _banco()
    assert b.label_rules() == {t: [] for t in LABEL_TABLES}
    assert [c["url"] for c in s.chamadas] == [f"{REST}/{t}" for t in LABEL_TABLES]


def test_label_versions_and_the_jobs_to_label():
    b, s = _banco(Resposta([{"id": 1, "job_labels": {"version": "v1"}}, {"id": 2, "job_labels": None}]),
                  Resposta([{"id": 2, "titulo": "Data Engineer"}]))
    assert b.label_versions() == {1: "v1", 2: None}
    assert b.jobs_to_label([2, 5]) == [{"id": 2, "titulo": "Data Engineer"}]
    assert s.chamadas[0]["params"] == {"select": "id,job_labels(version)", "order": "id"}
    assert s.chamadas[1]["params"]["id"] == "in.(2,5)"
    assert s.chamadas[1]["params"]["select"].startswith("id,titulo,requisitos,")


def test_save_job_labels_replaces_the_stored_ones():
    b, s = _banco()
    rows = [{"job_id": 2, "version": "v1", "labels": {}}]
    b.save_job_labels(rows)
    (c,) = s.chamadas
    assert (c["metodo"], c["url"], c["params"], c["json"]) == ("POST", f"{REST}/job_labels", {"on_conflict": "job_id"}, rows)
    assert c["headers"] == {"Prefer": "resolution=merge-duplicates,return=minimal"}


def test_record_site_status_patches_each_row_by_url():
    sent = []

    class Response:
        def raise_for_status(self):
            sent.append("checked")

    class Http:
        def patch(self, url, **kw):
            sent.append((url, kw))
            return Response()

    banco = banco_mod.Banco("https://db", "key")
    banco.http = Http()
    status = {"last_checked_at": "2026-12-16T00:00:00+00:00", "last_found_count": 3, "last_error": None}
    banco.record_site_status([{"url": "https://ok", "extra": 1, **status}])
    assert sent == [(f"{banco.url}/sites_carreira", {"params": {"url": "eq.https://ok"}, "json": status,
                                                     "headers": {"Prefer": "return=minimal"}, "timeout": 60}), "checked"]
