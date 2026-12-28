"""The call to Claude: the command, the attempts, and what is never logged."""

import json
import os
import subprocess
from typing import Any

import pytest

from app.shared import claude


class Process:
    def __init__(self, stdout: str = "", stderr: str = "") -> None:
        self.stdout, self.stderr = stdout, stderr


def _script(monkeypatch: pytest.MonkeyPatch, *outputs: object) -> list[tuple[list[str], dict[str, Any]]]:
    """A fake subprocess.run: each item is a dict (sent as JSON), a raw process or an exception."""
    calls: list[tuple[list[str], dict[str, Any]]] = []
    queue = list(outputs)

    def run(cmd: list[str], *, cwd: str, **kw: object) -> object:
        assert os.path.isdir(cwd) and os.listdir(cwd) == []  # it runs in an empty folder
        calls.append((cmd, kw))
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        if isinstance(item, Process):
            return item
        return Process(json.dumps(item))

    monkeypatch.setattr(subprocess, "run", run)
    return calls


def _option(cmd: list[str], name: str) -> str:
    return cmd[cmd.index(name) + 1]


def test_claude_json_gives_the_structured_output_and_builds_the_command(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("CLAUDE_BIN", raising=False)
    calls = _script(monkeypatch, {"is_error": False, "structured_output": {"ok": True}})
    schema = {"type": "object", "properties": {"título": {"type": "string"}}}

    assert claude.claude_json("olá", schema) == {"ok": True}

    ((cmd, kw),) = calls
    assert cmd[:2] == ["claude", "-p"]
    assert _option(cmd, "--output-format") == "json"
    assert json.loads(_option(cmd, "--json-schema")) == schema
    assert "título" in _option(cmd, "--json-schema")  # accents are not escaped
    assert _option(cmd, "--model") == claude.DEFAULT_MODEL
    assert "--no-session-persistence" in cmd
    assert "--allowedTools" not in cmd
    # lean: no tool at all (not even Bash or Edit exist), our instructions, no MCP servers and no settings
    assert _option(cmd, "--tools") == ""
    assert _option(cmd, "--system-prompt") == claude.DEFAULT_SYSTEM
    assert "--strict-mcp-config" in cmd and "--disable-slash-commands" in cmd
    assert _option(cmd, "--setting-sources") == ""
    assert kw["input"] == "olá" and kw["timeout"] == 900 and kw["text"] and kw["capture_output"]


def test_claude_json_tools_model_and_binary(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CLAUDE_BIN", "/opt/claude")
    calls = _script(monkeypatch, {"structured_output": {}})
    assert (
        claude.claude_json("p", {}, tools=["WebFetch", "WebSearch"], model="opus", timeout_seconds=10) == {}
    )
    cmd, kw = calls[0]
    assert cmd[0] == "/opt/claude"
    assert _option(cmd, "--allowedTools") == "WebFetch,WebSearch"
    assert _option(cmd, "--model") == "opus"
    assert _option(cmd, "--tools") == "WebFetch,WebSearch"  # only the allowed ones exist in the session
    assert kw["timeout"] == 10


def test_claude_json_an_invalid_output_is_tried_again(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _script(monkeypatch, Process("não é json", "erro feio"), {"structured_output": {"n": 2}})
    assert claude.claude_json("p", {}) == {"n": 2}
    assert len(calls) == 2


def test_claude_json_a_model_error_ends_the_attempts(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _script(
        monkeypatch,
        {"is_error": True, "result": "limite de uso"},
        {"is_error": True, "result": "limite de uso de novo"},
    )
    with pytest.raises(claude.ClaudeError, match="limite de uso de novo"):
        claude.claude_json("p", {})
    assert len(calls) == 2


def test_claude_json_without_structured_output_says_the_subtype(monkeypatch: pytest.MonkeyPatch) -> None:
    _script(monkeypatch, {"is_error": False, "subtype": "error_max_turns"})
    with pytest.raises(claude.ClaudeError, match="error_max_turns"):
        claude.claude_json("p", {}, attempts=1)


def test_claude_json_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    _script(monkeypatch, subprocess.TimeoutExpired("claude", 5), subprocess.TimeoutExpired("claude", 5))
    with pytest.raises(claude.ClaudeError, match=r"tempo esgotado \(5s\)"):
        claude.claude_json("p", {}, timeout_seconds=5)


def test_claude_json_keeps_only_the_end_of_stderr(monkeypatch: pytest.MonkeyPatch) -> None:
    _script(monkeypatch, Process("", "x" * 1000 + "FIM"))
    with pytest.raises(claude.ClaudeError) as e:
        claude.claude_json("p", {}, attempts=1)
    assert len(str(e.value)) == 800 and str(e.value).endswith("FIM")


def test_claude_json_never_logs_the_output_itself(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The output can hold the person's resume, and the run logs are public."""
    _script(
        monkeypatch,
        Process("resume of Ana", ""),
        {"is_error": False, "result": "resume of Ana", "subtype": "success"},
    )
    with pytest.raises(claude.ClaudeError, match="success"):
        claude.claude_json("p", {})
    assert "saída que não é JSON" in caplog.text and "Ana" not in caplog.text


def test_claude_json_adds_up_the_tokens(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(claude, "USAGE", {"calls": 0, "input": 0, "output": 0})
    usage = {
        "input_tokens": 10,
        "cache_creation_input_tokens": 100,
        "cache_read_input_tokens": 1000,
        "output_tokens": 7,
    }
    _script(monkeypatch, {"structured_output": {}, "usage": usage}, {"structured_output": {}})
    claude.claude_json("a", {}, system="só JSON")
    claude.claude_json("b", {})
    assert claude.USAGE == {"calls": 2, "input": 1110, "output": 7}
