"""job_labels in the database: the robot stores the labels, the job's owner (and nobody else) reads them, the rules
have the same version for both, and a job rewritten by the robot loses its labels while a person's change keeps
them. Runs against the local Supabase or in CI; skipped without its keys."""
from __future__ import annotations

import pytest

from app.modules.jobs import LABEL_TABLES, Labeler
from test_rls import DONO, OUTRO, Cliente, psql, semear  # noqa: F401  (semear: the seeded accounts and jobs)
from test_rls import pytestmark as needs_seed
from test_track_rules import SERVICE, URL
from app.robot.daily_run import refresh_job_labels
from app.robot.store import RobotStore

pytestmark = [needs_seed, pytest.mark.skipif(not SERVICE, reason="needs the robot's key")]

JOB = "exemplo.com/1"  # the first account's


@pytest.fixture
def robot(semear) -> RobotStore:  # noqa: F811
    robot = RobotStore(URL, SERVICE)
    assert refresh_job_labels(robot) >= 3
    return robot


def _stored(user: str) -> dict | None:
    rows = Cliente(user).get("vagas", select="job_labels(version,labels)", chave_url=f"eq.{JOB}").json()
    return rows[0]["job_labels"]


def test_the_owner_reads_labels_of_the_rules_they_see(robot):
    owner = Cliente(DONO)
    seen = Labeler({t: owner.get(t, select="*").json() for t in LABEL_TABLES})
    stored = _stored(DONO)
    assert stored["version"] == seen.version  # else the API would ignore every stored label
    assert stored["labels"]["work_mode"] == "Remoto" and "Airflow" in stored["labels"]["stack"]
    assert refresh_job_labels(robot) == 0  # all current: nothing to store again


def test_nobody_else_reads_and_no_person_writes(robot):
    mine = {r["job_id"] for r in Cliente(DONO).get("job_labels", select="job_id").json()}
    theirs = {r["job_id"] for r in Cliente(OUTRO).get("job_labels", select="job_id").json()}
    assert (len(mine), len(theirs)) == (2, 1) and not mine & theirs
    assert Cliente(None).get("job_labels", select="job_id").status_code in (401, 403)
    assert Cliente(DONO).patch("job_labels", {"version": "neq.x"}, {"version": "x"}).status_code in (401, 403)


def test_labels_go_when_the_robot_rewrites_the_job_and_stay_when_the_person_changes_it(robot):
    assert Cliente(DONO).patch("vagas", {"chave_url": f"eq.{JOB}"}, {"notas": "ligar"}).ok
    assert _stored(DONO)
    psql(f"update public.vagas set requisitos = 'Go' where chave_url = '{JOB}'".encode())
    assert _stored(DONO) is None
