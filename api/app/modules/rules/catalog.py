"""What the engines know about job families, built from the catalog areas the caller loads (today the robot
reads config/nomenclaturas.yaml; the areas become tables in docs/plan.md, step 1).

- vocabulary: every ATS keyword of every area ({key: display}).
- title_area: which area a job title belongs to (longest catalog title contained in it).
- track_scores / track_of: the "frente" (Backend / Engenharia de Dados / Agentes de IA / Misto).
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from .text import Doc, find_terms, key, plain

BACKEND, DATA, AI, MIXED = "Backend", "Engenharia de Dados", "Agentes de IA", "Misto"

# Catalog area -> track shown in the "frente" column (the schema only has these four values).
TRACK_OF_AREA = {
    "backend": BACKEND,
    "plataforma_devops_sre": BACKEND,
    "arquitetura": BACKEND,
    "engenharia_de_dados": DATA,
    "analytics_engineering": DATA,
    "analise_de_dados_bi": DATA,
    "ciencia_de_dados_ml": DATA,
    "ia_agentes_llm": AI,
}

# Neutral (gender-free) labels used in the resume subtitle and in the "Sobre Mim" text.
AREA_LABEL = {
    "backend": ("Desenvolvimento Backend", "Backend Engineering"),
    "plataforma_devops_sre": ("Plataforma, DevOps e SRE", "Platform, DevOps & SRE"),
    "arquitetura": ("Arquitetura de Software", "Software Architecture"),
    "engenharia_de_dados": ("Engenharia de Dados", "Data Engineering"),
    "analytics_engineering": ("Analytics Engineering", "Analytics Engineering"),
    "analise_de_dados_bi": ("Análise de Dados e BI", "Data Analytics & BI"),
    "ciencia_de_dados_ml": ("Ciência de Dados e Machine Learning", "Data Science & Machine Learning"),
    "ia_agentes_llm": ("Engenharia de IA e Agentes", "AI Engineering & Agents"),
}
TRACK_LABEL = {
    BACKEND: AREA_LABEL["backend"],
    DATA: AREA_LABEL["engenharia_de_dados"],
    AI: AREA_LABEL["ia_agentes_llm"],
    MIXED: ("Engenharia de Software e Dados", "Software & Data Engineering"),
}

TITLE_BONUS = 5  # a title match weighs as much as five track-specific keywords
# "Misto" when the second track has at least this many keywords and this share of the first one
MIXED_MIN_KEYWORDS = 3
MIXED_RATIO = 0.6


def normalize_title(title: str) -> str:
    """'Engenheiro(a) de Dados [Sr]' -> 'engenheiro de dados'."""
    t = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", title or "")
    t = re.sub(r"/[ao]\b", " ", t)
    return re.sub(r"[^a-z0-9+#. ]+", " ", plain(t)).strip()


@dataclass
class Catalog:
    areas: Mapping[str, Mapping[str, Any]]
    vocabulary: dict[str, str] = field(default_factory=dict)  # key -> display
    titles: list[tuple[str, str]] = field(default_factory=list)  # (normalized title, area), longest first
    track_keywords: dict[str, dict[str, str]] = field(default_factory=dict)  # track -> {key: display}

    @classmethod
    def build(cls, areas: Mapping[str, Mapping[str, Any]]) -> Catalog:
        c = cls(areas)
        tracks_of_key: dict[str, set[str]] = {}
        for area, data in areas.items():
            track = TRACK_OF_AREA.get(area, MIXED)
            for kw in data.get("palavras_chave") or []:
                k = key(str(kw))
                c.vocabulary.setdefault(k, str(kw))
                tracks_of_key.setdefault(k, set()).add(track)
            for t in data.get("titulos") or []:
                n = normalize_title(str(t))
                if n:
                    c.titles.append((n, area))
        c.titles.sort(key=lambda x: -len(x[0]))
        # only keywords that belong to a single track help tell the tracks apart (Python, SQL, Docker do not)
        for k, tracks in tracks_of_key.items():
            if len(tracks) == 1:
                c.track_keywords.setdefault(next(iter(tracks)), {})[k] = c.vocabulary[k]
        return c

    def title_areas(self, text: str) -> list[str]:
        """Areas whose catalog titles appear in the text, the longest match first, without repeats."""
        n = f" {normalize_title(text)} "
        out: list[str] = []
        for t, area in self.titles:
            if f" {t} " in n and area not in out:
                out.append(area)
        return out

    def title_area(self, title: str) -> str | None:
        areas = self.title_areas(title)
        return areas[0] if areas else None

    def track_scores(self, title: str, text: str) -> Counter[str]:
        doc = Doc(f"{title}\n{text}")
        scores: Counter[str] = Counter(
            {t: len(find_terms(doc, kws)) for t, kws in self.track_keywords.items()}
        )
        area = self.title_area(title)
        if area:
            scores[TRACK_OF_AREA.get(area, MIXED)] += TITLE_BONUS
        return scores

    def track_of(self, title: str, text: str) -> str:
        """Top track; 'Misto' when nothing matches or when a second track is nearly as strong."""
        ranked = [(n, t) for t, n in self.track_scores(title, text).most_common() if t != MIXED]
        if not ranked or ranked[0][0] == 0:
            return MIXED
        runner_up = ranked[1][0] if len(ranked) > 1 else 0
        if runner_up >= MIXED_MIN_KEYWORDS and runner_up >= MIXED_RATIO * ranked[0][0]:
            return MIXED
        return ranked[0][1]

    def label(self, title: str, track: str, language: str) -> str:
        area = self.title_area(title)
        pt, en = AREA_LABEL[area] if area in AREA_LABEL else TRACK_LABEL.get(track, TRACK_LABEL[MIXED])
        return en if language == "en" else pt
