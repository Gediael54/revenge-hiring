"""The entry point of the day's posts: python -m app.robot.drafts"""

import runpy

import pytest

from app.modules.content.drafting import job
from app.robot import drafts
from app.robot import store as database
from tests.robot_samples import FakeStore


def test_it_runs_with_the_database_and_its_catalog(monkeypatch: pytest.MonkeyPatch) -> None:
    store = FakeStore()
    seen: list[object] = []

    def run(used: object) -> int:
        seen.append(used)
        return 3

    monkeypatch.setattr(database, "RobotStore", lambda: store)
    monkeypatch.setattr(job, "run", run)
    assert drafts.main() == 0 and seen == [store] and store.catalog_reads == 1


@pytest.mark.filterwarnings("ignore:.*found in sys.modules")
def test_as_a_command(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(database, "RobotStore", FakeStore)
    monkeypatch.setattr(job, "run", lambda _store: 0)
    with pytest.raises(SystemExit) as e:
        runpy.run_module("app.robot.drafts", run_name="__main__")
    assert e.value.code == 0
