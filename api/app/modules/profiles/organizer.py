""" "Minha base": turns raw text about one's work (an old resume, loose notes, a LinkedIn post, an answer to a
question) into stories, experiences and skills of the structured profile, with rules only: no AI.

- Lines that name a job ("Unimed Caruaru — Engenheiro de Software", "mai/2026 - atual") open an experience.
- A sentence is a story when it says what the person did (1st person past: "migrei", "reduzi"…) or carries a
  number. Its parts come from the wording: a result verb ("reduzi", "evitei"…) leads the result; the
  "how" starts at "com", "usando", "trocando", "reescrevendo"…; the situation is a "quando/porque/num cenário
  em que" clause or a problem sentence right before.
- Technologies come from the catalog's ``TechDictionary`` plus the profile's own skills.
- Nothing is deleted and nothing is invented: new stories are added (repeated ones are skipped), lines that
  did not become anything are listed back. An answer to a question ("[#id metrica] …") fills that field of
  that story.

A faithful port of web/lib/organizar.ts (docs/plan.md, step 8), checked against it by
tests/fixtures/organizer_parity.json. The patterns keep JavaScript's meaning: ``\\b`` and ``\\d`` are ASCII
there, so they are written out as ``JS_B`` and ``[0-9]``; ``$`` is the end of the text (``\\Z``)."""

from __future__ import annotations

import copy
import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from typing import Any

from app.modules.rules import TechDictionary, Term

from .base import Profile, Story, looks_like_role, new_id

# a JavaScript word boundary (ASCII word characters only)
JS_W = "A-Za-z0-9_"
JS_B = rf"(?:(?<![{JS_W}])(?=[{JS_W}])|(?<=[{JS_W}])(?![{JS_W}]))"

QUESTION_FIELDS = ("metrica", "contexto", "tecnologias", "resultado", "periodo", "cargo")
MAX_QUESTIONS = 6


@dataclass
class Question:
    experience: str
    field: str  # one of QUESTION_FIELDS
    text: str
    story: str | None = None  # the story's id; None for a question about the experience

    def to_json(self) -> dict[str, Any]:
        out = {"experiencia": self.experience, "campo": self.field, "texto": self.text}
        return out if self.story is None else {"historia": self.story, **out}


@dataclass
class Report:
    """What organizing did, for the person to review."""

    stories: list[tuple[str, Story]] = field(default_factory=list)  # (experience name, story)
    completed: list[tuple[str, Story, str]] = field(default_factory=list)  # (experience, story, field)
    new_experiences: list[str] = field(default_factory=list)
    new_skills: list[str] = field(default_factory=list)
    repeated: int = 0
    not_understood: list[str] = field(default_factory=list)
    questions: list[Question] = field(default_factory=list)
    filled: list[str] | None = None  # what a whole document filled besides the stories (documents only)

    def to_json(self) -> dict[str, Any]:
        """The report as the site stores it in entradas_perfil.relatorio and shows it (its keys are data)."""
        out: dict[str, Any] = {} if self.filled is None else {"preenchidos": self.filled}
        return {
            **out,
            "historias": [{"experiencia": e, "historia": h} for e, h in self.stories],
            "completadas": [{"experiencia": e, "historia": h, "campo": f} for e, h, f in self.completed],
            "experienciasNovas": self.new_experiences,
            "skillsNovas": self.new_skills,
            "repetidas": self.repeated,
            "naoEntendidas": self.not_understood,
            "perguntas": [q.to_json() for q in self.questions],
        }


# ------------------------------------------------------------------ text helpers
def _no_accents(s: str) -> str:
    return re.sub(r"[\u0300-\u036f]", "", unicodedata.normalize("NFD", s))


def key(s: str) -> str:
    """The comparison key of a name: accent-free, lowercase, punctuation as spaces."""
    return re.sub(r"[^a-z0-9+#/.]+", " ", _no_accents(s).lower()).strip()


def _first_upper(s: str) -> str:
    return s[0].upper() + s[1:] if s else s


def _no_stop(s: str) -> str:
    return re.sub(r"[.;]+\Z", "", s)


BULLET = re.compile(r"^\s*(?:[-•*·\u2013\u2014▪●◦]|[0-9]{1,2}[.)])\s+")
_SENTENCE_END = re.compile(r"(?<=[.;!?])\s+(?=[A-Za-zÁÉÍÓÚÂÊÔÃÕÇáéíóúâêôãõç\"\u201c(])", re.IGNORECASE)
_ABBREVIATION = re.compile(rf"(?<![{JS_W}])(?:ex|aprox|p|sr|sra|dr|dra|obs|etc|vs|n|nº)\.\Z", re.IGNORECASE)


def _split_sentences(line: str) -> list[str]:
    parts: list[str] = []
    start = 0
    for m in _SENTENCE_END.finditer(line):
        if _ABBREVIATION.search(line[: m.start()]):
            continue
        parts.append(line[start : m.start()])
        start = m.end()
    parts.append(line[start:])
    return parts


def sentences(text: str) -> list[str]:
    """One per line or list item, and long lines split at ". " / "; " before a capital letter."""
    out = []
    for line in re.split(r"\n+", text):
        for s in _split_sentences(BULLET.sub("", line, count=1)):
            t = re.sub(r"\s+", " ", s.strip())
            if len(t) > 2:  # noqa: PLR2004 - shorter is never a sentence
                out.append(t)
    return out


# ------------------------------------------------------------------ technologies
_PATTERNS: dict[tuple[str, bool], re.Pattern[str]] = {}


def _pattern(form: str, sensitive: bool) -> re.Pattern[str]:
    found = _PATTERNS.get((form, sensitive))
    if found is None:
        body = re.escape(form if sensitive else _no_accents(form).lower())
        found = _PATTERNS[(form, sensitive)] = re.compile(rf"(?<![A-Za-z0-9]){body}(?![A-Za-z0-9])")
    return found


def profile_terms(p: Profile, dictionary: TechDictionary) -> TechDictionary:
    """Dictionary terms plus each atom of the profile's skills ("Python (Pandas, Polars)" -> 3 terms)."""
    terms = list(dictionary.terms)
    known = {key(f) for t in terms for f in t.forms}
    for g in p["skills"]:
        for atom in (x.strip() for x in re.split(r"[,;|()]", g["itens"])):
            if not 1 < len(atom) < 40:  # noqa: PLR2004 - a letter or a sentence is not a skill
                continue
            if key(atom) not in known:
                terms.append(Term(atom, (atom,)))
            known.add(key(atom))
    return replace(dictionary, terms=tuple(terms))


# per dictionary, each term's forms as (literal the pattern needs, pattern, case sensitive)
_Forms = tuple[tuple[tuple[str, re.Pattern[str], bool], ...], ...]
_FORMS: dict[int, tuple[TechDictionary, _Forms]] = {}
MAX_CACHED_DICTIONARIES = 8


def _forms(dictionary: TechDictionary) -> _Forms:
    cached = _FORMS.get(id(dictionary))
    if cached is None or cached[0] is not dictionary:
        forms = tuple(
            tuple(
                (f if sensitive else _no_accents(f).lower(), _pattern(f, sensitive), sensitive)
                for f in t.forms
                for sensitive in (f.lower() in dictionary.case_sensitive,)
            )
            for t in dictionary.terms
        )
        if len(_FORMS) >= MAX_CACHED_DICTIONARIES:  # the API reads a fresh dictionary per request
            _FORMS.clear()
        cached = _FORMS[id(dictionary)] = (dictionary, forms)
    return cached[1]


def technologies_in(text: str, dictionary: TechDictionary) -> list[str]:
    """Technologies the text names, in the order they appear, as the person wrote them."""
    sentence = unicodedata.normalize("NFC", text)
    bare = _no_accents(sentence)
    folded = bare.lower()
    found: list[tuple[int, int, str]] = []  # (position, -length, name)
    for forms in _forms(dictionary):
        for literal, pattern, sensitive in forms:
            searched = bare if sensitive else folded
            # the pattern is the literal between word boundaries: no literal, no match (and no regex run)
            m = pattern.search(searched) if literal in searched else None
            if m:
                # as the person wrote it ("Airflow", not the dictionary's "Apache Airflow")
                found.append((m.start(), -len(m.group(0)), sentence[m.start() : m.end()]))
                break
    # "Apache Airflow" beats "Airflow" at the same place; keep one name per place
    found.sort(key=lambda x: (x[0], x[1]))
    out: list[str] = []
    end = -1
    for pos, neg_len, name in found:
        if pos < end:
            continue
        if all(key(x) != key(name) for x in out):
            out.append(name)
        end = pos - neg_len
    return out


# ------------------------------------------------------------------ stories
_L = "a-zà-ú"
# 1st person past: "-ei" anywhere ("na Unimed automatizei…"); other forms ("construí", "fiz") at the start of
# the sentence, after a leading clause or after "eu"
DONE_EI = re.compile(rf"(?<![{_L}0-9])([{_L}]{{3,}}ei)(?![{_L}0-9])", re.IGNORECASE)
DONE_OTHER = re.compile(
    rf"(?:^|[,:;]\s*|{JS_B}eu\s+)(fiz|fui|tive|pus|trouxe|mantive|conduzi|produzi|reduzi|constru[ií]|substitu[ií]|"
    r"inclu[ií]|distribu[ií]|contribu[ií]|desenvolvi|resolvi|escrevi|defini|atendi|vendi|aprendi|mantive|corrigi|"
    rf"dirigi|exigi|unifiquei|investi|assumi|construi)(?![{_L}0-9])",
    re.IGNORECASE,
)
NOT_A_VERB = re.compile(r"(?:sei|lei|rei|bei|dei|hei|vei|mei)", re.IGNORECASE)  # short "-ei" words


def says_what_was_done(sentence: str) -> bool:
    m = DONE_EI.search(sentence)
    return bool((m and not NOT_A_VERB.fullmatch(m.group(1))) or DONE_OTHER.search(sentence))


RESULT_VERB = re.compile(
    r"^(?:reduzi|diminu[ií]|cortei|economizei|evitei|aumentei|acelerei|dobrei|tripliquei|multipliquei|ganhei|"
    r"garanti|eliminei|melhorei|otimizei|levei|subi|baixei|zerei|recuperei|poupei|salvei|evitamos|reduzimos|"
    rf"aumentamos|levamos){JS_B}",
    re.IGNORECASE,
)
ACTION_START = re.compile(
    r"(?:,\s*|\s)(?=(?:com|usando|utilizando|via|atrav[eé]s d[eoa]s?|por meio d[eoa]s?|trocando|reescrevendo|"
    r"migrando|criando|implementando|automatizando|adotando|aplicando|substituindo|corrigindo|separando|"
    rf"particionando|paralelizando|reestruturando|refatorando|unificando|introduzindo|montando|levando){JS_B})",
    re.IGNORECASE,
)
CONTEXT_START = re.compile(
    r"^(?:quando|como|num cenário em que|num cenario em que|em um cenário em que|em um cenario em que|"
    rf"diante d[eoa]|com o problema d[eoa]|porque|já que|ja que|antes,?){JS_B}[^,]*,\s*",
    re.IGNORECASE,
)
CONTEXT_END = re.compile(r",?\s+(?:porque|pois|já que|ja que|quando)\s+(.+)\Z", re.IGNORECASE)
PROBLEM = re.compile(
    rf"{JS_B}(?:problema|lento|lenta|demorava|levava|atrasav|falhava|falhas?|parad[oa]|travav|manual|manualmente|"
    r"gargalo|custava|caro|instável|instavel|represad|erro|erros|duplicad|reenvios?|sem)" + JS_B,
    re.IGNORECASE,
)
PROBLEM_BY_HAND = re.compile(rf"(?:^|\s)(?:à|a) m[ãa]o{JS_B}", re.IGNORECASE)
NUMBER = re.compile(rf"[0-9]|{JS_B}(?:metade|dobro|triplo|zero){JS_B}", re.IGNORECASE)
TRAILING_METRIC = re.compile(r"\s*\(([^)]*[0-9][^)]*)\)\s*\.?\Z")  # "(-40%)" or "(de 12 h para 11 min)"
MEASURE = re.compile(
    r"(?<![A-Za-z])[0-9][0-9.,]*\s*(?:%|ms|s|min|h|horas?|dias?|x|mil|k|reais|R\$)?(?![A-Za-z0-9])"
)
MIN_STORY_LENGTH = 12
MIN_MEASURED_WORDS = 6


def looks_like_story(sentence: str) -> bool:
    if len(sentence) < MIN_STORY_LENGTH:
        return False
    if says_what_was_done(CONTEXT_START.sub("", sentence, count=1)):
        return True
    # or a number that measures something: "1.735 reenvios evitados", not "Atendi9"
    return bool(MEASURE.search(sentence)) and len(sentence.split(" ")) >= MIN_MEASURED_WORDS


ACTION_MIN_POSITION = 8


def story_from_sentence(sentence: str, terms: TechDictionary, context_before: str = "") -> Story:
    """Splits one sentence into the story fields. ``context_before`` is a problem sentence right before."""
    text = _no_stop(sentence.strip())
    context = ""
    start = CONTEXT_START.search(text)
    if start:
        context = re.sub(r",\s*\Z", "", start.group(0))
        context = re.sub(
            r"^(?:quando|como|porque|já que|ja que|antes,?)\s+", "", context, count=1, flags=re.I
        )
        context = re.sub(
            r"^n?um cen[aá]rio em que\s+|^em um cen[aá]rio em que\s+", "", context, count=1, flags=re.I
        )
        text = text[start.end() :]
    else:
        end = CONTEXT_END.search(text)
        if end:
            context = end.group(1)
            text = text[: end.start()]
    if not context and context_before:
        context = _no_stop(context_before)

    metric = ""
    loose = TRAILING_METRIC.search(text)
    if loose:
        metric = loose.group(1).strip()
        text = text[: loose.start()]

    text = _first_upper(text.strip())
    result = ""
    action = text
    if RESULT_VERB.search(text):
        cut = ACTION_START.search(text)
        if cut and cut.start() > ACTION_MIN_POSITION:
            result = re.sub(r"[,\s]+\Z", "", text[: cut.start()])
            action = re.sub(r"^[,\s]+", "", text[cut.start() :])
        else:
            result = text
            action = ""
    return {
        "id": new_id(),
        "contexto": _first_upper(context.strip()),
        "acao": action,
        "resultado": result,
        "metrica": metric,
        "tecnologias": technologies_in(sentence, terms),
        "novo": True,
    }


def has_number(h: Story) -> bool:
    return bool(NUMBER.search(f"{h['resultado']} {h['metrica']} {h['acao']}"))


def _signature(h: Story) -> str:
    return re.sub(r"\s+", " ", key(f"{h['resultado']} {h['acao']}"))


SIGNATURE_MIN_CONTAINED = 25


def repeated(new: Story, existing: Sequence[Story]) -> bool:
    a = _signature(new)
    for h in existing:
        b = _signature(h)
        if (
            b == a
            or (len(a) > SIGNATURE_MIN_CONTAINED and a in b)
            or (len(b) > SIGNATURE_MIN_CONTAINED and b in a)
        ):
            return True
    return False


# ------------------------------------------------------------------ experiences
HEADING_SEPARATOR = re.compile(
    rf"\s+(?:—|\u2013|-|\||@|{JS_B}na{JS_B}|{JS_B}no{JS_B}|{JS_B}at{JS_B}|{JS_B}em{JS_B})\s+", re.IGNORECASE
)
MONTH = r"(?:jan|fev|feb|mar|abr|apr|mai|may|jun|jul|ago|aug|set|sep|out|oct|nov|dez|dec)[a-zç]*\.?"
PERIOD_TEXT = re.compile(
    rf"((?:{MONTH}\s*(?:de\s+)?/?\s*)?[0-9]{{4}}\s*(?:\u2013|-|—|a|até|to)\s*"
    rf"(?:(?:{MONTH}\s*(?:de\s+)?/?\s*)?[0-9]{{4}}|atual|presente|hoje|o momento|current|present))",
    re.IGNORECASE,
)
CURRENT = re.compile(r"atual|presente|hoje|current|present|momento", re.IGNORECASE)
MAX_HEADING = 120


@dataclass
class Heading:
    company: str
    role: str
    period: str


def heading(line: str, companies: Sequence[str]) -> Heading | None:
    """ "Unimed Caruaru — Engenheiro de Software (mai/2026 - atual)" and similar; None for a sentence."""
    s = BULLET.sub("", line, count=1).strip()
    has_period = PERIOD_TEXT.search(s) is not None
    if len(s) > MAX_HEADING or (re.search(r"[.!?]\Z", s) and not has_period):
        return None
    if says_what_was_done(s) and not has_period:
        return None
    m = PERIOD_TEXT.search(s)
    period = m.group(1) if m else ""
    rest = re.sub(r"\s+", " ", re.sub(r"[()|,·•]+", " ", PERIOD_TEXT.sub("", s, count=1))).strip()
    rest = re.sub(r"[\s—\u2013-]+\Z", "", rest)
    known = next((c for c in companies if c and key(c) in key(rest)), None)
    parts = [x for x in (p.strip() for p in HEADING_SEPARATOR.split(rest)) if x]
    if not period and not known and len(parts) < 2:  # noqa: PLR2004 - company and role
        return None
    if not period and len(parts) > 1 and not any(map(looks_like_role, parts)) and not known:
        return None
    if not rest and not period:
        return None
    company = known or ""
    role = ""
    if len(parts) > 1:
        a, b = parts[0], parts[1]
        if known:
            role = b if key(known) in key(a) else a
        else:
            role, company = (a, b) if looks_like_role(a) and not looks_like_role(b) else (b, a)
    elif not known:
        if looks_like_role(rest):
            role = rest
        else:
            company = rest
    return Heading(company.strip(), role.strip(), period.strip())


def experience_name(e: dict[str, Any]) -> str:
    return " — ".join(x for x in (e["empresa"], e["cargo"]) if x) or "Experiência sem nome"


def _find_or_create(p: Profile, h: Heading, report: Report) -> dict[str, Any]:
    experiences: list[dict[str, Any]] = p["experiencias"]
    for e in experiences:
        same_company = h.company and e["empresa"] and key(e["empresa"]) == key(h.company)
        same_role = not h.company and h.role and key(e["cargo"]) == key(h.role)
        if same_company or same_role:
            if not e["periodo"] and h.period:
                e["periodo"] = h.period
            if not e["cargo"] and h.role:
                e["cargo"] = h.role
            return e
    new: dict[str, Any] = {
        "empresa": h.company,
        "cargo": h.role,
        "periodo": h.period,
        "local": "",
        "conquistas": [],
    }
    # newest first, like a resume: a job that is still "atual" goes on top
    if CURRENT.search(h.period):
        p["experiencias"].insert(0, new)
    else:
        p["experiencias"].append(new)
    report.new_experiences.append(experience_name(new))
    return new


def _named_experience(p: Profile, sentence: str) -> dict[str, Any] | None:
    s = key(sentence)
    return next((e for e in p["experiencias"] if e["empresa"] and key(e["empresa"]) in s), None)


# ------------------------------------------------------------------ skills
def add_skills(p: Profile, technologies: Sequence[str], terms: TechDictionary, report: Report) -> None:
    has = {k for g in p["skills"] for k in (key(i) for i in re.split(r"[,;|()]", g["itens"])) if k}
    for t in technologies:
        if key(t) in has:
            continue
        area = next((x.area for x in terms.terms if any(key(f) == key(t) for f in x.forms)), "")
        label = terms.area_labels.get(area, "Outras ferramentas")
        # a group that already holds another term of the same area, else one named after the area
        siblings = {key(f) for x in terms.terms if x.area and x.area == area for f in x.forms}
        group = (
            next(
                (g for g in p["skills"] if any(key(i) in siblings for i in re.split(r"[,;|]", g["itens"]))),
                None,
            )
            if area
            else None
        )
        group = group or next((g for g in p["skills"] if key(g["categoria"]) == key(label)), None)
        if group is None:
            group = {"categoria": label, "itens": ""}
            p["skills"].append(group)
        group["itens"] = f"{group['itens']}, {t}" if group["itens"] else t
        has.add(key(t))
        report.new_skills.append(t)


# ------------------------------------------------------------------ questions
QUESTION_TEXT = {
    "metrica": 'Teve número em "{}"? Tempo antes e depois, %, volume, R$, pessoas atendidas…',
    "contexto": 'Qual era a situação ou o problema antes de "{}"?',
    "tecnologias": 'Com quais ferramentas ou tecnologias você fez "{}"?',
    "resultado": 'O que mudou depois de "{}"? Para o time, o cliente ou o negócio.',
    "periodo": "Qual o período em {}? Ex.: jan/2024 \u2013 atual.",
    "cargo": "Qual era o seu cargo em {}?",
}
SUMMARY_MAX = 70


def summary(h: Story) -> str:
    t = _no_stop(h["resultado"] or h["acao"])
    return f"{t[: SUMMARY_MAX - 3].strip()}…" if len(t) > SUMMARY_MAX else t


def story_questions(h: Story, experience: str) -> list[Question]:
    target = summary(h)
    gaps = [
        ("metrica", not has_number(h)),
        ("contexto", not h["contexto"]),
        ("resultado", not h["resultado"]),
        ("tecnologias", not h["tecnologias"]),
    ]
    return [
        Question(experience, f, QUESTION_TEXT[f].format(target), h["id"]) for f, missing in gaps if missing
    ]


def base_questions(p: Profile, limit: int = MAX_QUESTIONS) -> list[Question]:
    """Open questions over the whole base: stories with gaps and experiences without period or role."""
    out: list[Question] = []
    for e in p["experiencias"]:
        name = experience_name(e)
        if e["empresa"] and not e["periodo"]:
            out.append(Question(name, "periodo", QUESTION_TEXT["periodo"].format(e["empresa"])))
        if e["empresa"] and not e["cargo"]:
            out.append(Question(name, "cargo", QUESTION_TEXT["cargo"].format(e["empresa"])))
    # a missing number first (it weighs most in a resume), then the situation, the result and the tools
    order = ["metrica", "contexto", "resultado", "tecnologias"]
    every = [
        q
        for e in p["experiencias"]
        for h in e["conquistas"]
        if isinstance(h, dict)
        for q in story_questions(h, experience_name(e))
    ]
    every.sort(key=lambda q: order.index(q.field))
    # at most one question per story, so the list reaches several stories
    seen: set[str] = set()
    for q in every:
        if q.story and q.story in seen:
            continue
        if q.story:
            seen.add(q.story)
        out.append(q)
    return out[:limit]


def answer_mark(q: Question) -> str:
    """The line the site puts in the box when a question is clicked; the organizer reads it back."""
    return f"[#{q.story if q.story is not None else f'exp:{q.experience}'} {q.field}] "


# the target is a story id or "exp:<name>", and an experience name has spaces ("Alfa — Analista")
ANSWER = re.compile(r"^\s*\[#(.+?)\s+(metrica|contexto|tecnologias|resultado|periodo|cargo)\]\s*")


def _apply_answer(p: Profile, mark: re.Match[str], text: str, terms: TechDictionary, report: Report) -> bool:
    """``mark`` is an ANSWER match: the target (a story id or "exp:<name>") and the field."""
    target, field_ = mark.group(1), mark.group(2)
    value = re.sub(r"\s+", " ", text.strip())
    if not value:
        return False
    if target.startswith("exp:"):
        e = next((x for x in p["experiencias"] if experience_name(x) == target[4:]), None)
        if e is None or field_ not in ("periodo", "cargo"):
            return False
        e[field_] = value
        return True
    for e in p["experiencias"]:
        for h in (c for c in e["conquistas"] if isinstance(c, dict)):
            if h["id"] != target:
                continue
            if field_ == "tecnologias":
                found = technologies_in(value, terms)
                new = found or [x for x in (y.strip() for y in re.split(r"[,;]| e ", value)) if x]
                h["tecnologias"] = list(dict.fromkeys([*h["tecnologias"], *new]))
                add_skills(p, new, terms, report)
            elif field_ in ("metrica", "contexto", "resultado"):
                h[field_] = f"{h[field_]}; {value}" if h[field_] else _first_upper(value)
                add_skills(p, technologies_in(value, terms), terms, report)
            else:
                return False
            h["novo"] = True
            report.completed.append((experience_name(e), h, field_))
            return True
    return False


# ------------------------------------------------------------------ entry point
MAX_PROBLEM = 240


def organize(
    raw: str,
    profile: Profile,
    dictionary: TechDictionary,
    experience: int | None = None,
    new: dict[str, str] | None = None,
) -> tuple[Profile, Report]:
    """Organizes ``raw`` into a copy of ``profile``; returns the new profile and what happened.

    ``experience`` (an index of the profile's experiences) or ``new`` ({"empresa", "cargo", "periodo"}) is
    what the text is about when it has no heading, as chosen next to the box. Without it, a sentence goes to
    the company it names, else the newest job."""
    p: Profile = copy.deepcopy(profile)
    report = Report()
    terms = profile_terms(p, dictionary)

    loose = _answers(raw, p, terms, report)
    current = chosen = _chosen(p, experience, new, report)
    context_before = ""
    for line in re.split(r"\n+", "\n".join(loose)):
        h = heading(line, [e["empresa"] for e in p["experiencias"]])
        if h and current is not None and h.period and not h.role and not _other_has(p, current, h.company):
            # "mai/2026 - atual | Caruaru, PE" under a heading: the period (and the place) of that job
            if not current["periodo"]:
                current["periodo"] = h.period
            if not current["local"] and h.company and key(h.company) != key(current["empresa"]):
                current["local"] = h.company
            continue
        if h:
            current = _find_or_create(p, h, report)
            context_before = ""
            continue
        for s in sentences(line):
            if not looks_like_story(s):
                # a problem sentence becomes the situation of the story that follows it
                if (PROBLEM.search(s) or PROBLEM_BY_HAND.search(s)) and len(s) < MAX_PROBLEM:
                    context_before = s
                else:
                    report.not_understood.append(s)
                continue
            story = story_from_sentence(s, terms, context_before)
            context_before = ""
            target = _target(p, s, current, chosen, report)
            # repeated anywhere in the base, not only in the target: pasting the same text again adds nothing
            every = [c for e in p["experiencias"] for c in e["conquistas"]]
            known = [c for c in every if isinstance(c, dict)]
            known += [story_from_sentence(c, terms) for c in every if not isinstance(c, dict)]
            if repeated(story, known):
                report.repeated += 1
                continue
            target["conquistas"].append(story)
            report.stories.append((experience_name(target), story))
            add_skills(p, story["tecnologias"], terms, report)
    if context_before:
        report.not_understood.append(context_before)
    # empty placeholder lines the editor leaves behind do not count as achievements
    for e in p["experiencias"]:
        e["conquistas"] = [c for c in e["conquistas"] if isinstance(c, dict) or c.strip()]
    report.questions = base_questions(p)
    return p, report


def _answers(raw: str, p: Profile, terms: TechDictionary, report: Report) -> list[str]:
    """Applies the answers to questions ("[#id field] text" up to the next answer mark); returns the rest."""
    loose: list[str] = []
    for block in re.split(r"\n(?=\s*\[#)", raw):
        m = ANSWER.search(block)
        if m and _apply_answer(p, m, block[m.end() :], terms, report):
            continue
        loose.append(block[m.end() :] if m else block)
    return loose


def _chosen(
    p: Profile, experience: int | None, new: dict[str, str] | None, report: Report
) -> dict[str, Any] | None:
    if new and (new.get("empresa", "").strip() or new.get("cargo", "").strip()):
        h = Heading(new["empresa"].strip(), new["cargo"].strip(), (new.get("periodo") or "").strip())
        return _find_or_create(p, h, report)
    if experience is not None and 0 <= experience < len(p["experiencias"]):
        experiences: list[dict[str, Any]] = p["experiencias"]
        return experiences[experience]
    return None


def _other_has(p: Profile, current: dict[str, Any], company: str) -> bool:
    return any(e is not current and company and key(e["empresa"]) == key(company) for e in p["experiencias"])


def _target(
    p: Profile, sentence: str, current: dict[str, Any] | None, chosen: dict[str, Any] | None, report: Report
) -> dict[str, Any]:
    """A heading in the text wins; then a company the sentence names; then the one chosen next to the box."""
    if current is not None and current is not chosen:
        return current
    named = _named_experience(p, sentence)
    if named is not None:
        return named
    if current is not None:
        return current
    if p["experiencias"]:
        first: dict[str, Any] = p["experiencias"][0]
        return first
    return _find_or_create(p, Heading("", "", ""), report)
