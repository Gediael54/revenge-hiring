"""What the source tests use in place of the network."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from app.modules.collection.sources.job_ad import DIRECT, JobAd


class Response:
    """The part of requests.Response the sources use."""

    def __init__(self, data: object = None, status_code: int = 200, text: str = "") -> None:
        self._data = data
        self.status_code = status_code
        self.text = text

    def json(self) -> Any:  # noqa: ANN401 - what the site answers
        return self._data


def fake_get_json(
    answers: Mapping[str, Any] | Callable[[str, dict[str, Any]], Any], calls: list[Any] | None = None
) -> Callable[..., Any]:
    """get_json that answers ``answers[url]`` (or ``answers(url, options)``) and notes the calls."""

    def _get_json(url: str, **options: object) -> object:
        if calls is not None:
            calls.append((url, options))
        return answers(url, options) if callable(answers) else answers.get(url)

    return _get_json


def fake_fetch(
    answers: Callable[[str, str, dict[str, Any]], Response | None], calls: list[Any] | None = None
) -> Callable[..., Response | None]:
    """fetch that answers ``answers(method, url, options)`` and notes the calls."""

    def _fetch(method: str, url: str, **options: object) -> Response | None:
        if calls is not None:
            calls.append((method, url, options))
        return answers(method, url, options)

    return _fetch


def job_ad(**fields: Any) -> JobAd:  # noqa: ANN401 - any field
    base = {
        "source": "Greenhouse (x)",
        "source_type": DIRECT,
        "title": "Engenheiro de Dados",
        "company": "X",
        "url": "https://x.example/1",
        "location": "Brazil",
    }
    return JobAd(**{**base, **fields})
