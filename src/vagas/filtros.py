from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

from app.modules.jobs import work_mode_of

from app.modules.collection.sources.job_ad import JobAd

# how each source writes the work mode -> Remoto / Híbrido / Presencial (one table, in the jobs module)
modalidade_normalizada = work_mode_of


# Fontes que já trazem só vagas do Brasil; nas demais a localização precisa casar.
FONTES_BRASIL = ("LinkedIn", "Gupy", "Solides", "InHire", "Portal ")  # "Portal X" já consulta só o Brasil


class Filtro:
    def __init__(self, cfg: dict, modalidades: list[str] | None = None):
        self.modalidades = set(modalidades or [])
        self.incluir = re.compile(cfg["incluir"], re.I)
        self.excluir = re.compile(cfg["excluir"], re.I)
        self.local_ok = re.compile(cfg["localizacao_ok"], re.I)
        self.dias_max = cfg.get("dias_max", 7)

    def titulo_ok(self, v: JobAd) -> bool:
        return bool(self.incluir.search(v.title)) and not self.excluir.search(v.title)

    def local_aceito(self, v: JobAd) -> bool:
        if v.source.startswith(FONTES_BRASIL) or v.extra.get("via_web"):
            return True
        return bool(self.local_ok.search(f"{v.location} {v.work_mode}"))

    def recente(self, v: JobAd) -> bool:
        if not v.published_at:
            return True
        data = v.published_at if v.published_at.tzinfo else v.published_at.replace(tzinfo=timezone.utc)
        return datetime.now(timezone.utc) - data <= timedelta(days=self.dias_max)

    def modalidade_ok(self, v: JobAd) -> bool:
        """Só descarta quando a fonte informa a modalidade; sem informação, o Claude decide."""
        if not self.modalidades:
            return True
        m = modalidade_normalizada(v.work_mode)
        return not m or m in self.modalidades

    def passa(self, v: JobAd) -> bool:
        """Title, place and work mode; how recent the job is is checked by the caller (collection window)."""
        return self.titulo_ok(v) and self.local_aceito(v) and self.modalidade_ok(v)
