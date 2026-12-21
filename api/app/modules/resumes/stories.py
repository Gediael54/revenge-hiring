"""The resume for one job, assembled from the stories of "Minha base" with the job's words. Deterministic, no
AI: the same base and job always give the same resume.

A faithful port of web/lib/resumeFromStories.ts (docs/plan.md, step 8), checked against it by
tests/fixtures/resume_from_stories_parity.json. The output is the ``Curriculo`` shape the robot writes into
vagas.curriculo (Portuguese keys: it is stored data), so the site keeps one resume path: saved as
vagas.curriculo_editado, edited in EditorCurriculo, printed by CurriculoPdf.

- Bullets: each story in Google XYZ form (result and number, then how, with the job's technologies as tags),
  the ones naming more of the job's technologies first, at most MAX_BULLETS per experience. A plain line keeps
  its text. A technology written another way in the story ("Airflow") takes the job's wording.
- Skills: the profile's groups, the job's technologies first in each group, the groups with more of them
  first.
- Nothing is invented: a technology the base does not have never appears."""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from app.modules.profiles import JS_B, canonical, profile_terms, technologies_in, term_key
from app.modules.rules import TechDictionary

MAX_BULLETS = 5
MAX_SKILL_GROUPS = 4
MAX_SKILLS_PER_GROUP = 8
MAX_PROJECTS = 4
MAX_TAGS = 3
SUMMARY_CHARS = 450
SUBTITLE_TERMS = 3
SUMMARY_TERMS = 5
PROJECT_NAME_CHARS = 40

WORDS = {
    "pt": {"with": "com", "using": "usando", "and": " e ", "tail": "Experiência prática com"},
    "en": {"with": "with", "using": "using", "and": " and ", "tail": "Hands-on experience with"},
}


def join_list(items: Sequence[str], lang: str = "pt") -> str:
    """['a', 'b', 'c'] -> 'a, b e c'."""
    if len(items) <= 1:
        return "".join(items)
    return f"{', '.join(items[:-1])}{WORDS[lang]['and']}{items[-1]}"


def cut(text: str, limit: int) -> str:
    """Cut at a word so the text has at most ``limit`` characters."""
    t = re.sub(r"\s+", " ", text.strip())
    if len(t) <= limit:
        return t
    return re.sub(r"[\s,;:.]+\Z", "", re.sub(r"\s+\S*\Z", "", t[: limit - 1])) + "…"


def _no_stop(t: str) -> str:
    return re.sub(r"[.;]+\Z", "", t.strip())


@dataclass
class JobWords:
    """What the composer needs about the job: its technologies, in its wording and order, by key."""

    by_key: dict[str, str]
    terms: TechDictionary
    key_of: Callable[[str], str]


def job_words(base: dict[str, Any], job: Mapping[str, Any], dictionary: TechDictionary) -> JobWords:
    terms = profile_terms(base, dictionary)

    def key_of(name: str) -> str:
        return term_key(canonical(name, dictionary))

    # one name per technology (technologies_in already keeps one), in the job's order
    named = technologies_in(f"{job['titulo']}\n{job['requisitos']}\n{job.get('atividades') or ''}", terms)
    by_key: dict[str, str] = {}
    for w in named:
        by_key[key_of(w)] = w
    return JobWords(by_key, terms, key_of)


def in_job_words(text: str, jw: JobWords) -> str:
    """Swaps a technology written another way for the job's wording; never adds words."""
    out = text
    for name in technologies_in(text, jw.terms):
        wanted = jw.by_key.get(jw.key_of(name))
        if wanted and wanted != name:
            out = out.replace(name, wanted, 1)
    return out


def _relevance(text: str, jw: JobWords) -> float:
    """How many of the job's technologies the text names; a number breaks ties."""
    named = {jw.key_of(t) for t in technologies_in(text, jw.terms)}
    return sum(1 for k in named if k in jw.by_key) + (0.1 if re.search(r"[0-9]", text) else 0)


def _story_text(c: str | Mapping[str, Any]) -> str:
    if isinstance(c, Mapping):
        return f"{c['resultado']} {c['metrica']} {c['acao']} {c['contexto']} {', '.join(c['tecnologias'])}"
    return c


def _ranked[T](items: Sequence[T], text: Callable[[T], str], jw: JobWords) -> list[T]:
    """Stable sort, most relevant first."""
    return sorted(items, key=lambda x: -_relevance(text(x), jw))


def _tags(h: Mapping[str, Any], jw: JobWords) -> list[str]:
    """Up to MAX_TAGS story technologies the job asks for (job wording, job order); else the first two."""
    own = {jw.key_of(t) for t in h["tecnologias"]}
    asked = [w for k, w in jw.by_key.items() if k in own]
    return asked[:MAX_TAGS] if asked else list(h["tecnologias"][:2])


# the language of the person's own words, for the words the composer adds: nothing is translated
PORTUGUESE = re.compile(
    rf"[ãõçáéíóúâêô]|{JS_B}(?:de|do|da|dos|das|com|para|em|no|na|os|as|um|uma){JS_B}|{JS_B}[a-z]{{3,}}ei{JS_B}",
    re.IGNORECASE,
)


def _text_lang(text: str) -> str:
    return "pt" if PORTUGUESE.search(text) else "en"


def compose_story(h: Mapping[str, Any], jw: JobWords) -> str:
    """One bullet: "resultado métrica, ação com <tags>." (XYZ); without a result the action leads."""
    result = in_job_words(_no_stop(h["resultado"]), jw)
    measure = _no_stop(h["metrica"])
    action = in_job_words(_no_stop(h["acao"]), jw)
    if not result and not action:
        return ""
    lang = _text_lang(f"{result} {action}")
    w = WORDS[lang]
    said = {jw.key_of(t) for t in technologies_in(f"{result} {action}", jw.terms)}
    extra = [t for t in _tags(h, jw) if jw.key_of(t) not in said]
    if extra:
        items = join_list(extra, lang)
        if not action:
            action = f"{w['using']} {items}"
        elif f" {w['with']} " in f" {action} ":
            action = f"{action}, {w['using']} {items}"
        else:
            action = f"{action} {w['with']} {items}"
    if result:
        head = " ".join(x for x in (result, measure) if x)
        return ", ".join(x for x in (head, action) if x) + "."
    return f"{action} ({measure})." if measure else f"{action}."


def _bullet(c: str | Mapping[str, Any], jw: JobWords) -> str:
    return compose_story(c, jw) if isinstance(c, Mapping) else in_job_words(c.strip(), jw)


# ------------------------------------------------------------------ sections
def _contacts(c: Mapping[str, str]) -> list[dict[str, str]]:
    def link(v: str) -> str:
        return v if re.match(r"https?://", v, re.IGNORECASE) else f"https://{re.sub(r'^/+', '', v)}"

    def short(v: str) -> str:
        return re.sub(r"/\Z", "", re.sub(r"^https?://(www\.)?", "", v, flags=re.IGNORECASE))

    out = []
    if c["email"]:
        out.append({"texto": c["email"], "url": f"mailto:{c['email']}"})
    if c["telefone"]:
        out.append({"texto": c["telefone"]})
    if c["cidade"]:
        out.append({"texto": c["cidade"]})
    out += [{"texto": short(v), "url": link(v)} for v in (c["linkedin"], c["github"], c["portfolio"]) if v]
    return out


def _skills(base: Mapping[str, Any], jw: JobWords) -> list[dict[str, str]]:
    groups = []
    for i, g in enumerate(base["skills"]):
        atoms = [x for x in (y.strip() for y in re.split(r"[,;|]", g["itens"])) if x]
        asked = [a for a in atoms if jw.key_of(a) in jw.by_key]
        items = [jw.by_key[jw.key_of(a)] for a in asked] + [a for a in atoms if a not in asked]
        listed = ", ".join(items[:MAX_SKILLS_PER_GROUP])
        if listed:
            groups.append((len(asked), i, {"categoria": g["categoria"], "itens": listed}))
    groups.sort(key=lambda x: (-x[0], x[1]))
    return [g for _, _, g in groups[:MAX_SKILL_GROUPS]]


def build_resume_from_stories(
    base: dict[str, Any], job: Mapping[str, Any], dictionary: TechDictionary
) -> dict[str, Any]:
    """The resume for ``job`` ({titulo, requisitos, atividades?, idioma?}) from ``base`` (the structured
    profile), in the ``Curriculo`` shape the editor and the PDF use."""
    lang = "en" if job.get("idioma") == "en" else "pt"
    jw = job_words(base, job, dictionary)
    every = "\n".join(_story_text(c) for e in base["experiencias"] for c in e["conquistas"])
    skill_text = ", ".join(g["itens"] for g in base["skills"])
    have = {jw.key_of(t) for t in technologies_in(f"{every}\n{skill_text}", jw.terms)}
    shown = [w for k, w in jw.by_key.items() if k in have]
    tail = f"{WORDS[lang]['tail']} {join_list(shown[:SUMMARY_TERMS], lang)}." if shown else ""
    return {
        "nome": base["contatos"]["nome"],
        "subtitulo": " | ".join(x for x in (job["titulo"].strip(), " · ".join(shown[:SUBTITLE_TERMS])) if x),
        "contatos": _contacts(base["contatos"]),
        "resumo": " ".join(x for x in (cut(base["resumo"], SUMMARY_CHARS), tail) if x),
        "competencias": _skills(base, jw),
        "experiencias": [
            {
                "cargo": e["cargo"],
                "empresa": e["empresa"],
                "periodo": e["periodo"],
                "local": e["local"],
                "topicos": [
                    b
                    for b in (
                        _bullet(c, jw)
                        for c in _ranked(
                            [c for c in e["conquistas"] if _story_text(c).strip()], _story_text, jw
                        )
                    )
                    if b
                ][:MAX_BULLETS],
            }
            for e in base["experiencias"]
            if e["empresa"].strip() or e["cargo"].strip()
        ],
        "projetos": [
            {
                "nome": p["nome"] or cut(p["descricao"], PROJECT_NAME_CHARS),
                "descricao": " ".join(
                    x for x in (in_job_words(p["descricao"], jw), p["link"] and f"({p['link']})") if x
                ),
            }
            for p in _ranked(
                [p for p in base["projetos"] if p["nome"] or p["descricao"]],
                lambda p: f"{p['nome']} {p['descricao']}",
                jw,
            )[:MAX_PROJECTS]
        ],
        "formacao": [
            {
                "curso": f["curso"],
                "instituicao": f["instituicao"],
                "periodo": " ".join(x for x in (f["periodo"], f["status"] and f"({f['status']})") if x),
            }
            for f in base["formacao"]
            if f["curso"] or f["instituicao"]
        ],
        "certificacoes": [c for c in base["certificacoes"] if c.strip()],
        "idiomas": [
            " — ".join(x for x in (i["idioma"], i["nivel"]) if x)
            for i in base["idiomas"]
            if i["idioma"] or i["nivel"]
        ],
    }


def complete(c: Mapping[str, Any]) -> dict[str, Any]:
    """Every field of the ``Curriculo`` shape filled (the site's normalizar in lib/curriculo.ts)."""
    return {
        "nome": c.get("nome") or "",
        "subtitulo": c.get("subtitulo") or "",
        "contatos": [
            {"texto": x.get("texto") or "", "url": x.get("url") or ""} for x in c.get("contatos") or []
        ],
        "resumo": c.get("resumo") or "",
        "competencias": [
            {"categoria": x.get("categoria") or "", "itens": x.get("itens") or ""}
            for x in c.get("competencias") or []
        ],
        "experiencias": [
            {
                "cargo": x.get("cargo") or "",
                "empresa": x.get("empresa") or "",
                "periodo": x.get("periodo") or "",
                "local": x.get("local") or "",
                "topicos": list(x.get("topicos") or []),
            }
            for x in c.get("experiencias") or []
        ],
        "projetos": [
            {"nome": x.get("nome") or "", "descricao": x.get("descricao") or ""}
            for x in c.get("projetos") or []
        ],
        "formacao": [
            {
                "curso": x.get("curso") or "",
                "instituicao": x.get("instituicao") or "",
                "periodo": x.get("periodo") or "",
            }
            for x in c.get("formacao") or []
        ],
        "certificacoes": list(c.get("certificacoes") or []),
        "idiomas": list(c.get("idiomas") or []),
    }


def drop_empty(c: dict[str, Any]) -> dict[str, Any]:
    """Without empty items (the site's limpar in lib/curriculo.ts), as a resume is saved."""

    def full(s: str | None) -> bool:
        return bool(s and s.strip())

    return {
        **c,
        "contatos": [x for x in c["contatos"] if full(x["texto"])],
        "competencias": [x for x in c["competencias"] if full(x["categoria"]) or full(x["itens"])],
        "experiencias": [
            {**x, "topicos": [t for t in x["topicos"] if full(t)]}
            for x in c["experiencias"]
            if full(x["cargo"]) or full(x["empresa"])
        ],
        "projetos": [x for x in c["projetos"] if full(x["nome"])],
        "formacao": [x for x in c["formacao"] if full(x["curso"])],
        "certificacoes": [x for x in c["certificacoes"] if full(x)],
        "idiomas": [x for x in c["idiomas"] if full(x)],
    }
