"""Claude Code called without interaction (``claude -p``), on the subscription. Only the robot calls it: the
deployed API has no ``claude`` binary.

In GitHub Actions the authentication comes from CLAUDE_CODE_OAUTH_TOKEN (made with ``claude setup-token``).
The answer comes in ``structured_output``, validated against the JSON Schema given."""

from __future__ import annotations

import json
import logging
import os
import subprocess
import tempfile
from collections.abc import Mapping, Sequence
from typing import Any

log = logging.getLogger(__name__)

DEFAULT_MODEL = os.environ.get("CLAUDE_MODEL", "sonnet")
TRIAGE_MODEL = os.environ.get("CLAUDE_MODEL_TRIAGEM", "haiku")

DEFAULT_SYSTEM = (
    "Você é um assistente de recrutamento que trabalha para um candidato. Responda somente no formato JSON "
    "pedido, em português do Brasil salvo instrução contrária, sem inventar fatos."
)
INPUT_TOKENS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")

# what this run used so far (for the day's summary): calls, and tokens in and out
USAGE = {"calls": 0, "input": 0, "output": 0}


class ClaudeError(RuntimeError):
    """Claude did not give a usable answer."""


def _command(schema: Mapping[str, Any], tools: Sequence[str], model: str, system: str) -> list[str]:
    """The lean mode: our own instructions instead of Claude Code's, only the tools needed, no MCP servers, no
    settings of the machine and no skills. From tens of thousands of tokens a call to about a thousand."""
    command = [
        os.environ.get("CLAUDE_BIN", "claude"),
        "-p",
        *("--output-format", "json"),
        *("--json-schema", json.dumps(schema, ensure_ascii=False)),
        *("--model", model),
        "--no-session-persistence",
        *("--system-prompt", system),
        *("--tools", ",".join(tools)),
        "--strict-mcp-config",
        *("--setting-sources", ""),
        "--disable-slash-commands",
    ]
    return [*command, "--allowedTools", ",".join(tools)] if tools else command


def _read(stdout: str, stderr: str) -> dict[str, Any]:
    """The answer; ClaudeError says why there is none."""
    try:
        output = json.loads(stdout)
    except json.JSONDecodeError:
        # never the output itself: it can hold the person's resume, and run logs are public
        raise ClaudeError(stderr[-800:] or "saída que não é JSON") from None
    if output.get("is_error") or output.get("structured_output") is None:
        reason = (output.get("is_error") and output.get("result")) or output.get("subtype")
        raise ClaudeError(str(reason)[:800])
    usage = output.get("usage") or {}
    USAGE["calls"] += 1
    USAGE["input"] += sum(int(usage.get(k) or 0) for k in INPUT_TOKENS)
    USAGE["output"] += int(usage.get("output_tokens") or 0)
    answer: dict[str, Any] = output["structured_output"]
    return answer


def claude_json(  # noqa: PLR0913 - the options of one call
    prompt: str,
    schema: Mapping[str, Any],
    *,
    tools: Sequence[str] | None = None,
    model: str | None = None,
    system: str = DEFAULT_SYSTEM,
    timeout_seconds: int = 900,
    attempts: int = 2,
) -> dict[str, Any]:
    """Claude's answer to ``prompt`` in the format of ``schema``."""
    command = _command(schema, tools or [], model or DEFAULT_MODEL, system)
    error = ClaudeError("")
    for n in range(attempts):
        try:
            with tempfile.TemporaryDirectory() as empty:
                process = subprocess.run(  # noqa: S603 - our own command; the prompt goes through stdin
                    command,
                    input=prompt,
                    capture_output=True,
                    text=True,
                    timeout=timeout_seconds,
                    cwd=empty,
                    check=False,
                )
            return _read(process.stdout, process.stderr)
        except subprocess.TimeoutExpired:
            error = ClaudeError(f"tempo esgotado ({timeout_seconds}s)")
        except ClaudeError as failure:
            error = failure
        log.warning("claude failed (attempt %d): %s", n + 1, error)
    raise error
