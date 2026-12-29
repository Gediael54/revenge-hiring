"""Acesso ao Supabase pela API REST (PostgREST), com a chave service_role do robô.

Variáveis: SUPABASE_URL e SUPABASE_SERVICE_ROLE_KEY. A service_role ignora RLS: ela só existe
no robô (secret do GitHub), nunca na página.
"""
from __future__ import annotations

import logging
import os
from datetime import datetime, timedelta, timezone

import requests

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.modules.matching import EligibilityRules
    from app.modules.rules import Catalog, TrackRules

log = logging.getLogger(__name__)

LOTE = 1000


class Banco:
    def __init__(self, url: str | None = None, chave: str | None = None, sessao: requests.Session | None = None):
        self.url = (url or os.environ["SUPABASE_URL"]).rstrip("/") + "/rest/v1"
        chave = chave or os.environ["SUPABASE_SERVICE_ROLE_KEY"]
        self.http = sessao or requests.Session()
        self.http.headers.update({"apikey": chave, "Authorization": f"Bearer {chave}"})

    def _get_tudo(self, tabela: str, params: dict) -> list[dict]:
        linhas, inicio = [], 0
        while True:
            r = self.http.get(
                f"{self.url}/{tabela}",
                params=params,
                headers={"Range-Unit": "items", "Range": f"{inicio}-{inicio + LOTE - 1}"},
                timeout=60,
            )
            r.raise_for_status()
            lote = r.json()
            linhas += lote
            if len(lote) < LOTE:
                return linhas
            inicio += LOTE

    def track_rules(self) -> "TrackRules":
        """The job track rules (tables tracks, track_rules, track_neighbors, track_promotions, track_settings)."""
        from app.modules.rules import TrackRules

        tables = ("tracks", "track_rules", "track_neighbors", "track_promotions", "track_settings")
        return TrackRules.from_rows(*(self._get_tudo(t, {"select": "*"}) for t in tables))

    def eligibility(self) -> "EligibilityRules":
        """Who may apply: the affirmative groups and the match settings (tables affirmative_groups, match_settings)."""
        from app.modules.matching import EligibilityRules

        return EligibilityRules.from_rows(self._get_tudo("affirmative_groups", {"select": "*"}),
                                          self._get_tudo("match_settings", {"select": "*"}))

    def catalog(self) -> "Catalog":
        """The engines' catalog: areas, track groups and the technology vocabulary (tables in CATALOG_TABLES)."""
        from app.modules.rules import CATALOG_TABLES, Catalog

        return Catalog.from_rows({t: self._get_tudo(t, {"select": "*"}) for t in CATALOG_TABLES})

    def label_rules(self) -> dict[str, list[dict]]:
        """The rule tables behind a job's labels (app.modules.jobs Labeler)."""
        from app.modules.jobs import LABEL_TABLES

        return {t: self._get_tudo(t, {"select": "*"}) for t in LABEL_TABLES}

    def label_versions(self) -> dict[int, str | None]:
        """{job id: version of its stored labels, None without them}, for every job."""
        rows = self._get_tudo("vagas", {"select": "id,job_labels(version)", "order": "id"})
        return {r["id"]: (r["job_labels"] or {}).get("version") for r in rows}

    def jobs_to_label(self, ids: list[int]) -> list[dict]:
        from app.modules.jobs import LABEL_COLUMNS

        return self._get_tudo("vagas", {"id": f"in.({','.join(map(str, ids))})", "order": "id",
                                        "select": ",".join(("id", *LABEL_COLUMNS))})

    def save_job_labels(self, rows: list[dict]) -> None:
        r = self.http.post(f"{self.url}/job_labels", params={"on_conflict": "job_id"}, json=rows,
                           headers={"Prefer": "resolution=merge-duplicates,return=minimal"}, timeout=60)
        r.raise_for_status()

    def perfis_ativos(self) -> list[dict]:
        return self._get_tudo("perfis", {"ativo": "eq.true", "select": "*", "order": "criado_em"})

    def profile_translations(self) -> dict[str, dict[str, dict[str, str]]]:
        """{profile id: {language: {line of the profile: the line in that language}}}."""
        out: dict[str, dict[str, dict[str, str]]] = {}
        for r in self._get_tudo("profile_translations", {"select": "perfil_id,language,source,text",
                                                         "order": "perfil_id,language,source_hash"}):
            out.setdefault(r["perfil_id"], {}).setdefault(r["language"], {})[r["source"]] = r["text"]
        return out

    def save_profile_translations(self, rows: list[dict]) -> None:
        if not rows:
            return
        r = self.http.post(f"{self.url}/profile_translations",
                           params={"on_conflict": "perfil_id,language,source_hash"}, json=rows,
                           # a line the person translated in the meantime stays as they wrote it
                           headers={"Prefer": "resolution=ignore-duplicates,return=minimal"}, timeout=60)
        r.raise_for_status()

    def chaves(self, perfil_id: str) -> tuple[set[str], set[str]]:
        linhas = self._get_tudo("vagas", {"perfil_id": f"eq.{perfil_id}", "select": "chave_url,chave_titulo"})
        return {l["chave_url"] for l in linhas}, {l["chave_titulo"] for l in linhas if l["chave_titulo"]}

    def inserir_vagas(self, linhas: list[dict]) -> None:
        """Insere ignorando as que já existem (mesmo perfil e link)."""
        for i in range(0, len(linhas), 200):
            r = self.http.post(
                f"{self.url}/vagas",
                params={"on_conflict": "perfil_id,chave_url"},
                json=linhas[i : i + 200],
                headers={"Prefer": "resolution=ignore-duplicates,return=minimal"},
                timeout=60,
            )
            r.raise_for_status()
        log.info("%d vagas gravadas", len(linhas))

    def registrar_execucao(self, perfil_id: str, iniciada_em: str, novas: int, descartadas: int, falhas: int, resumo: str) -> None:
        r = self.http.post(
            f"{self.url}/execucoes",
            json={
                "perfil_id": perfil_id, "iniciada_em": iniciada_em, "terminada_em": datetime.now(timezone.utc).isoformat(),
                "novas": novas, "descartadas": descartadas, "falhas": falhas, "resumo": resumo,
            },
            headers={"Prefer": "return=minimal"},
            timeout=60,
        )
        r.raise_for_status()

    def pedidos_pendentes(self) -> list[dict]:
        return self._get_tudo("pedidos", {"status": "eq.Pendente", "select": "*", "order": "criado_em"})

    def inserir_vaga(self, linha: dict) -> int:
        """Grava uma vaga (ou atualiza a do mesmo link) e devolve o id."""
        r = self.http.post(
            f"{self.url}/vagas",
            params={"on_conflict": "perfil_id,chave_url"},
            json=linha,
            headers={"Prefer": "resolution=merge-duplicates,return=representation"},
            timeout=60,
        )
        r.raise_for_status()
        return r.json()[0]["id"]

    def concluir_pedido(self, pedido_id: int, *, vaga_id: int | None = None, erro: str = "") -> None:
        corpo = {
            "status": "Erro" if erro else "Processado",
            "erro": erro[:500],
            "vaga_id": vaga_id,
            "processado_em": datetime.now(timezone.utc).isoformat(),
        }
        r = self.http.patch(f"{self.url}/pedidos", params={"id": f"eq.{pedido_id}"}, json=corpo, timeout=60)
        r.raise_for_status()

    def vagas_do_perfil(self, perfil_id: str, colunas: str) -> list[dict]:
        return self._get_tudo("vagas", {"perfil_id": f"eq.{perfil_id}", "select": colunas})

    def atualizar_vaga(self, vaga_id: int, campos: dict) -> None:
        r = self.http.patch(f"{self.url}/vagas", params={"id": f"eq.{vaga_id}"}, json=campos,
                            headers={"Prefer": "return=minimal"}, timeout=60)
        r.raise_for_status()

    def sites_carreira(self) -> list[dict]:
        """Só as páginas que o Claude lê; as fontes com API são coletadas direto."""
        return self._get_tudo(
            "sites_carreira", {"ativo": "eq.true", "sistema": "eq.Página (Claude)", "select": "empresa,url"}
        )

    def sincronizar_sites(self, sites: list[dict]) -> None:
        """Grava a base do robô na lista de sites (da_base, sem autor). Linhas de pessoas não mudam."""
        linhas = [{**s, "da_base": True, "criado_por": None} for s in sites]
        for i in range(0, len(linhas), 200):
            r = self.http.post(
                f"{self.url}/sites_carreira",
                params={"on_conflict": "url"},
                json=linhas[i : i + 200],
                headers={"Prefer": "resolution=merge-duplicates,return=minimal"},
                timeout=60,
            )
            r.raise_for_status()
        log.info("%d sites da base sincronizados", len(linhas))

    def arquivar_antigas(self, dias_nova: int, dias_nao_aderente: int) -> None:
        """Nova há mais de `dias_nova` dias vira Arquivada; Não aderente há mais de `dias_nao_aderente` é apagada.

        Candidatei, Entrevista, Proposta e Encerrada nunca são tocadas.
        """
        hoje = datetime.now(timezone.utc).date()
        limite_nova = (hoje - timedelta(days=dias_nova)).isoformat()
        limite_fora = (hoje - timedelta(days=dias_nao_aderente)).isoformat()
        r = self.http.patch(
            f"{self.url}/vagas",
            params={"status": "eq.Nova", "coletada_em": f"lt.{limite_nova}"},
            json={"status": "Arquivada"},
            headers={"Prefer": "return=minimal"},
            timeout=60,
        )
        r.raise_for_status()
        r = self.http.delete(
            f"{self.url}/vagas",
            params={"status": "eq.Não aderente", "coletada_em": f"lt.{limite_fora}"},
            headers={"Prefer": "return=minimal"},
            timeout=60,
        )
        r.raise_for_status()
        log.info("arquivadas as Novas de antes de %s; apagadas as Não aderentes de antes de %s", limite_nova, limite_fora)

    # ---------------------------------------------------------------- reliable collection (app.modules.collection.daily)
    def collection_settings(self) -> list[dict]:
        return self._get_tudo("collection_settings", {"select": "key,value"})

    def source_history(self, since: datetime) -> list[dict]:
        """Rows of source_runs since `since`: one per source per run."""
        return self._get_tudo("source_runs", {"run_started_at": f"gte.{since.isoformat()}",
                                              "select": "source,run_started_at,found,error,alert"})

    def recent_sightings(self, since: datetime) -> dict[str, datetime]:
        """{chave_url: first_seen_at} of the jobs without a date first seen since `since` (backlog left out)."""
        rows = self._get_tudo("job_sightings", {"first_seen_at": f"gte.{since.isoformat()}", "backlog": "is.false",
                                                "select": "chave_url,first_seen_at"})
        return {r["chave_url"]: datetime.fromisoformat(r["first_seen_at"].replace("Z", "+00:00")) for r in rows}

    def record_sightings(self, rows: list[dict]) -> dict[str, bool]:
        """Records first sightings, keeping the existing ones; returns {chave_url: backlog} of the new rows only."""
        new: dict[str, bool] = {}
        for i in range(0, len(rows), 200):
            r = self.http.post(
                f"{self.url}/job_sightings",
                params={"on_conflict": "chave_url", "select": "chave_url,backlog"},
                json=rows[i : i + 200],
                headers={"Prefer": "resolution=ignore-duplicates,return=representation"},
                timeout=60,
            )
            r.raise_for_status()
            new.update({x["chave_url"]: x["backlog"] for x in r.json()})
        return new

    def _insert(self, table: str, rows: list[dict]) -> None:
        if not rows:
            return
        r = self.http.post(f"{self.url}/{table}", json=rows, headers={"Prefer": "return=minimal"}, timeout=60)
        r.raise_for_status()

    def record_source_runs(self, rows: list[dict]) -> None:
        self._insert("source_runs", rows)

    def record_site_status(self, results: list[dict]) -> None:
        """What each career site's last reading gave, on its row (matched by url)."""
        for r in results:
            resp = self.http.patch(
                f"{self.url}/sites_carreira",
                params={"url": f"eq.{r['url']}"},
                json={k: r[k] for k in ("last_checked_at", "last_found_count", "last_error")},
                headers={"Prefer": "return=minimal"},
                timeout=60,
            )
            resp.raise_for_status()

    def record_sample_checks(self, rows: list[dict]) -> None:
        self._insert("sample_checks", rows)

    # ---------------------------------------------------------------- LinkedIn posts (app.modules.content.drafting)
    def post_settings(self) -> dict:
        return self._get_tudo("post_settings", {"select": "*"})[0]

    def post_rules(self) -> list[dict]:
        return self._get_tudo("post_rules", {"select": "*", "order": "position"})

    def carousel_rules(self) -> list[dict]:
        return self._get_tudo("carousel_rules", {"select": "*", "order": "position"})

    def has_post(self, perfil_id: str, day) -> bool:
        return bool(self._get_tudo("posts", {"perfil_id": f"eq.{perfil_id}", "created_on": f"eq.{day.isoformat()}",
                                             "select": "id"}))

    def recent_matching_jobs(self, perfil_id: str, since) -> list[dict]:
        """The profile's matching jobs collected since `since`, with their asked skills."""
        return self._get_tudo("vagas", {"perfil_id": f"eq.{perfil_id}", "aderente": "eq.true",
                                        "coletada_em": f"gte.{since.isoformat()}",
                                        "select": "id,url,atividades,requisitos,competencias_vaga"})

    def recent_topics(self, perfil_id: str, since) -> set[str]:
        rows = self._get_tudo("posts", {"perfil_id": f"eq.{perfil_id}", "created_on": f"gte.{since.isoformat()}",
                                        "select": "topic_key"})
        return {r["topic_key"] for r in rows}

    # tip carousels (docs/carousel-engine.md): catalogue, allow-list, templates and rules, all read-only rows
    def doc_sources(self) -> list[dict]:
        return self._get_tudo("doc_sources", {"select": "*", "order": "technology"})

    def tips(self) -> list[dict]:
        return self._get_tudo("tips", {"select": "*", "order": "id"})

    def carousel_templates(self) -> list[dict]:
        return self._get_tudo("carousel_templates", {"select": "*", "order": "position"})

    def tip_rules(self) -> list[dict]:
        return self._get_tudo("tip_rules", {"select": "*", "order": "position"})

    def problem_phrases(self) -> list[dict]:
        return self._get_tudo("problem_phrases", {"select": "*", "order": "position"})

    def content_focus(self) -> list[dict]:
        return self._get_tudo("content_focus", {"select": "*", "order": "id"})

    def used_tips(self, perfil_id: str) -> set[str]:
        rows = self._get_tudo("posts", {"perfil_id": f"eq.{perfil_id}", "tip_id": "not.is.null", "select": "tip_id"})
        return {r["tip_id"] for r in rows}

    def insert_post(self, row: dict) -> None:
        r = self.http.post(f"{self.url}/posts", json=row, headers={"Prefer": "return=minimal"}, timeout=60)
        r.raise_for_status()
