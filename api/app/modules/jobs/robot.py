"""Starts the robot on GitHub Actions right after a person adds a job, instead of waiting for the daily run.
Needs ``ROBOT_GITHUB_TOKEN`` (fine-grained, only "Actions: write" on the repository) and ``ROBOT_REPOSITORY``
("owner/repo"); without them it does nothing and the job waits for the next run."""

from __future__ import annotations

import json
import urllib.request
from collections.abc import Callable
from typing import Annotated

from fastapi import Depends

from app.shared.settings import Settings, get_settings

TIMEOUT_SECONDS = 8
STARTED = 204

StartRobot = Callable[[], bool]


def start_robot(settings: Settings) -> bool:
    """True when GitHub accepted the run (only the jobs added by hand)."""
    if settings.robot_github_token is None or settings.robot_repository is None:
        return False
    request = urllib.request.Request(  # fixed https host
        f"https://api.github.com/repos/{settings.robot_repository}/actions/workflows/robo.yml/dispatches",
        data=json.dumps({"ref": "main", "inputs": {"so_pedidos": "true"}}).encode(),
        method="POST",
        headers={
            "Authorization": f"Bearer {settings.robot_github_token.get_secret_value()}",
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310  # same
            return bool(response.status == STARTED)
    except OSError:  # refused (HTTPError), unreachable or too slow
        return False


def get_robot(settings: Annotated[Settings, Depends(get_settings)]) -> StartRobot:
    """FastAPI dependency (tests override it)."""
    return lambda: start_robot(settings)


Robot = Annotated[StartRobot, Depends(get_robot)]
