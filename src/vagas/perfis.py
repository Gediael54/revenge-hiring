"""Perfil de busca: quem procura, o que procura e como filtrar."""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from functools import cached_property

from app.modules.profiles import from_text, is_usable, normalize, translate
from app.modules.resumes import base_language
from app.modules.rules import Catalog

from app.modules.collection.job_filter import JobFilter

log = logging.getLogger(__name__)


def palavras_para_regex(palavras: list[str]) -> str:
    """['python', 'back-end'] -> regex que acha cada termo como palavra inteira, sem diferenciar caixa."""
    limpas = [p.strip() for p in palavras if p and p.strip()]
    if not limpas:
        return ""
    return "(" + "|".join(rf"(?<!\w){re.escape(p)}(?!\w)" for p in limpas) + ")"


def profile_label(profile_id: str) -> str:
    """The start of the profile's id: enough to tell profiles apart, and it names nobody."""
    return profile_id[:8]


@dataclass
class Perfil:
    id: str
    nome: str
    texto: str
    preferencias: dict
    filtro: JobFilter
    termos_busca: list[str] = field(default_factory=list)
    max_vagas: int = 30
    structured: dict | None = None  # perfis.perfil_estruturado (web/lib/perfil.ts); None for text-only profiles
    translations: dict[str, dict[str, str]] = field(default_factory=dict)  # {language: {line: its translation}}

    @property
    def label(self) -> str:
        """How run logs and summaries call the profile: the repository is public, so never by the person's name."""
        return profile_label(self.id)

    @cached_property
    def base(self) -> dict | None:
        """The facts the engines write from: the structured profile, or the one read from the profile's text by
        rules. None when neither has enough to write a resume. The match decision keeps reading `structured`."""
        for data in (self.structured, from_text(self.texto or "")):
            if is_usable(data):
                return normalize(data)
        return None

    def base_in(self, language: str) -> dict | None:
        """`base` in that language: as it is when it is written in it, else translated; None while a line of the
        profile has no translation."""
        if self.base is None or base_language(self.base) == language:
            return self.base
        return translate(self.base, self.translations.get(language, {}))

    @classmethod
    def do_banco(cls, linha: dict, cfg_filtro: dict) -> "Perfil":
        f = dict(cfg_filtro)
        # palavras do perfil substituem as listas padrão do config; vazio = usa o padrão
        if linha.get("palavras_incluir"):
            f["incluir"] = palavras_para_regex(linha["palavras_incluir"])
        if linha.get("palavras_excluir"):
            f["excluir"] = palavras_para_regex(linha["palavras_excluir"])
        pref = {
            "cargos": linha.get("cargos", ""),
            "nao_quero": linha.get("nao_quero", ""),
            "modalidades": linha.get("modalidades") or [],
            "salario_minimo": linha.get("salario_minimo", 0),
            "beneficios_desejados": linha.get("beneficios_desejados", ""),
            "cidades_aceitas": linha.get("cidades_aceitas") or [],
            "grupos_afirmativos": linha.get("grupos_afirmativos") or [],
        }
        return cls(
            id=linha["id"],
            nome=linha["nome"],
            texto=linha.get("perfil", ""),
            preferencias=pref,
            filtro=JobFilter(f, pref["modalidades"]),
            termos_busca=list(linha.get("termos_busca") or []),
            max_vagas=int(linha.get("max_vagas_dia", 30)),
            structured=linha.get("perfil_estruturado") or None,
        )

    @classmethod
    def local(cls, texto: str, cfg: dict, structured: dict | None = None) -> "Perfil":
        """Perfil de um arquivo, com as preferências do config (modo --seco)."""
        pref = cfg.get("preferencias", {})
        return cls(
            id="local",
            nome="local",
            texto=texto,
            preferencias=pref,
            filtro=JobFilter(cfg["filtro"], pref.get("modalidades")),
            max_vagas=cfg.get("max_vagas_por_execucao", 60),
            structured=structured,
        )


def juntar_areas(cfg: dict, catalog: Catalog) -> dict:
    """Soma às fontes por palavra-chave os termos de busca das áreas do catálogo listadas em cfg['areas_padrao'].

    Área que o catálogo não tem é ignorada com um aviso; sem `areas_padrao`, devolve o cfg como veio.
    """
    areas = cfg.get("areas_padrao") or []
    for area in areas:
        if area not in catalog.areas:
            log.warning("área desconhecida no catálogo: %s", area)
    return somar_termos(cfg, catalog.search_terms(areas)) if areas else cfg


def juntar_termos(cfg: dict, perfis: list[Perfil]) -> dict:
    """Acrescenta os termos de busca dos perfis às fontes que buscam por palavra-chave."""
    return somar_termos(cfg, [t for p in perfis for t in p.termos_busca])


def somar_termos(cfg: dict, extras: list[str]) -> dict:
    """Cópia do cfg com `extras` no fim das listas de termos das fontes por palavra-chave.

    Não repete termo: "AI engineer" e "ai engineer" contam como o mesmo (fica o primeiro).
    """
    if not extras:
        return cfg

    def somar(lista: list[str]) -> list[str]:
        vistos: dict[str, str] = {}
        for t in [*lista, *extras]:
            vistos.setdefault(t.casefold(), t)
        return list(vistos.values())

    cfg = dict(cfg)
    for fonte in ("linkedin", "gupy", "solides"):
        if fonte in cfg:
            cfg[fonte] = {**cfg[fonte], "termos": somar(cfg[fonte].get("termos", []))}
    cfg["workday_termos"] = somar(cfg.get("workday_termos", []))
    cfg["termos_portais"] = somar(cfg.get("termos_portais", []))
    return cfg
