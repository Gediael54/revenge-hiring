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
MODELO_TRIAGEM = os.environ.get("CLAUDE_MODEL_TRIAGEM", "haiku")

SISTEMA_PADRAO = (
    "Você é um assistente de recrutamento que trabalha para um candidato. Responda somente no formato JSON pedido, "
    "em português do Brasil salvo instrução contrária, sem inventar fatos."
)

# Uso acumulado da execução (para o resumo do dia): chamadas e tokens de entrada/saída.
USO = {"chamadas": 0, "entrada": 0, "saida": 0}


class ErroLLM(RuntimeError):
    pass


def claude_json(
    prompt: str,
    schema: dict,
    *,
    ferramentas: list[str] | None = None,
    modelo: str | None = None,
    sistema: str = SISTEMA_PADRAO,
    tempo_max: int = 900,
    tentativas: int = 2,
) -> dict:
    # Modo enxuto: instruções próprias no lugar das do Claude Code, só as ferramentas necessárias, sem MCPs,
    # sem configurações da máquina e sem skills. Cai de dezenas de milhares para ~1 mil tokens por chamada.
    cmd = [
        os.environ.get("CLAUDE_BIN", "claude"),
        "-p",
        "--output-format", "json",
        "--json-schema", json.dumps(schema, ensure_ascii=False),
        "--model", modelo or MODELO_PADRAO,
        "--no-session-persistence",
        "--system-prompt", sistema,
        "--tools", ",".join(ferramentas or []),
        "--strict-mcp-config",
        "--setting-sources", "",
        "--disable-slash-commands",
    ]
    if ferramentas:
        cmd += ["--allowedTools", ",".join(ferramentas)]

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
            # never the output itself: it can hold the person's resume, and run logs are public
            ultimo_erro = proc.stderr[-800:] or "saída que não é JSON"
            log.warning("saída inválida do claude (tentativa %d): %s", n + 1, ultimo_erro)
            continue
        if saida.get("is_error") or saida.get("structured_output") is None:
            ultimo_erro = str((saida.get("is_error") and saida.get("result")) or saida.get("subtype"))[:800]
            log.warning("claude falhou (tentativa %d): %s", n + 1, ultimo_erro)
            continue
        uso = saida.get("usage") or {}
        USO["chamadas"] += 1
        USO["entrada"] += sum(int(uso.get(k) or 0) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
        USO["saida"] += int(uso.get("output_tokens") or 0)
        return saida["structured_output"]
    raise ErroLLM(ultimo_erro)
