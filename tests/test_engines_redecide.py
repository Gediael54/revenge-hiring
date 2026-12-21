"""Re-deciding stored jobs (vagas.engines.redecide) and the database calls it uses."""
from falsos import perfil_engines, track_rules
from vagas.engines import MatchSettings
from vagas.engines.redecide import plan

RULES = MatchSettings(tracks=track_rules())


def _row(i, titulo, status, **kw):
    return {"id": i, "titulo": titulo, "empresa": "Acme", "status": status, "requisitos": "Python", **kw}


def test_plan_moves_only_jobs_the_person_has_not_touched():
    p = perfil_engines(cargos="Data Engineer", nao_quero="front-end")
    rows = [
        _row(1, "Data Engineer", "Não aderente", curriculo={"x": 1}),   # back to Nova
        _row(2, "Data Engineer", "Não aderente"),                        # match, but no resume
        _row(3, "React Developer", "Nova"),                              # leaves Nova
        _row(4, "React Developer", "Candidatei"),                        # the person acted: untouched
    ]
    out = plan(p, rows, RULES)
    assert (out.to_match, out.needs_resume, out.to_not_match) == (1, 1, 1)
    changed = dict(out.updates)
    assert changed[1]["status"] == "Nova" and changed[1]["match_rule"] == "match"
    assert changed[2]["status"] == "Não aderente" and changed[2]["aderente"] is True
    assert changed[3]["status"] == "Não aderente" and changed[3]["match_rule"] == "unwanted_track"
    assert 4 not in changed


def test_a_job_already_decided_the_same_way_is_left_alone():
    p = perfil_engines(cargos="Data Engineer", nao_quero="")
    first = plan(p, [_row(1, "Data Engineer", "Nova")], RULES)
    ((_, values),) = first.updates
    same = plan(p, [{**_row(1, "Data Engineer", "Nova"), **values}], RULES)
    assert same.updates == [] and same.unchanged == 1


def test_only_new_leaves_the_jobs_already_ruled_out_as_they_are():
    p = perfil_engines(cargos="Data Engineer", nao_quero="front-end")
    rows = [_row(1, "Data Engineer", "Não aderente", curriculo={"x": 1}), _row(3, "React Developer", "Nova")]
    out = plan(p, rows, RULES, statuses=("Nova", "Candidatei"))  # a status the person set is never re-decided
    assert [job_id for job_id, _ in out.updates] == [3] and out.to_match == 0 and out.to_not_match == 1
