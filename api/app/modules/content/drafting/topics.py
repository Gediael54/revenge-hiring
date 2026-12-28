"""Topic of the day for a profile, without AI.

Demand: in how many of the profile's recent matching jobs each skill is asked (column vagas.competencias_vaga,
[{"nome", "tem"}], filled by the engines). Experience: the skills those jobs say the profile has ("tem":
true). The topic is the most asked skill the profile has, not used in the last days; a story of the profile
that uses the skill wins a tie. Same input, same topic.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from app.modules import profiles as prof
from app.modules.rules import plain, skill_key

STATS_SIZE = 5


@dataclass(frozen=True)
class Topic:
    key: str
    label: str
    jobs: int  # jobs asking for it
    total: int  # jobs looked at
    story: dict[str, Any] | None  # the profile's story that uses it ({"empresa", "cargo", "texto"}), if any
    stats: list[dict[str, Any]] = field(default_factory=list)  # top asked skills: [{"label", "share"}]

    @property
    def share(self) -> float:
        return self.jobs / self.total

    @property
    def percent(self) -> int:
        return round(100 * self.share)

    def reasons(self, window_days: int, no_repeat_days: int) -> list[str]:
        """Why this topic, as short chips for the screen."""
        out = [
            f"Pedida em {self.jobs} de {self.total} vagas ({self.percent}%)",
            f"Vagas dos últimos {window_days} dias",
        ]
        out.append(
            f"Você tem história em {self.story['empresa']}"
            if self.story and self.story["empresa"]
            else "Está no seu perfil"
        )
        if no_repeat_days:
            out.append(f"Sem repetir há {no_repeat_days} dias")
        return out

    @property
    def subtitle(self) -> str:
        """The number written on the image."""
        return f"Pedido em {self.percent}% das vagas recentes"


def _word(term: str) -> re.Pattern[str]:
    return re.compile(rf"(?<![a-z0-9]){re.escape(plain(term))}(?![a-z0-9])")


def find_story(structured: dict[str, Any] | None, label: str) -> dict[str, Any] | None:
    """First achievement of the profile whose technologies or text mention the skill."""
    k, pattern = skill_key(label), _word(label)
    for exp in prof.normalize(structured)["experiencias"]:
        for a in exp["conquistas"]:
            tags = {skill_key(t) for t in a["tecnologias"]} if isinstance(a, dict) else set()
            text = prof.achievement_text(a)
            if k in tags or pattern.search(plain(text)):
                return {"empresa": exp["empresa"], "cargo": exp["cargo"], "texto": text}
    return None


def pick_topic(
    jobs: list[dict[str, Any]],
    used: set[str],
    structured: dict[str, Any] | None = None,
    focus: frozenset[str] = frozenset(),
) -> Topic | None:
    """jobs: rows with "competencias_vaga"; used: topic keys of the recent posts; focus: the profile's content
    focus terms (table content_focus): when a candidate is in it, only candidates in it compete. None when
    nothing fits."""
    asked: Counter[str] = Counter()
    has: set[str] = set()
    spellings: dict[str, Counter[str]] = {}
    total = 0
    for job in jobs:
        skills = [
            s
            for s in job.get("competencias_vaga") or []
            if isinstance(s, dict) and str(s.get("nome") or "").strip()
        ]
        if not skills:
            continue
        total += 1
        seen = set()
        for s in skills:
            name = str(s["nome"]).strip()
            k = skill_key(name)
            spellings.setdefault(k, Counter())[name] += 1
            if s.get("tem"):
                has.add(k)
            if k not in seen:
                seen.add(k)
                asked[k] += 1
    if not total:
        return None

    def label(k: str) -> str:
        return min(spellings[k].items(), key=lambda kv: (-kv[1], kv[0]))[0]

    candidates = [k for k in asked if k in has and k not in used]
    if not candidates:
        return None
    in_focus = [k for k in candidates if k in {skill_key(f) for f in focus}]
    candidates = in_focus or candidates
    stories = {k: find_story(structured, label(k)) for k in candidates}
    best = min(candidates, key=lambda k: (-asked[k], stories[k] is None, k))
    top = sorted(asked, key=lambda k: (-asked[k], k))[:STATS_SIZE]
    if best not in top:
        top = [*top[:-1], best]
    stats = [{"label": label(k), "share": round(asked[k] / total, 4)} for k in top]
    return Topic(best, label(best), asked[best], total, stories[best], stats)
