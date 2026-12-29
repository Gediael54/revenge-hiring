"""Solides Vagas: the search vagas.solides.com.br/vagas/<term> carries the list inside the payload of Next.js
(self.__next_f.push), in {"totalPages":..,"data":[...]}."""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Mapping
from typing import Any

from .http import fetch
from .job_ad import PLATFORM, JobAd, iso_date

log = logging.getLogger(__name__)

SEARCH = "https://vagas.solides.com.br/vagas/{term}?page={page}"
WORK_MODES = {"remoto": "Remoto", "hibrido": "Híbrido", "híbrido": "Híbrido", "presencial": "Presencial"}


def _names(items: list[Any] | None) -> str:
    return ", ".join(i["name"] for i in items or [] if isinstance(i, dict) and i.get("name"))


def _job(j: Mapping[str, Any]) -> JobAd:
    place = ((j.get("city") or {}).get("name", ""), (j.get("state") or {}).get("code", ""))
    mode = j.get("jobType") or ""
    extra = {
        "beneficios": _names(j.get("benefits")),
        "senioridade": _names(j.get("seniority")),
        "contrato": _names(j.get("recruitmentContractType")),
        "skills": _names(j.get("hardSkills")),
    }
    return JobAd(
        source="Solides",
        source_type=PLATFORM,
        title=(j.get("title") or "").strip(),
        company=j.get("companyName", ""),
        url=f"https://vagas.solides.com.br/vaga/{j['id']}",
        location=", ".join(p for p in place if p) or "Brasil",
        work_mode="Remoto" if j.get("homeOffice") else WORK_MODES.get(mode.lower(), mode),
        published_at=iso_date(j.get("createdAt")),
        extra={k: v for k, v in extra.items() if v},
    )


def read_page(html: str) -> list[JobAd]:
    pieces = re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)', html, re.S)
    text = "".join(json.loads(f'"{p}"') for p in pieces)
    start = text.find('{"totalPages"')
    if start < 0:
        return []
    data, _ = json.JSONDecoder().raw_decode(text, start)
    return [_job(j) for j in data.get("data", [])]


def collect(cfg: Mapping[str, Any]) -> list[JobAd]:
    seen: dict[str, JobAd] = {}
    for term in cfg.get("termos", []):
        slug = re.sub(r"[^a-z0-9]+", "-", term.lower()).strip("-")
        for page in range(1, cfg.get("paginas_por_termo", 2) + 1):
            r = fetch("GET", SEARCH.format(term=slug, page=page))
            found = read_page(r.text) if r is not None else []
            if not found:
                break
            for job in found:
                seen.setdefault(job.url, job)
    log.info("Solides: %d jobs", len(seen))
    return list(seen.values())
