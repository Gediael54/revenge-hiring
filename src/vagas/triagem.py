"""Triagem barata: o Haiku olha várias vagas de uma vez (título, empresa, local e começo da descrição) e
diz quais valem a chamada cara do Sonnet, que escreve currículo e Sobre Mim.

Falha na triagem nunca descarta vaga: na dúvida, tudo segue para o Sonnet.
"""
from __future__ import annotations

import logging

from app.shared.claude import TRIAGE_MODEL, ClaudeError, claude_json
from app.modules.collection.sources.job_ad import JobAd

log = logging.getLogger(__name__)

LOTE = 15
TRECHO = 500  # caracteres da descrição que vão para a triagem

SCHEMA = {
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

SISTEMA = (
    "Você faz a triagem de vagas para um candidato. Seja generoso: na dúvida, a vaga é aderente. Só marque como não "
    "aderente quando ela for claramente de outra área ou ferir uma preferência eliminatória que a própria vaga informa "
    "(modalidade fora das aceitas, salário abaixo do mínimo). Falta de um requisito, senioridade um nível acima ou "
    "abaixo, ou stack parecida NÃO tornam a vaga não aderente. Responda só no JSON pedido, uma entrada por vaga."
)


def _prompt(vagas: list[JobAd], pref: dict) -> str:
    modalidades = ", ".join(pref.get("modalidades") or ["qualquer"])
    linhas = [
        "# O que o candidato procura",
        f"Cargos: {pref.get('cargos', '')}",
        f"Não quer: {pref.get('nao_quero', '')}",
        f"Modalidade aceita: {modalidades}",
        f"Salário mínimo (só se a vaga informar): R$ {pref.get('salario_minimo', 0)}/mês",
        "",
        "# Vagas",
    ]
    for i, v in enumerate(vagas):
        trecho = " ".join(v.description.split())[:TRECHO]
        linhas.append(f"[{i}] {v.title} — {v.company} — {v.location} {v.work_mode} — {trecho}")
    return "\n".join(linhas)


def triar(vagas: list[JobAd], pref: dict) -> dict[int, tuple[bool, str]]:
    """Índice da vaga na lista → (aderente, motivo). Vaga sem resposta conta como aderente."""
    resultado: dict[int, tuple[bool, str]] = {}
    for inicio in range(0, len(vagas), LOTE):
        lote = vagas[inicio : inicio + LOTE]
        try:
            r = claude_json(_prompt(lote, pref), SCHEMA, model=TRIAGE_MODEL, system=SISTEMA, timeout_seconds=300)
        except ClaudeError as e:
            log.warning("triagem falhou num lote de %d; todas seguem para a análise completa: %s", len(lote), e)
            continue
        for item in r.get("vagas", []):
            i = item.get("i")
            if isinstance(i, int) and 0 <= i < len(lote):
                resultado[inicio + i] = (bool(item.get("aderente", True)), str(item.get("motivo", "")))
    return {i: resultado.get(i, (True, "")) for i in range(len(vagas))}
