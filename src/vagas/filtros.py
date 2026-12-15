from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

from .modelos import Vaga

# Fontes que já trazem só vagas do Brasil; nas demais a localização precisa casar.
FONTES_BRASIL = ("LinkedIn", "Gupy", "Solides", "InHire")


class Filtro:
    def __init__(self, cfg: dict):
        self.incluir = re.compile(cfg["incluir"], re.I)
        self.excluir = re.compile(cfg["excluir"], re.I)
        self.local_ok = re.compile(cfg["localizacao_ok"], re.I)
        self.dias_max = cfg.get("dias_max", 7)

    def titulo_ok(self, v: Vaga) -> bool:
        return bool(self.incluir.search(v.titulo)) and not self.excluir.search(v.titulo)

    def local_aceito(self, v: Vaga) -> bool:
        if v.fonte.startswith(FONTES_BRASIL) or v.extra.get("via_web"):
            return True
        return bool(self.local_ok.search(f"{v.localizacao} {v.modalidade}"))

    def recente(self, v: Vaga) -> bool:
        if not v.publicada_em:
            return True
        data = v.publicada_em if v.publicada_em.tzinfo else v.publicada_em.replace(tzinfo=timezone.utc)
        return datetime.now(timezone.utc) - data <= timedelta(days=self.dias_max)

    def passa(self, v: Vaga) -> bool:
        return self.titulo_ok(v) and self.local_aceito(v) and self.recente(v)
