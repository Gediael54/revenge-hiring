"""The resume for one job, assembled from the stories of "Minha base" with the job's words. Deterministic, no
AI: the same base and job always give the same resume.

The output is the ``Curriculo`` shape the robot writes into
vagas.curriculo (Portuguese keys: it is stored data), so the site keeps one resume path: saved as
vagas.curriculo_editado, edited in EditorCurriculo, printed by CurriculoPdf.

- Bullets: each story in Google XYZ form (result and number, then how, with the job's technologies as tags),
  picked so that together they show the most of what the job asks (coverage.py), at most MAX_BULLETS per
  experience. A plain line keeps its text. A technology written another way in the story ("Airflow") takes the
  job's wording.
- Skills: the profile's groups in the person's own wording ("Airflow (18 DAGs)" stays one item), the items the
  job asks first in each group, the groups that show more of the job first.
- Subtitle: the catalog's area label, never the job's own title: that would claim its level ("Especialista").
- Nothing is invented: a technology the base does not have never appears."""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from functools import cache
from typing import Any

from app.modules.profiles import JS_B, canonical, profile_terms, technologies_in, term_key
from app.modules.rules import Catalog, TechDictionary

from .coverage import Line, pick, weigh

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
    "pt": {
        "with": "com",
        "using": "usando",
        "and": " e ",
        "tail": "Experiência prática com",
        "other": "Outras competências",
    },
    "en": {
        "with": "with",
        "using": "using",
        "and": " and ",
        "tail": "Hands-on experience with",
        "other": "Other skills",
    },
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
    dictionary: TechDictionary
    implied: dict[str, set[str]]
    weights: dict[str, float]
    written: str | None = None  # the language of the profile's lines; None: each line's own (text_lang)

    def names(self, text: str) -> frozenset[str]:
        """The keys of the technologies the text shows: the profile's own terms ("Linux on-premise"), the
        catalog's terms inside them ("Linux"), and what each one implies (Spring shows Java)."""
        named = {self.key_of(t) for d in (self.terms, self.dictionary) for t in technologies_in(text, d)}
        return frozenset(named.union(*(self.implied.get(k, ()) for k in named)))

    def weight(self, text: str) -> float:
        """How much of what the job asks the text names."""
        return sum(self.weights.get(k, 0) for k in sorted(self.names(text)))


def job_words(
    base: dict[str, Any],
    job: Mapping[str, Any],
    dictionary: TechDictionary,
    catalog: Catalog,
    written: str | None = None,
) -> JobWords:
    # the technologies tagged in the stories count as the profile's too, in the catalog or not
    tags = [
        t
        for e in base["experiencias"]
        for c in e["conquistas"]
        if isinstance(c, Mapping)
        for t in c["tecnologias"]
    ]
    tagged = {"categoria": "", "itens": ", ".join(tags)}
    terms = profile_terms({**base, "skills": [*base["skills"], tagged]}, dictionary)

    @cache
    def key_of(name: str) -> str:
        return term_key(canonical(name, dictionary))

    # one name per technology (technologies_in already keeps one), in the job's order
    named = technologies_in(f"{job['titulo']}\n{job['requisitos']}\n{job.get('atividades') or ''}", terms)
    by_key: dict[str, str] = {}
    for w in named:
        by_key[key_of(w)] = w
    implied = {key_of(k): {key_of(x) for x in v} for k, v in catalog.vocabulary.implies.items()}
    jw = JobWords(by_key, terms, key_of, dictionary, implied, {}, written)
    fields = (job["titulo"], job["requisitos"], job.get("atividades") or "")
    jw.weights = weigh(*(jw.names(text) for text in fields))
    return jw


def in_job_words(text: str, jw: JobWords) -> str:
    """Swaps a technology written another way for the job's wording; never adds words."""
    out = text
    for name in technologies_in(text, jw.terms):
        wanted = jw.by_key.get(jw.key_of(name))
        if wanted and wanted != name:
            out = out.replace(name, wanted, 1)
    return out


def story_text(c: str | Mapping[str, Any]) -> str:
    if isinstance(c, Mapping):
        return f"{c['resultado']} {c['metrica']} {c['acao']} {c['contexto']} {', '.join(c['tecnologias'])}"
    return c


def picked[T](
    sections: Sequence[Sequence[T]], text: Callable[[T], str], jw: JobWords, limit: int
) -> list[list[T]]:
    """Per section, the items that together show the most of the job, at most ``limit`` each."""
    items = [(i, x) for i, section in enumerate(sections) for x in section]
    lines = [Line(i, jw.names(text(x)), bool(re.search(r"[0-9]", text(x)))) for i, x in items]
    out: list[list[T]] = [[] for _ in sections]
    for n in pick(lines, jw.weights, limit):
        section, item = items[n]
        out[section].append(item)
    return out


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


def text_lang(text: str) -> str:
    return "pt" if PORTUGUESE.search(text) else "en"


def compose_story(h: Mapping[str, Any], jw: JobWords) -> str:
    """One bullet: "resultado métrica, ação com <tags>." (XYZ); without a result the action leads."""
    result = in_job_words(_no_stop(h["resultado"]), jw)
    measure = _no_stop(h["metrica"])
    action = in_job_words(_no_stop(h["acao"]), jw)
    if not result and not action:
        return ""
    lang = jw.written or text_lang(f"{result} {action}")
    w = WORDS[lang]
    said = jw.names(f"{result} {action}")
    extra = [t for t in _tags(h, jw) if jw.key_of(t) not in said]
    if extra:
        items = join_list(extra, lang)
        if not action:
            action = f"{w['using']} {items}"
        elif re.match(rf"(?:{w['using']}|{w['with']}) ", action, re.IGNORECASE):  # it already lists tools
            action = f"{action}, {items}" if len(extra) > 1 else f"{action}{w['and']}{items}"
        elif f" {w['with']} " in f" {action} ":
            action = f"{action}, {w['using']} {items}"
        else:
            action = f"{action} {w['with']} {items}"
    if result:
        head = " ".join(x for x in (result, measure) if x)
        return ", ".join(x for x in (head, action) if x) + "."
    return f"{action} ({measure})." if measure else f"{action}."


def bullet(c: str | Mapping[str, Any], jw: JobWords) -> str:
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


# a separator outside parentheses: "Keycloak (SSO, OIDC, MFA)" is one item
_SKILL_SEPARATOR = re.compile(r"[,;|](?![^()]*\))")


def _skills(base: Mapping[str, Any], jw: JobWords, shown: Sequence[str], lang: str) -> list[dict[str, str]]:
    """The groups that together show the most of the job; ``shown``: the job's technologies the base has, of
    which the ones only the achievements name get a group of their own when there is room."""
    groups = []
    for g in base["skills"]:
        items = [x for x in (y.strip() for y in _SKILL_SEPARATOR.split(g["itens"])) if x]
        items.sort(key=lambda x: -jw.weight(x))
        # the job's wording only when the item is that technology and nothing else
        written = [jw.by_key.get(jw.key_of(x), x) for x in items[:MAX_SKILLS_PER_GROUP]]
        if written:
            groups.append({"categoria": g["categoria"], "itens": ", ".join(dict.fromkeys(written))})
    lines = [Line(0, jw.names(g["itens"])) for g in groups]
    out = [groups[i] for i in pick(lines, jw.weights, MAX_SKILL_GROUPS)]
    listed = jw.names("\n".join(g["itens"] for g in base["skills"]))
    rest = [w for w in shown if jw.key_of(w) not in listed][:MAX_SKILLS_PER_GROUP]
    if rest and len(out) < MAX_SKILL_GROUPS:
        out.append({"categoria": WORDS[lang]["other"], "itens": ", ".join(rest)})
    return out


def words_shown(base: Mapping[str, Any], jw: JobWords) -> list[str]:
    """What the job asks and the base has, in the job's wording: the most important first; ties keep the job's
    order."""
    every = "\n".join(story_text(c) for e in base["experiencias"] for c in e["conquistas"])
    skill_text = ", ".join(g["itens"] for g in base["skills"])
    have = jw.names(f"{every}\n{skill_text}")
    return [jw.by_key[k] for k in sorted(jw.by_key, key=lambda k: -jw.weights.get(k, 0)) if k in have]


def build_resume_from_stories(
    base: dict[str, Any],
    job: Mapping[str, Any],
    dictionary: TechDictionary,
    catalog: Catalog,
    written: str | None = None,
) -> dict[str, Any]:
    """The resume for ``job`` ({titulo, requisitos, atividades?, idioma?, frente?}) from ``base`` (the
    structured profile), in the ``Curriculo`` shape the editor and the PDF use. ``written``: the language of a
    translated base (profiles.translate)."""
    lang = "en" if job.get("idioma") == "en" else "pt"
    jw = job_words(base, job, dictionary, catalog, written)
    shown = words_shown(base, jw)
    label = catalog.label(job["titulo"], job.get("frente") or "", lang)
    experiences = [e for e in base["experiencias"] if e["empresa"].strip() or e["cargo"].strip()]
    bullets = picked(
        [[c for c in e["conquistas"] if bullet(c, jw)] for e in experiences],
        story_text,
        jw,
        MAX_BULLETS,
    )
    projects = [p for p in base["projetos"] if p["nome"] or p["descricao"]]
    tail = f"{WORDS[lang]['tail']} {join_list(shown[:SUMMARY_TERMS], lang)}." if shown else ""
    return {
        "nome": base["contatos"]["nome"],
        "subtitulo": " | ".join(x for x in (label, " · ".join(shown[:SUBTITLE_TERMS])) if x),
        "contatos": _contacts(base["contatos"]),
        "resumo": " ".join(x for x in (cut(base["resumo"], SUMMARY_CHARS), tail) if x),
        "competencias": _skills(base, jw, shown, lang),
        "experiencias": [
            {
                "cargo": e["cargo"],
                "empresa": e["empresa"],
                "periodo": e["periodo"],
                "local": e["local"],
                "topicos": [bullet(c, jw) for c in chosen],
            }
            for e, chosen in zip(experiences, bullets, strict=True)
        ],
        "projetos": [
            {
                "nome": p["nome"] or cut(p["descricao"], PROJECT_NAME_CHARS),
                "descricao": " ".join(
                    x for x in (in_job_words(p["descricao"], jw), p["link"] and f"({p['link']})") if x
                ),
            }
            for p in picked([projects], lambda p: f"{p['nome']} {p['descricao']}", jw, MAX_PROJECTS)[0]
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


# "[PREENCHER]", "[Cargo não informado]": what a profile marks as missing never reaches a resume
PLACEHOLDER = re.compile(r"\s*\[[^\]]*(?:preencher|n[ãa]o informad)[^\]]*\]", re.IGNORECASE)


def _without_placeholders(value: Any) -> Any:  # noqa: ANN401 - any part of a resume
    if isinstance(value, str):
        return PLACEHOLDER.sub("", value).strip() if PLACEHOLDER.search(value) else value
    if isinstance(value, Mapping):
        return {k: _without_placeholders(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_without_placeholders(v) for v in value]
    return value


def complete(resume: Mapping[str, Any]) -> dict[str, Any]:
    """A stored or edited resume as the site shows it: every field filled, no placeholder."""
    c = _without_placeholders(resume)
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
    """Without empty items, as a resume is saved."""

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
