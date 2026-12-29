"""The cheap triage: the small model looks at many jobs at once (title, company, place and the start of the
description) and says which deserve the expensive call, the one that writes the resume and the "about me".

A failure never rules a job out: when in doubt, everything goes on."""

from __future__ import annotations

import logging
from collections.abc import Mapping, Sequence
from typing import Any

from app.modules.collection import JobAd
from app.shared.claude import TRIAGE_MODEL, ClaudeError, claude_json

log = logging.getLogger(__name__)

BATCH = 15
EXCERPT = 500  # characters of the description the triage reads

SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "vagas": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "i": {"type": "integer"},
                    "aderente": {"type": "boolean"},
                    "motivo": {"type": "string", "description": "uma frase curta"},
                },
                "required": ["i", "aderente", "motivo"],
            },
        }
    },
    "required": ["vagas"],
}

SYSTEM = (
    "Você faz a triagem de vagas para um candidato. Seja generoso: na dúvida, a vaga é aderente. Só marque "
    "como não aderente quando ela for claramente de outra área ou ferir uma preferência eliminatória que a "
    "própria vaga informa (modalidade fora das aceitas, salário abaixo do mínimo). Falta de um requisito, "
    "senioridade um nível acima ou abaixo, ou stack parecida NÃO tornam a vaga não aderente. Responda só no "
    "JSON pedido, uma entrada por vaga."
)


def _prompt(jobs: Sequence[JobAd], pref: Mapping[str, Any]) -> str:
    work_modes = ", ".join(pref.get("modalidades") or ["qualquer"])
    lines = [
        "# O que o candidato procura",
        f"Cargos: {pref.get('cargos', '')}",
        f"Não quer: {pref.get('nao_quero', '')}",
        f"Modalidade aceita: {work_modes}",
        f"Salário mínimo (só se a vaga informar): R$ {pref.get('salario_minimo', 0)}/mês",
        "",
        "# Vagas",
    ]
    for i, v in enumerate(jobs):
        excerpt = " ".join(v.description.split())[:EXCERPT]
        lines.append(f"[{i}] {v.title} — {v.company} — {v.location} {v.work_mode} — {excerpt}")
    return "\n".join(lines)


def triage_jobs(jobs: Sequence[JobAd], pref: Mapping[str, Any]) -> dict[int, tuple[bool, str]]:
    """{index of the job in the list: (matches, reason)}. A job without an answer counts as a match."""
    result: dict[int, tuple[bool, str]] = {}
    for start in range(0, len(jobs), BATCH):
        batch = jobs[start : start + BATCH]
        try:
            answer = claude_json(
                _prompt(batch, pref), SCHEMA, model=TRIAGE_MODEL, system=SYSTEM, timeout_seconds=300
            )
        except ClaudeError as e:
            log.warning("the triage failed for a batch of %d; all of them go on: %s", len(batch), e)
            continue
        for item in answer.get("vagas", []):
            i = item.get("i")
            if isinstance(i, int) and 0 <= i < len(batch):
                result[start + i] = (bool(item.get("aderente", True)), str(item.get("motivo", "")))
    return {i: result.get(i, (True, "")) for i in range(len(jobs))}
