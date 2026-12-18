"""Text helpers shared by the engines: accent-free normalization, term matching with synonyms, sentences.

SYNONYMS, IMPLIES and CASE_SENSITIVE are still constants here; they become tables with the technologies
(docs/plan.md, step 1, "Technologies and areas as tables").
"""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

# Surface forms that mean the same skill. The first one is the canonical key.
SYNONYMS: list[list[str]] = [
    ["go", "golang"],
    ["microsservicos", "microservices", "microsservico", "microservice"],
    ["airflow", "apache airflow"],
    ["spark", "apache spark"],
    ["kafka", "apache kafka"],
    ["pipelines de dados", "data pipelines", "pipeline de dados", "data pipeline"],
    ["postgresql", "postgres"],
    ["kubernetes", "k8s"],
    ["rest", "api rest", "rest api", "apis rest", "rest apis", "restful"],
    ["ci/cd", "ci cd"],
    ["javascript", "js"],
    ["node.js", "nodejs"],
    ["mcp", "model context protocol"],
    ["anthropic claude", "claude"],
    ["gcp", "google cloud", "google cloud platform"],
    ["aws", "amazon web services"],
    ["azure", "microsoft azure"],
    ["testes unitarios", "unit tests", "unit testing", "testes de unidade"],
    ["testes de integracao", "integration tests", "integration testing"],
    ["machine learning", "aprendizado de maquina"],
    ["ia generativa", "genai", "gen ai", "generative ai"],
    ["agentes de ia", "ai agents", "agentes ia"],
    ["llm", "llms"],
    ["engenharia de prompt", "prompt engineering"],
    ["qualidade de dados", "data quality"],
    ["governanca de dados", "data governance"],
    ["modelagem de dados", "data modeling", "data modelling"],
    ["observabilidade", "observability"],
    ["mensageria", "messaging"],
]

# One-way equivalences for the have/missing check: knowing the key implies knowing each listed skill
# (a GitHub Actions user does CI/CD; a PostgreSQL user writes SQL). Never used to rename anything.
IMPLIES: dict[str, list[str]] = {
    "github actions": ["ci/cd"],
    "gitlab ci": ["ci/cd"],
    "jenkins": ["ci/cd"],
    "azure devops": ["ci/cd"],
    "pyspark": ["spark"],
    "postgresql": ["sql"],
    "mysql": ["sql"],
    "oracle": ["sql"],
    "pl/sql": ["sql"],
    "sql server": ["sql"],
    "anthropic claude": ["llm"],
    "openai api": ["llm"],
    "langgraph": ["agentes de ia"],
    "tool calling": ["agentes de ia"],
}

# Short or common-word terms only count when written with the same capitalization (e.g. "Go", not "go").
CASE_SENSITIVE = {"go", "rest", "r", "c", "ai", "ia", "ml", "bi", "dax"}

_BEFORE = r"(?<![a-z0-9])"
_AFTER = r"(?![a-z0-9])"


def strip_accents(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text or "") if not unicodedata.combining(c))


def plain(text: str) -> str:
    """Lowercase, accent-free, single spaces."""
    return re.sub(r"\s+", " ", strip_accents(text).lower()).strip()


_GROUP_OF: dict[str, list[str]] = {form: group for group in SYNONYMS for form in group}


def key(term: str) -> str:
    """Canonical key of a term: 'Apache Airflow' and 'airflow' share the key 'airflow'."""
    p = plain(term)
    return _GROUP_OF[p][0] if p in _GROUP_OF else p


def forms(term_key: str) -> list[str]:
    return _GROUP_OF.get(term_key, [term_key])


@lru_cache(maxsize=4096)
def _pattern(form: str, case_sensitive: bool) -> re.Pattern[str]:
    body = re.escape(form).replace(r"\ ", r"[\s\-]+")
    if case_sensitive:
        return re.compile(r"(?<![A-Za-z0-9])" + body + r"(?![A-Za-z0-9])")
    return re.compile(_BEFORE + body + _AFTER)


def _base(text: str) -> str:
    """One accent-free character per original character, so positions map back to the original text."""
    return "".join(unicodedata.normalize("NFKD", c)[0] for c in text)


def _variants(form: str, display: str) -> set[str]:
    """Exact spellings accepted for a case-sensitive form: all caps, "Go", or the display form as written."""
    variants = {form.upper(), "Go"} if form == "go" else {form.upper()}
    if display and plain(display) == form:
        variants.add(_base(display).strip())
    return variants


class Doc:
    """A piece of text prepared for repeated term lookups."""

    def __init__(self, text: str) -> None:
        self.text = text or ""
        self.raw = _base(self.text)
        self.low = "".join(c.lower()[0] for c in self.raw)

    def spans(self, term_key: str, display: str = "") -> list[tuple[int, int]]:
        """(start, end) of every occurrence of any form of the term, sorted; positions are in self.text."""
        out: list[tuple[int, int]] = []
        for form in forms(term_key):
            if form in CASE_SENSITIVE:
                out += [
                    m.span() for v in _variants(form, display) for m in _pattern(v, True).finditer(self.raw)
                ]
            else:
                out += [m.span() for m in _pattern(form, False).finditer(self.low)]
        # "Apache Airflow" also contains "Airflow": keep only the longest of overlapping matches
        kept: list[tuple[int, int]] = []
        for start, end in sorted(set(out), key=lambda sp: (sp[0], -sp[1])):
            if kept and start < kept[-1][1]:
                continue
            kept.append((start, end))
        return kept

    def find(self, term_key: str, display: str = "") -> int:
        """Position of the first occurrence of any form of the term, or -1."""
        found = self.spans(term_key, display)
        return found[0][0] if found else -1

    def count(self, term_key: str, display: str = "") -> int:
        return len(self.spans(term_key, display))

    def has(self, term_key: str, display: str = "") -> bool:
        return bool(self.spans(term_key, display))


_VERSION = re.compile(r"\s+\d+(?:\.\d+)*(?:\.x)?$")


def strip_version(term: str) -> str:
    """'Java 17' -> 'Java'; 'Python 3.11' -> 'Python'."""
    return _VERSION.sub("", term.strip())


def skill_key(term: str) -> str:
    """Key used to compare skills: synonyms collapse and a trailing version is ignored."""
    return key(strip_version(term))


def find_terms(doc: Doc, candidates: dict[str, str]) -> list[str]:
    """Keys of the candidate terms ({key: display}) present in the doc, in order of first appearance."""
    found = [(pos, k) for k, display in candidates.items() if (pos := doc.find(k, display)) >= 0]
    return [k for _, k in sorted(found)]


_BULLET = re.compile(r"^\s*(?:[-•*·–—▪●◦]|\d{1,2}[.)])\s*")  # noqa: RUF001 (the en dash is a bullet)


def clean_item(line: str) -> str:
    return _BULLET.sub("", line).strip().strip(";").strip()


def sentences(text: str) -> list[str]:
    """Lines and sentences of a text, without bullets and empty pieces."""
    out: list[str] = []
    for raw in (text or "").splitlines():
        line = clean_item(raw)
        if not line:
            continue
        # the line is already stripped and the separator takes the whole run of spaces: no piece is empty
        out.extend(re.split(r"(?<=[.!?;])\s+(?=[A-ZÀ-Ý0-9])", line))
    return out


def join_list(items: list[str], language: str = "pt") -> str:
    """['a', 'b', 'c'] -> 'a, b e c' (or 'a, b and c')."""
    items = [i for i in items if i]
    if len(items) <= 1:
        return "".join(items)
    last = " and " if language == "en" else " e "
    return ", ".join(items[:-1]) + last + items[-1]


def cut(text: str, limit: int, ellipsis: str = "…") -> str:
    """Cut at a word boundary so the result has at most `limit` characters."""
    text = text.strip()
    if len(text) <= limit:
        return text
    head = text[: limit - len(ellipsis)].rsplit(" ", 1)[0].rstrip(" ,;:.")
    return head + ellipsis
