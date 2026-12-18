"""Structured profile (perfis.perfil_estruturado): normalization, skill terms and years of experience.

The shape mirrors web/lib/perfil.ts (PerfilEstruturado). Keys stay in Portuguese because they are the stored
data.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from datetime import date
from typing import Any

from app.modules.rules import Catalog, Doc, find_terms, key, plain, skill_key, strip_version, vocabulary

# the stored JSON of a structured profile (keys in Portuguese: they are the data)
ProfileData = dict[str, Any]

MAX_ATOM_WORDS = 4  # a longer piece of a skill item is a sentence, not a term
MONTHS = 12

PLACEHOLDER = re.compile(r"\[[^\]]*PREENCHER[^\]]*\]", re.I)


def clean(value: object) -> str:
    """Single-line string; '' for non-strings and for anything marked [PREENCHER] (never half a fact)."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        value = str(value)
    if not isinstance(value, str) or PLACEHOLDER.search(value):
        return ""
    return re.sub(r"\s+", " ", value).strip()


def _obj(v: object) -> dict[str, Any]:
    return v if isinstance(v, dict) else {}


def _arr(v: object) -> list[Any]:
    return v if isinstance(v, list) else []


def normalize(data: object) -> ProfileData:
    """Full shape with clean strings everywhere (accepts any JSON, like normalizar() in perfil.ts)."""
    d = _obj(data)
    summary = d.get("resumo")
    c = _obj(d.get("contatos"))
    return {
        "contatos": {
            k: clean(c.get(k))
            for k in ("nome", "email", "telefone", "cidade", "linkedin", "github", "portfolio")
        },
        "resumo": PLACEHOLDER.sub("", summary if isinstance(summary, str) else "").strip(),
        "skills": [
            {"categoria": clean(_obj(s).get("categoria")), "itens": clean(_obj(s).get("itens"))}
            for s in _arr(d.get("skills"))
        ],
        "experiencias": [
            {
                "empresa": clean(_obj(e).get("empresa")),
                "cargo": clean(_obj(e).get("cargo")),
                "periodo": clean(_obj(e).get("periodo")),
                "local": clean(_obj(e).get("local")),
                "conquistas": [x for x in map(normalize_achievement, _arr(_obj(e).get("conquistas"))) if x],
            }
            for e in _arr(d.get("experiencias"))
        ],
        "formacao": [
            {k: clean(_obj(f).get(k)) for k in ("curso", "instituicao", "periodo", "status")}
            for f in _arr(d.get("formacao"))
        ],
        "certificacoes": [x for x in map(clean, _arr(d.get("certificacoes"))) if x],
        "idiomas": [
            {"idioma": clean(_obj(i).get("idioma")), "nivel": clean(_obj(i).get("nivel"))}
            for i in _arr(d.get("idiomas"))
        ],
        "projetos": [
            {k: clean(_obj(p).get(k)) for k in ("nome", "descricao", "link")} for p in _arr(d.get("projetos"))
        ],
        "preferencias_texto": d.get("preferencias_texto")
        if isinstance(d.get("preferencias_texto"), str)
        else "",
    }


# Achievement as a story (what the site's editor stores); the earlier {x, y, z} keys are accepted as aliases.
STORY_KEYS = ("contexto", "acao", "resultado", "metrica")
_STORY_ALIASES = {"x": "resultado", "y": "metrica", "z": "acao"}


def normalize_achievement(a: object) -> str | dict[str, Any] | None:
    """A plain string stays a (clean) string; a dict becomes the story
    {"contexto", "acao", "resultado", "metrica", "tecnologias"}. Returns '' / None for empty or unfinished
    ones."""
    if not isinstance(a, dict):
        return clean(a)
    story: dict[str, Any] = {k: clean(a.get(k)) for k in STORY_KEYS}
    for alias, field in _STORY_ALIASES.items():
        if not story[field]:
            story[field] = clean(a.get(alias))
    story["tecnologias"] = list(dict.fromkeys(t for t in map(clean, _arr(a.get("tecnologias"))) if t))
    return story if (story["resultado"] or story["acao"]) else None


def achievement_text(a: str | Mapping[str, Any]) -> str:
    """Everything an achievement says, for term lookups and ranking (story fields and tags included)."""
    if isinstance(a, Mapping):
        return " ".join(
            x
            for x in (a["contexto"], a["acao"], a["resultado"], a["metrica"], ", ".join(a["tecnologias"]))
            if x
        )
    return a


def is_usable(data: object) -> bool:
    """Enough content to build a resume: a summary, skills or experiences."""
    if not isinstance(data, dict):
        return False
    p = normalize(data)
    return bool(
        p["resumo"]
        or any(s["itens"] for s in p["skills"])
        or any(e["cargo"] or e["conquistas"] for e in p["experiencias"])
    )


def split_items(items: str) -> list[str]:
    """'Python (Pandas, Polars), dbt; Airflow' -> ['Python (Pandas, Polars)', 'dbt', 'Airflow'] (commas inside
    parentheses do not split)."""
    out, depth, current = [], 0, ""
    for ch in items or "":
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth = max(0, depth - 1)
        if ch in ",;|" and depth == 0:
            out.append(current)
            current = ""
        else:
            current += ch
    out.append(current)
    return [x.strip(" .") for x in out if x.strip(" .")]


def atoms(item: str) -> list[str]:
    """Terms inside one skill item: 'Python (Pandas, Polars)' -> ['Python', 'Pandas', 'Polars']."""
    head = re.sub(r"\(.*?\)", " ", item)
    inner = re.findall(r"\((.*?)\)", item)
    parts = [head, *[p for i in inner for p in re.split(r"[,;/]", i)]]
    # "Agentes de IA: criação de MCP" -> the label before ":" is a category, not a term
    parts = [p.split(":", 1)[-1] for p in parts]
    return [p.strip(" .") for p in parts if p.strip(" .") and len(p.split()) <= MAX_ATOM_WORDS]


def text_of(p: ProfileData) -> str:
    """Everything in the profile as one text, for term lookups."""
    parts = [p["resumo"], p["preferencias_texto"]]
    parts += [f"{s['categoria']}: {s['itens']}" for s in p["skills"]]
    for e in p["experiencias"]:
        parts += [e["cargo"], *map(achievement_text, e["conquistas"])]
    parts += [f"{x['nome']}: {x['descricao']}" for x in p["projetos"]]
    parts += p["certificacoes"]
    return "\n".join(parts)


def terms(p: ProfileData | None, catalog: Catalog, fallback_text: str = "") -> dict[str, str]:
    """Skill terms of the profile ({key: display}): its own skill items plus every catalog keyword it
    mentions.

    Without a structured profile, only catalog keywords found in the free text count.
    """
    out: dict[str, str] = {}
    if p:
        for s in p["skills"]:
            for item in split_items(s["itens"]):
                for atom in atoms(item):
                    out.setdefault(key(atom), atom)
        for e in p["experiencias"]:
            for a in e["conquistas"]:
                for tag in a["tecnologias"] if isinstance(a, dict) else []:
                    out.setdefault(key(tag), tag)
        text = text_of(p)
    else:
        text = fallback_text
    doc = Doc(text)
    for k in find_terms(doc, catalog.keywords):
        out.setdefault(k, catalog.keywords[k])
    return out


# ------------------------------------------------------------------ job skills the profile has
def evidence_text(p: ProfileData) -> str:
    """Where a skill counts as known: skills, achievements (with their tags), projects and certifications."""
    parts = [f"{s['categoria']}: {s['itens']}" for s in p["skills"]]
    parts += [achievement_text(a) for e in p["experiencias"] for a in e["conquistas"]]
    parts += [f"{x['nome']}: {x['descricao']}" for x in p["projetos"]]
    parts += p["certificacoes"]
    return "\n".join(parts)


def has_skill(doc: Doc, skill: str) -> bool:
    """The profile mentions the skill, a synonym, the same skill without the version, or a skill that
    implies it."""
    k = skill_key(skill)
    if doc.has(k, strip_version(skill)) or doc.has(key(skill), skill):
        return True
    return any(doc.has(p) for p, implied in vocabulary().implies.items() if k in implied)


def match_skills(job_skills: list[str], profile: str | Mapping[str, Any]) -> tuple[list[str], list[str]]:
    """(have, missing), both in the job's order and wording. `profile` is the structured dict or, for
    text-only profiles, the free text."""
    text = profile if isinstance(profile, str) else evidence_text(normalize(profile))
    doc = Doc(text)
    have = [s for s in job_skills if has_skill(doc, s)]
    return have, [s for s in job_skills if s not in have]


# ------------------------------------------------------------------ periods and years of experience
_MONTHS = {
    "jan": 1,
    "fev": 2,
    "feb": 2,
    "mar": 3,
    "abr": 4,
    "apr": 4,
    "mai": 5,
    "may": 5,
    "jun": 6,
    "jul": 7,
    "ago": 8,
    "aug": 8,
    "set": 9,
    "sep": 9,
    "out": 10,
    "oct": 10,
    "nov": 11,
    "dez": 12,
    "dec": 12,
}
_DATE = re.compile(r"(?:(\d{1,2})\s*/\s*|([a-z]{3})[a-z]*\.?\s*(?:/|de)?\s*)?((?:19|20)\d{2})")
_ONGOING = re.compile(r"atual|presente|hoje|o momento|current|present|now|ongoing")


def period_months(period: str, today: date) -> tuple[int, int] | None:
    """'03/2021 - atual' -> (start, end) as month counts (year*12 + month); None without a year."""
    text = plain(period)
    found = []
    for m in _DATE.finditer(text):
        month = int(m.group(1)) if m.group(1) else _MONTHS.get(m.group(2) or "", 1)
        found.append(int(m.group(3)) * MONTHS + (month if 1 <= month <= MONTHS else 1))
    if not found:
        return None
    start = found[0]
    if len(found) > 1:
        end = found[1]
    elif _ONGOING.search(text):
        end = today.year * MONTHS + today.month
    else:
        end = start
    return (start, end) if end >= start else (end, start)


def years_of_experience(experiences: list[dict[str, Any]], today: date | None = None) -> int | None:
    """Whole years covered by the experience periods, overlaps counted once; None below one year."""
    today = today or date.today()
    spans = sorted(s for e in experiences if (s := period_months(e.get("periodo", ""), today)))
    total, current = 0, None
    for start, end in spans:
        if current and start <= current[1]:
            current = (current[0], max(current[1], end))
        else:
            if current:
                total += current[1] - current[0]
            current = (start, end)
    if current:
        total += current[1] - current[0]
    years = total // MONTHS
    return years if years >= 1 else None


def most_recent(experiences: list[dict[str, Any]], today: date | None = None) -> dict[str, Any] | None:
    """Experience with the latest end date (ongoing = today); the first listed wins ties and undated lists."""
    today = today or date.today()
    best: dict[str, Any] | None = None
    best_end = -1
    for e in experiences:
        if not (e["cargo"] or e["empresa"]):
            continue
        span = period_months(e["periodo"], today)
        end = span[1] if span else -1
        if best is None or end > best_end:
            best, best_end = e, end
    return best
