"""The robot's database access (app.robot.store): what each call asks PostgREST."""

import json
from datetime import UTC, date, datetime, tzinfo

import pytest
import requests

from app.modules.jobs import LABEL_TABLES
from app.modules.rules import CATALOG_TABLES
from app.robot import store as store_module
from app.robot.store import PAGE_SIZE, RobotStore
from tests.robot_samples import CATALOG_ROWS, REST, URL, Answer, FakeSession, stored

IGNORE = {"Prefer": "resolution=ignore-duplicates,return=minimal"}
MERGE = {"Prefer": "resolution=merge-duplicates,return=minimal"}
MINIMAL = {"Prefer": "return=minimal"}


def tables(session: FakeSession) -> list[str]:
    return [c["url"].removeprefix(f"{REST}/") for c in session.calls]


# ---------------------------------------------------------------- access
def test_the_key_and_the_base_url() -> None:
    db, session = stored()
    assert db.url == REST  # the trailing slash is gone
    assert (
        session.headers["apikey"] == "secret-key" and session.headers["Authorization"] == "Bearer secret-key"
    )


def test_url_and_key_come_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SUPABASE_URL", "https://env.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "k-env")
    db = RobotStore()
    assert db.url == "https://env.supabase.co/rest/v1"
    assert type(db.http) is requests.Session and db.http.headers["apikey"] == "k-env"
    monkeypatch.delenv("SUPABASE_URL")
    with pytest.raises(KeyError):
        RobotStore()


# ---------------------------------------------------------------- reading
def test_one_page() -> None:
    db, session = stored(Answer([{"id": "a"}, {"id": "b"}]))
    assert db.active_profiles() == [{"id": "a"}, {"id": "b"}]
    assert session.calls == [
        {
            "method": "GET",
            "url": f"{REST}/profiles",
            "params": {"active": "eq.true", "select": "*", "order": "created_at"},
            "headers": {"Range-Unit": "items", "Range": "0-999"},
            "timeout": 60,
        }
    ]


def test_more_than_a_thousand_rows_take_more_pages() -> None:
    def page(start: int) -> Answer:
        return Answer(
            [{"chave_url": f"u{i}", "chave_titulo": f"t{i}"} for i in range(start, start + PAGE_SIZE)]
        )

    db, session = stored(page(0), page(PAGE_SIZE), Answer([{"chave_url": "last", "chave_titulo": ""}]))
    links, titles = db.known_keys("profile-1")
    assert [c["headers"]["Range"] for c in session.calls] == ["0-999", "1000-1999", "2000-2999"]
    assert all(
        c["params"] == {"perfil_id": "eq.profile-1", "select": "chave_url,chave_titulo"}
        for c in session.calls
    )
    assert len(links) == 2 * PAGE_SIZE + 1 and "last" in links
    assert len(titles) == 2 * PAGE_SIZE and "" not in titles  # an empty title key does not count


def test_exactly_one_page_asks_for_the_next() -> None:
    db, session = stored(Answer([{"id": i} for i in range(PAGE_SIZE)]), Answer([]))
    assert len(db.pending_requests()) == PAGE_SIZE == 1000  # PostgREST's default limit
    assert tables(session) == ["job_requests", "job_requests"]
    assert session.calls[0]["params"] == {"status": "eq.Pendente", "select": "*", "order": "created_at"}


def test_an_http_error_is_raised() -> None:
    with pytest.raises(requests.HTTPError):
        stored(Answer(status_code=401))[0].active_profiles()
    with pytest.raises(requests.HTTPError):
        stored(Answer(status_code=400))[0].insert_jobs([{"chave_url": "x"}])


def test_career_pages_are_only_the_ones_claude_reads() -> None:
    db, session = stored(Answer([{"empresa": "X", "url": "https://x/carreiras"}]))
    assert db.career_pages() == [{"empresa": "X", "url": "https://x/carreiras"}]
    assert tables(session) == ["career_sites"]
    assert session.calls[0]["params"] == {
        "active": "eq.true",
        "system": "eq.Página (Claude)",
        "select": "empresa:company,url",
    }


# ---------------------------------------------------------------- rules
def test_track_rules_read_the_five_tables() -> None:
    db, session = stored(
        Answer(
            [
                {"id": "other", "label": "Outras", "is_fallback": True},
                {"id": "data", "label": "Dados", "is_fallback": False},
            ]
        ),
        Answer([{"track_id": "data", "position": 1, "pattern": "dados"}]),
        Answer([{"track_id": "other", "neighbor_id": "data", "closeness": "related"}]),
        Answer([]),
        Answer([{"key": "related_penalty", "value": "10"}]),
    )
    rules = db.track_rules()
    assert tables(session) == [
        "tracks",
        "track_rules",
        "track_neighbors",
        "track_promotions",
        "track_settings",
    ]
    assert rules.fallback == "Outras" and rules.related == {"Outras": frozenset({"Dados"})}
    assert rules.related_penalty == 10


def test_eligibility_reads_the_groups_and_the_match_settings() -> None:
    db, session = stored(
        Answer([{"id": "women", "position": 10, "label": "Mulheres", "pattern": r"\bmulheres\b"}]),
        Answer([{"key": "placeless_location_pattern", "value": "brasil"}]),
    )
    rules = db.eligibility()
    assert tables(session) == ["affirmative_groups", "match_settings"]
    assert [g.id for g in rules.reserved_for("Dev - vaga para mulheres")] == ["women"]
    assert not rules.names_a_place("Brasil")


def test_the_catalog_and_the_label_rules_read_their_tables() -> None:
    rows = json.loads(CATALOG_ROWS.read_text(encoding="utf-8"))
    db, session = stored(*(Answer(rows[t]) for t in CATALOG_TABLES))
    catalog = db.catalog()
    assert tables(session) == list(CATALOG_TABLES)
    assert catalog.fallback_group == "Misto" and len(catalog.areas) == 8

    db, session = stored()
    assert db.label_rules() == {t: [] for t in LABEL_TABLES}
    assert tables(session) == list(LABEL_TABLES)


# ---------------------------------------------------------------- labels
def test_label_versions_and_the_jobs_to_label() -> None:
    db, session = stored(
        Answer([{"id": 1, "job_labels": {"version": "v1"}}, {"id": 2, "job_labels": None}]),
        Answer([{"id": 2, "titulo": "Data Engineer"}]),
    )
    assert db.label_versions() == {1: "v1", 2: None}
    assert db.jobs_to_label([2, 5]) == [{"id": 2, "titulo": "Data Engineer"}]
    assert session.calls[0]["params"] == {"select": "id,job_labels(version)", "order": "id"}
    assert session.calls[1]["params"]["id"] == "in.(2,5)"
    assert session.calls[1]["params"]["select"].startswith("id,titulo,requisitos,")


def test_save_job_labels_replaces_the_stored_ones() -> None:
    db, session = stored()
    rows = [{"job_id": 2, "version": "v1", "labels": {}}]
    db.save_job_labels(rows)
    (c,) = session.calls
    assert (c["method"], c["url"], c["params"], c["json"]) == (
        "POST",
        f"{REST}/job_labels",
        {"on_conflict": "job_id"},
        rows,
    )
    assert c["headers"] == MERGE


# ---------------------------------------------------------------- profiles
def test_translations_are_read_by_profile_and_language_and_never_replace_a_correction() -> None:
    row = {"perfil_id": "p1", "language": "en", "source": "Dados", "text": "Data"}
    db, session = stored(Answer([row, {**row, "source": "Remoto", "text": "Remote"}]))
    assert db.profile_translations() == {"p1": {"en": {"Dados": "Data", "Remoto": "Remote"}}}
    db.save_profile_translations([])
    db.save_profile_translations([row])
    assert tables(session) == ["profile_translations"] * 2
    assert session.calls[1]["params"] == {"on_conflict": "perfil_id,language,source_hash"}
    assert session.calls[1]["json"] == [row] and session.calls[1]["headers"] == IGNORE


# ---------------------------------------------------------------- jobs
def test_jobs_go_in_batches_and_the_stored_ones_are_ignored() -> None:
    db, session = stored()
    db.insert_jobs([])
    assert session.calls == []
    db.insert_jobs([{"chave_url": f"u{i}"} for i in range(450)])
    assert [len(c["json"]) for c in session.calls] == [200, 200, 50]
    assert [c["json"][0]["chave_url"] for c in session.calls] == ["u0", "u200", "u400"]
    for c in session.calls:
        assert c["method"] == "POST" and c["url"] == f"{REST}/vagas"
        assert c["params"] == {"on_conflict": "perfil_id,chave_url"} and c["headers"] == IGNORE


def test_upsert_job_returns_its_id() -> None:
    db, session = stored(Answer([{"id": 42, "titulo": "x"}], status_code=201))
    assert db.upsert_job({"chave_url": "x"}) == 42
    (c,) = session.calls
    assert c["url"] == f"{REST}/vagas" and c["json"] == {"chave_url": "x"}
    assert c["params"] == {"on_conflict": "perfil_id,chave_url"}
    assert c["headers"] == {"Prefer": "resolution=merge-duplicates,return=representation"}


def test_a_profiles_jobs_and_the_update_of_one() -> None:
    db, session = stored(Answer([{"id": 1}]))
    assert db.profile_jobs("p1", "id,status") == [{"id": 1}]
    db.update_job(7, {"status": "Nova"})
    get, patch = session.calls
    assert get["params"] == {"perfil_id": "eq.p1", "select": "id,status"}
    assert patch["method"] == "PATCH" and patch["params"] == {"id": "eq.7"}
    assert patch["json"] == {"status": "Nova"} and patch["headers"] == MINIMAL


def test_only_new_and_not_matching_jobs_get_old(monkeypatch: pytest.MonkeyPatch) -> None:
    class Clock(datetime):
        @classmethod
        def now(cls, tz: tzinfo | None = None) -> "Clock":
            return cls(2026, 12, 31, 12, 0, tzinfo=tz)

    monkeypatch.setattr(store_module, "datetime", Clock)
    db, session = stored()
    db.archive_old(21, 90)
    archive, delete = session.calls
    assert archive["method"] == "PATCH" and archive["url"] == f"{REST}/vagas"
    assert archive["params"] == {"status": "eq.Nova", "coletada_em": "lt.2026-12-10"}
    assert archive["json"] == {"status": "Arquivada"}
    assert delete["method"] == "DELETE" and delete["url"] == f"{REST}/vagas"
    assert delete["params"] == {"status": "eq.Não aderente", "coletada_em": "lt.2026-10-02"}


# ---------------------------------------------------------------- requests
def test_finish_a_request() -> None:
    db, session = stored()
    db.finish_request(7, job_id=42)
    db.finish_request(8, error="x" * 900)
    done, failed = session.calls
    assert (
        done["method"] == "PATCH"
        and done["url"] == f"{REST}/job_requests"
        and done["params"] == {"id": "eq.7"}
    )
    assert (done["json"]["status"], done["json"]["error"], done["json"]["job_id"]) == ("Processado", "", 42)
    assert datetime.fromisoformat(done["json"]["processed_at"]).tzinfo is not None
    assert failed["json"]["status"] == "Erro" and failed["json"]["job_id"] is None
    assert len(failed["json"]["error"]) == 500


# ---------------------------------------------------------------- career sites
def test_the_base_of_sites_goes_without_author_in_batches() -> None:
    db, session = stored()
    db.sync_sites([{"company": f"E{i}", "url": f"https://x/{i}", "system": "Greenhouse"} for i in range(250)])
    assert [len(c["json"]) for c in session.calls] == [200, 50]
    c = session.calls[0]
    assert c["url"] == f"{REST}/career_sites" and c["params"] == {"on_conflict": "url"}
    assert c["headers"] == MERGE
    assert c["json"][0] == {
        "company": "E0",
        "url": "https://x/0",
        "system": "Greenhouse",
        "built_in": True,
        "created_by": None,
    }


def test_the_status_of_a_site_goes_on_its_row() -> None:
    db, session = stored()
    status = {"last_checked_at": "2026-12-16T00:00:00+00:00", "last_found_count": 3, "last_error": None}
    db.record_site_status([{"url": "https://ok", "extra": 1, **status}])
    (c,) = session.calls
    assert c["method"] == "PATCH" and c["params"] == {"url": "eq.https://ok"} and c["json"] == status


# ---------------------------------------------------------------- the run
def test_record_run() -> None:
    db, session = stored(Answer(status_code=201))
    db.record_run("p1", "2026-12-15T10:00:00+00:00", (3, 2, 1), "## resumo")
    (c,) = session.calls
    assert c["url"] == f"{REST}/robot_runs" and c["headers"] == MINIMAL
    assert datetime.fromisoformat(c["json"].pop("finished_at")).tzinfo is not None
    assert c["json"] == {
        "profile_id": "p1",
        "started_at": "2026-12-15T10:00:00+00:00",
        "new_jobs": 3,
        "ruled_out": 2,
        "failed": 1,
        "summary": "## resumo",
    }


def test_collection_settings_and_source_history() -> None:
    db, session = stored(Answer([{"key": "window_max_days", "value": 7}]), Answer([{"source": "lever"}]))
    assert db.collection_settings() == [{"key": "window_max_days", "value": 7}]
    assert db.source_history(datetime(2026, 12, 1, tzinfo=UTC)) == [{"source": "lever"}]
    assert tables(session) == ["collection_settings", "source_runs"]
    assert session.calls[1]["params"] == {
        "run_started_at": "gte.2026-12-01T00:00:00+00:00",
        "select": "source,run_started_at,found,error,alert",
    }


def test_recent_sightings_leave_the_backlog_out() -> None:
    db, session = stored(Answer([{"chave_url": "a/1", "first_seen_at": "2026-12-16T11:00:00Z"}]))
    seen = db.recent_sightings(datetime(2026, 12, 16, tzinfo=UTC))
    assert seen == {"a/1": datetime(2026, 12, 16, 11, tzinfo=UTC)}
    assert tables(session) == ["job_sightings"]
    assert session.calls[0]["params"]["backlog"] == "is.false"
    assert session.calls[0]["params"]["first_seen_at"] == "gte.2026-12-16T00:00:00+00:00"


def test_sightings_keep_the_existing_rows_and_return_only_the_new_ones() -> None:
    db, session = stored(
        Answer([{"chave_url": "a/1", "backlog": False}]), Answer([{"chave_url": "a/240", "backlog": True}])
    )
    rows = [{"chave_url": f"a/{i}", "source": "ibm", "backlog": False} for i in range(250)]
    assert db.record_sightings(rows) == {"a/1": False, "a/240": True}
    assert [len(c["json"]) for c in session.calls] == [200, 50]
    assert session.calls[0]["params"] == {"on_conflict": "chave_url", "select": "chave_url,backlog"}
    assert session.calls[0]["headers"] == {"Prefer": "resolution=ignore-duplicates,return=representation"}


def test_source_runs_and_sample_checks_skip_empty_lists() -> None:
    db, session = stored()
    db.record_source_runs([])
    db.record_sample_checks([])
    assert session.calls == []
    db.record_source_runs([{"source": "lever"}])
    db.record_sample_checks([{"site_url": "u"}])
    assert [(c["url"], c["json"]) for c in session.calls] == [
        (f"{REST}/source_runs", [{"source": "lever"}]),
        (f"{REST}/sample_checks", [{"site_url": "u"}]),
    ]
    with pytest.raises(requests.HTTPError):
        stored(Answer(status_code=500))[0].record_source_runs([{"source": "lever"}])


# ---------------------------------------------------------------- posts
def test_what_the_posts_ask() -> None:
    day = date(2026, 12, 16)
    db, session = stored(
        Answer([{"daily_drafts_enabled": False}]),
        Answer([{"id": "hook"}]),
        Answer([{"id": 1}]),
        Answer([]),
        Answer([{"id": 7}]),
        Answer([{"topic_key": "airflow"}, {"topic_key": "airflow"}]),
        Answer([{"tip_id": "airflow-pools"}]),
    )
    assert db.post_settings() == {"daily_drafts_enabled": False}
    assert db.post_rules() == [{"id": "hook"}]
    assert db.has_post("p1", day) is True and db.has_post("p1", day) is False
    assert db.recent_matching_jobs("p1", day) == [{"id": 7}]
    assert db.recent_topics("p1", day) == {"airflow"}
    assert db.used_tips("p1") == {"airflow-pools"}
    db.insert_post({"title": "T"})
    assert tables(session) == [
        "post_settings",
        "post_rules",
        "posts",
        "posts",
        "vagas",
        "posts",
        "posts",
        "posts",
    ]
    params = [c.get("params") for c in session.calls]
    assert params[2] == {"perfil_id": "eq.p1", "created_on": "eq.2026-12-16", "select": "id"}
    assert params[4] == {
        "perfil_id": "eq.p1",
        "aderente": "eq.true",
        "coletada_em": "gte.2026-12-16",
        "select": "id,url,atividades,requisitos,competencias_vaga",
    }
    assert params[5] == {"perfil_id": "eq.p1", "created_on": "gte.2026-12-16", "select": "topic_key"}
    assert params[6] == {"perfil_id": "eq.p1", "tip_id": "not.is.null", "select": "tip_id"}
    assert session.calls[7]["json"] == {"title": "T"} and session.calls[7]["headers"] == MINIMAL


def test_the_tables_of_the_carousels() -> None:
    db, session = stored(*(Answer([{"id": i}]) for i in range(7)))
    reads = (
        db.carousel_rules,
        db.doc_sources,
        db.tips,
        db.carousel_templates,
        db.tip_rules,
        db.problem_phrases,
        db.content_focus,
    )
    assert [read() for read in reads] == [[{"id": i}] for i in range(7)]
    assert tables(session) == [
        "carousel_rules",
        "doc_sources",
        "tips",
        "carousel_templates",
        "tip_rules",
        "problem_phrases",
        "content_focus",
    ]
    assert [c["params"]["order"] for c in session.calls] == [
        "position",
        "technology",
        "id",
        "position",
        "position",
        "position",
        "id",
    ]
    assert URL in db.url
