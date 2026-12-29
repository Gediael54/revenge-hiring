"""What a run tells: the summary of each profile (screen, GitHub and the table robot_runs), in Portuguese."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable

from app.shared.claude import USAGE

from .processing import Result


def _counts(values: Iterable[str], shape: str) -> str:
    return ", ".join(shape.format(k, n) for k, n in Counter(values).most_common())


def profile_summary(r: Result, day: str) -> str:
    title = f"## {r.profile.label} — {day}"
    if not r.accepted:
        return (
            f"{title}\n\nNenhuma vaga nova aderente ({len(r.ruled_out)} descartadas, {r.failed} com erro).\n"
        )
    lines = [
        f"{title}: {len(r.accepted)} vagas novas",
        "",
        "**Por tipo de fonte:** " + _counts((e.job.source_type for e in r.accepted), "{}: {}"),
        "",
        "**Por fonte:** " + _counts((e.job.source for e in r.accepted), "{} ({})"),
        "",
        "**Por frente:** " + _counts((e.data["frente"] for e in r.accepted), "{}: {}"),
        "",
        "| Empresa | Vaga | Senioridade | Frente | Salário | Plano de saúde | Contrato | Origem |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for e in r.accepted:
        d = e.data
        lines.append(
            f"| {d['empresa']} | [{d['titulo']}]({e.job.url}) | {d['senioridade']} | {d['frente']} "
            f"| {d['salario']} | {d['plano_saude']} | {d['contrato']} | {e.job.source} |"
        )
    lines += [
        "",
        f"_{len(r.ruled_out)} vagas lidas pelo Claude e descartadas por não serem aderentes; "
        f"{r.failed} com erro._",
    ]
    return "\n".join(lines) + "\n"


def usage_summary() -> str:
    return (
        f"\n_Claude nesta execução: {USAGE['calls']} chamadas, {USAGE['input']:,} tokens de entrada e "
        f"{USAGE['output']:,} de saída._\n"
    ).replace(",", ".")
