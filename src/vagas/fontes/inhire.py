"""InHire: cada empresa tem <empresa>.inhire.app; a API pública identifica a empresa pelo cabeçalho X-Tenant."""
from __future__ import annotations

import logging

from ..http import get_json
from ..modelos import PORTAL_DIRETO, Vaga, data_iso, limpar_html

log = logging.getLogger(__name__)

API = "https://api.inhire.app/job-posts/public/pages"
MODALIDADE = {"Remote": "Remoto", "Hybrid": "Híbrido", "OnSite": "Presencial", "On-site": "Presencial"}


def coletar(tenants: list[str]) -> list[Vaga]:
    vagas = []
    for tenant in tenants:
        dados = get_json(API, headers={"X-Tenant": tenant})
        if not dados:
            continue
        empresa = dados.get("tenantName") or tenant
        for j in dados.get("jobsPage") or []:
            if j.get("status") != "published":
                continue
            vagas.append(
                Vaga(
                    fonte=f"InHire ({empresa})",
                    tipo_fonte=PORTAL_DIRETO,
                    titulo=j.get("displayName", ""),
                    empresa=empresa,
                    url=f"https://{tenant}.inhire.app/vagas/{j['jobId']}",
                    localizacao=j.get("location", ""),
                    modalidade=MODALIDADE.get(j.get("workplaceType", ""), j.get("workplaceType", "")),
                    extra={"inhire": (tenant, j["jobId"])},
                )
            )
    log.info("InHire: %d vagas", len(vagas))
    return vagas


def completar(vaga: Vaga) -> None:
    tenant, job_id = vaga.extra["inhire"]
    d = get_json(f"{API}/{job_id}", headers={"X-Tenant": tenant})
    if not d:
        return
    vaga.descricao = limpar_html(d.get("description", ""))
    vaga.publicada_em = data_iso(d.get("lastPublishedAt") or d.get("publishedAt"))
    if d.get("contractType"):
        vaga.extra["contrato"] = ", ".join(d["contractType"])
