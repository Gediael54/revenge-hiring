"""Chamada ao Claude Code em modo não interativo (`claude -p`), usando a assinatura.

No GitHub Actions a autenticação vem de CLAUDE_CODE_OAUTH_TOKEN (gerado com `claude setup-token`).
A saída estruturada vem em `structured_output`, validada contra o JSON Schema passado.
"""
from __future__ import annotations

import json
import logging
import os
import subprocess
import tempfile

log = logging.getLogger(__name__)

MODELO_PADRAO = os.environ.get("CLAUDE_MODEL", "sonnet")


class ErroLLM(RuntimeError):
    pass


def claude_json(
    prompt: str,
    schema: dict,
    *,
    ferramentas: list[str] | None = None,
    modelo: str | None = None,
    tempo_max: int = 900,
    tentativas: int = 2,
) -> dict:
    cmd = [
        os.environ.get("CLAUDE_BIN", "claude"),
        "-p",
        "--output-format", "json",
        "--json-schema", json.dumps(schema, ensure_ascii=False),
        "--model", modelo or MODELO_PADRAO,
        "--no-session-persistence",
    ]
    if ferramentas:
        cmd += ["--allowedTools", ",".join(ferramentas)]
    # Nunca deixa o modelo mexer em arquivos ou rodar comandos.
    cmd += ["--disallowedTools", "Bash,Edit,Write,NotebookEdit"]

    ultimo_erro = ""
    for n in range(tentativas):
        with tempfile.TemporaryDirectory() as pasta_vazia:
            try:
                proc = subprocess.run(
                    cmd, input=prompt, capture_output=True, text=True, timeout=tempo_max, cwd=pasta_vazia
                )
            except subprocess.TimeoutExpired:
                ultimo_erro = f"tempo esgotado ({tempo_max}s)"
                continue
        try:
            saida = json.loads(proc.stdout)
        except json.JSONDecodeError:
            ultimo_erro = (proc.stderr or proc.stdout)[-800:]
            log.warning("saída inválida do claude (tentativa %d): %s", n + 1, ultimo_erro)
            continue
        if saida.get("is_error") or saida.get("structured_output") is None:
            ultimo_erro = str(saida.get("result") or saida.get("subtype"))[:800]
            log.warning("claude falhou (tentativa %d): %s", n + 1, ultimo_erro)
            continue
        return saida["structured_output"]
    raise ErroLLM(ultimo_erro)
