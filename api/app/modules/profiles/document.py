"""A whole resume (pasted, or read from a .docx / PDF) into the profile, by rules (no AI): the section
headings say what each part is (summary, experience, education, skills, languages, certifications,
projects); the lines before the first heading carry the name and the contacts. Nothing is overwritten:
empty fields are filled, lists get what they do not have yet, and the experience lines become stories (or
plain lines) like in "Minha base".

A faithful port of web/lib/documento.ts (docs/plan.md, step 8), checked against it by
tests/fixtures/document_parity.json. As in the organizer, JavaScript's ASCII ``\\b``, ``\\d`` and ``\\w``
are written out, and ``$`` is the end of the text."""

from __future__ import annotations

import copy
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from app.modules.rules import TechDictionary

from .base import Profile, looks_like_role
from .organizer import (
    BULLET,
    JS_B,
    MONTH,
    Report,
    add_skills,
    base_questions,
    experience_name,
    key,
    looks_like_story,
    profile_terms,
    repeated,
    story_from_sentence,
    technologies_in,
)

SECTIONS = (
    ("resumo", r"(resumo( profissional)?|sobre( mim)?|perfil( profissional)?|summary|about( me)?|objetivo)"),
    (
        "experiencia",
        r"(experiencias?( profissionais?| profissional)?|historico profissional|"
        r"(work |professional )?experience)",
    ),
    ("formacao", r"(formacao( academica)?|educacao|escolaridade|education)"),
    (
        "competencias",
        r"(competencias( de destaque| tecnicas)?|habilidades( tecnicas)?|conhecimentos( tecnicos)?|skills|"
        r"tecnologias|stack|hard skills|soft skills)",
    ),
    ("idiomas", r"(idiomas|linguas|languages)"),
    (
        "certificacoes",
        r"(certificacoes|certificados|cursos( complementares)?|certifications|licenses( & certifications)?)",
    ),
    ("projetos", r"(projetos( pessoais)?|projects|portfolio)"),
    (
        "outros",
        r"(informacoes adicionais|outras informacoes|voluntariado|premios|publicacoes|atividades|interesses)",
    ),
)
MAX_HEADING = 40


def _folded(s: str) -> str:
    return re.sub(r"[\u0300-\u036f]", "", unicodedata.normalize("NFD", s)).lower()


def _section(line: str) -> str | None:
    s = re.sub(r"[:#*_]+", "", _folded(line)).strip()
    if len(s) > MAX_HEADING:
        return None
    return next((name for name, pattern in SECTIONS if re.fullmatch(pattern, s)), None)


def is_document(text: str) -> bool:
    """A text is a document when it has two or more section headings ("Experiência", "Formação"…)."""
    return len({s for s in map(_section, re.split(r"\r?\n", text)) if s}) > 1


# ------------------------------------------------------------------ dates and entry lines
DATE = re.compile(
    rf"(?:{MONTH}\s*(?:de\s+)?/?\s*)?{JS_B}(?:19|20)[0-9]{{2}}{JS_B}"
    rf"|{JS_B}(?:atual|presente|hoje|o momento|current|present|cursando|em andamento){JS_B}",
    re.IGNORECASE,
)
SEPARATOR = re.compile(r"\s+[-\u2013\u2014|]\s+|\s*\|\s*|\s+·\s+")
DATE_FILLER = re.compile(
    rf"[\s/\u2013\u2014-]|{JS_B}de{JS_B}|{JS_B}a{JS_B}|{JS_B}ate{JS_B}|{JS_B}to{JS_B}", re.IGNORECASE
)
MAX_ENTRY = 160
MAX_DATE_REST = 3


@dataclass
class Entry:
    names: list[str]
    period: str
    place: str


def _is_date(x: str) -> bool:
    return bool(DATE.search(x)) and len(DATE_FILLER.sub("", DATE.sub("", x, count=1))) <= MAX_DATE_REST


def _entry(line: str) -> Entry | None:
    """ "Unimed Caruaru - Janeiro de 2024 - Presente - Caruaru, PE" -> names, period and place; None without a
    date."""
    s = BULLET.sub("", line, count=1).strip()
    if len(s) > MAX_ENTRY or (re.search(r"[.!?]\Z", s) and not re.search(r"[0-9]{4}\.?\Z", s)):
        return None
    parts = [x for x in (p.strip() for p in SEPARATOR.split(s)) if x]
    # "(2019 - 2025)" glued to a name
    expanded: list[str] = []
    for x in parts:
        m = re.match(r"^(.*?)\s*\(([^)]*[0-9]{4}[^)]*)\)\s*\Z", x)
        expanded += [m.group(1), m.group(2)] if m else [x]
    i = next((n for n, x in enumerate(expanded) if _is_date(x)), -1)
    if i < 0:
        return None
    j = i
    while j + 1 < len(expanded) and _is_date(expanded[j + 1]):
        j += 1
    period = re.sub(r"\s*[\u2013\u2014-]\s*", " \u2013 ", " \u2013 ".join(expanded[i : j + 1]))
    period = re.sub(r"( \u2013 )+", " \u2013 ", period)
    return Entry(expanded[:i], period, ", ".join(expanded[j + 1 :]))


MAX_TITLE = 90
MAX_TITLE_WORDS = 12


def _looks_like_title(s: str) -> bool:
    """Lines like "Analista de dados" right before an entry line: a title, not a sentence."""
    return (
        len(s) <= MAX_TITLE and not re.search(r"[.!?;:]\Z", s) and len(re.split(r"\s+", s)) <= MAX_TITLE_WORDS
    )


@dataclass
class Block:
    title: str
    entry: Entry
    lines: list[str] = field(default_factory=list)


def _blocks(lines: list[str]) -> list[Block]:
    """Splits a section into entries: an optional title line, the line with the dates, then its
    description."""
    out: list[Block] = []
    for i, line in enumerate(lines):
        e = _entry(line)
        if e:
            # the title above belongs to this entry when it is not a description line of the previous one
            title = ""
            if i > 0 and _looks_like_title(lines[i - 1]) and not _entry(lines[i - 1]):
                title = lines[i - 1]
                previous = out[-1]
                # the title line was just added as the last line of the previous block: it moves to this entry
                previous.lines.pop()
                # the title was the only line before the first entry: no empty entry is left behind
                if not previous.lines and not previous.entry.period and not previous.title:
                    out.pop()
            out.append(Block(title, e))
        elif out:
            out[-1].lines.append(line)
        else:
            out.append(Block("", Entry([], "", ""), [line]))
    return out


# ------------------------------------------------------------------ the reader
def read_document(text: str, profile: Profile, dictionary: TechDictionary) -> tuple[Profile, Report]:
    p: Profile = copy.deepcopy(profile)
    filled: list[str] = []
    report = Report(filled=filled)
    terms = profile_terms(p, dictionary)

    parts: dict[str, list[str]] = {"topo": []}
    current = "topo"
    for raw in re.split(r"\r?\n", text):
        line = re.sub(r"\s+", " ", raw).strip()
        if not line:
            continue
        s = _section(line)
        if s:
            current = s
            parts.setdefault(s, [])
            continue
        parts[current].append(line)

    contacts = _contacts(p, parts["topo"], text, terms, report)
    if contacts:
        filled.append(f"Contatos ({', '.join(contacts)})")

    summary = " ".join(parts.get("resumo", [])).strip()
    if summary:
        if not p["resumo"].strip():
            p["resumo"] = summary
            filled.append("Resumo")
        elif key(p["resumo"]) != key(summary):
            report.not_understood.append(f"Resumo do documento (o seu foi mantido): {summary}")

    for b in _blocks(parts.get("experiencia", [])):
        _experience(p, b, terms, report)
    _education(p, parts.get("formacao", []), filled)
    _skills(p, parts.get("competencias", []), terms, report)
    _languages(p, parts.get("idiomas", []), filled)
    _certifications(p, parts.get("certificacoes", []), filled)
    _projects(p, parts.get("projetos", []), filled)
    others = "\n".join(parts.get("outros", []))
    if others and key(others) not in key(p["preferencias_texto"]):
        p["preferencias_texto"] = "\n".join(x for x in (p["preferencias_texto"].strip(), others) if x)
        filled.append("Outras informações")

    for e in p["experiencias"]:
        e["conquistas"] = [c for c in e["conquistas"] if isinstance(c, dict) or c.strip()]
    report.questions = base_questions(p)
    return p, report


_WORD = "A-Za-z0-9_"
EMAIL = re.compile(rf"[{_WORD}.+-]+@[{_WORD}-]+\.[{_WORD}.-]+")
PHONE = re.compile(r"(?:\+?55\s?)?\(?[0-9]{2}\)?\s?9?[0-9]{4}[-\s]?[0-9]{4}")
LINKEDIN = re.compile(rf"(?:https?://)?(?:www\.)?linkedin\.com/in/[{_WORD}%-]+/?", re.IGNORECASE)
GITHUB = re.compile(rf"(?:https?://)?(?:www\.)?github\.com/[{_WORD}-]+/?", re.IGNORECASE)
CITY = re.compile(r"^[A-ZÀ-Ú](?:[^\W\d_]|[ .'-])+(?:,\s*|\s*/\s*|\s+-\s+)[A-Z]{2}\Z")
MAX_NAME_WORDS = 6


def _contacts(p: Profile, top: list[str], text: str, terms: TechDictionary, report: Report) -> list[str]:
    """Fills the empty contacts from the top lines and the whole text; returns what it filled."""
    c = p["contatos"]
    done: list[str] = []

    def take(field_: str, m: re.Match[str] | str | None, label: str) -> None:
        value = m.group(0) if isinstance(m, re.Match) else m
        if value and not c[field_].strip():
            c[field_] = value.strip()
            done.append(label)

    take("email", EMAIL.search(text), "e-mail")
    take("telefone", PHONE.search(text), "telefone")
    take("linkedin", LINKEDIN.search(text), "LinkedIn")
    take("github", GITHUB.search(text), "GitHub")
    segments = [x.strip() for line in top for x in SEPARATOR.split(line)]
    take("cidade", next((s for s in segments if CITY.match(s)), None), "cidade")
    # the name: the first top line that is not a contact line nor a title full of separators
    name = next(
        (
            s
            for s in top
            if not re.search(r"[@|•0-9]", s)
            and len(re.split(r"\s+", s)) <= MAX_NAME_WORDS
            and not looks_like_role(s)
        ),
        None,
    )
    take("nome", name, "nome")
    # the headline ("Data Analyst & Data Engineer | DataViz • BI…"): its technologies become skills
    for line in top:
        if line == name or re.search(r"@|[0-9]{4}-?[0-9]{4}", line):
            continue
        add_skills(p, technologies_in(line, terms), terms, report)
        title = re.split(r"\s*[|•]\s*", line)[0]
        if title and key(title) not in key(p["preferencias_texto"]):
            p["preferencias_texto"] = "\n".join(
                x for x in (p["preferencias_texto"].strip(), f"Título: {line}") if x
            )
            done.append("título")
    return done


def _role_and_company(b: Block) -> tuple[str, str]:
    a, b2 = [*b.entry.names, "", ""][:2]
    if b.title and a:
        return (a, b.title) if looks_like_role(a) and not looks_like_role(b.title) else (b.title, a)
    if a and b2:
        return (a, b2) if looks_like_role(a) and not looks_like_role(b2) else (b2, a)
    if a:
        return (a, "") if looks_like_role(a) else ("", a)
    return b.title, ""


def _experience(p: Profile, b: Block, terms: TechDictionary, report: Report) -> None:
    role, company = _role_and_company(b)
    experiences: list[dict[str, Any]] = p["experiencias"]
    target = next(
        (e for e in experiences if company and e["empresa"] and key(e["empresa"]) == key(company)), None
    )
    if target is None and not (company or role or b.entry.period) and experiences:
        target = experiences[0]
    if target is None:
        target = {
            "empresa": company,
            "cargo": role,
            "periodo": b.entry.period,
            "local": b.entry.place,
            "conquistas": [],
        }
        experiences.append(target)
        report.new_experiences.append(experience_name(target))
    else:
        if not target["cargo"] and role:
            target["cargo"] = role
        if not target["periodo"] and b.entry.period:
            target["periodo"] = b.entry.period
        if not target["local"] and b.entry.place:
            target["local"] = b.entry.place

    # a document line is the person's own wording: a story when it reads like one, else kept as a plain line
    def every() -> list[Any]:
        return [c for e in experiences for c in e["conquistas"]]

    for raw in b.lines:
        line = BULLET.sub("", raw, count=1).strip()
        if looks_like_story(line):
            story = story_from_sentence(line, terms)
            known = [c for c in every() if isinstance(c, dict)]
            known += [story_from_sentence(c, terms) for c in every() if not isinstance(c, dict)]
            if repeated(story, known):
                report.repeated += 1
                continue
            target["conquistas"].append(story)
            report.stories.append((experience_name(target), story))
            add_skills(p, story["tecnologias"], terms, report)
        elif not any(not isinstance(c, dict) and key(c) == key(line) for c in every()):
            target["conquistas"].append(line)
            add_skills(p, technologies_in(line, terms), terms, report)
        else:
            report.repeated += 1


def _count(n: int, one: str, many: str) -> str:
    return f"1 {one}" if n == 1 else f"{n} {many}"


def _education(p: Profile, lines: list[str], filled: list[str]) -> None:
    n = 0
    year = date.today().year
    for b in _blocks(lines):
        names = b.entry.names
        course = b.title or (names[1] if len(names) > 1 else "") or ""
        institution = names[0] if names else ""
        if not course and not institution:
            # a section without dates: each line is a course
            n += sum(_add_education(p, line, "", "", "") for line in b.lines)
            continue
        end = max([0, *(int(y) for y in re.findall(rf"{JS_B}(?:19|20)[0-9]{{2}}{JS_B}", b.entry.period))])
        ongoing = re.search(r"cursando|andamento|atual|presente", b.entry.period, re.IGNORECASE) or end > year
        status = "Em andamento" if ongoing else ("Concluído" if end else "")
        n += _add_education(p, course or institution, institution if course else "", b.entry.period, status)
        n += sum(_add_education(p, line, "", "", "") for line in b.lines)
    if n:
        filled.append(_count(n, "formação", "formações"))


def _add_education(p: Profile, course: str, institution: str, period: str, status: str) -> int:
    c = BULLET.sub("", course, count=1).strip()
    if not c or any(key(f["curso"]) == key(c) for f in p["formacao"]):
        return 0
    p["formacao"].append({"curso": c, "instituicao": institution, "periodo": period, "status": status})
    return 1


def _skills(p: Profile, lines: list[str], terms: TechDictionary, report: Report) -> None:
    items = [
        x.strip()
        for line in lines
        for x in re.split(r"\s*[,;•|]\s*", BULLET.sub("", line, count=1))
        if x.strip()
    ]
    loose: list[str] = []
    for item in items:
        known = technologies_in(item, terms)
        if known:
            add_skills(p, known, terms, report)
        else:
            loose.append(re.sub(r":\Z", "", item))
    # what the dictionary does not know ("SQL Avançado", "Liderança") still goes in, in its own group
    has = {key(i) for g in p["skills"] for i in re.split(r"[,;|]", g["itens"])}
    new = [x for x in loose if key(x) not in has]
    if new:
        group = next((g for g in p["skills"] if key(g["categoria"]) == key("Competências")), None)
        if group is None:
            group = {"categoria": "Competências", "itens": ""}
            p["skills"].append(group)
        group["itens"] = ", ".join(x for x in (group["itens"].strip(), *new) if x)
        report.new_skills.extend(new)


LANGUAGE = re.compile(r"^((?:[^\W\d_]| )+?)\s*(?:\(([^)]+)\)|[-\u2013:]\s*(.+))?\Z")


def _languages(p: Profile, lines: list[str], filled: list[str]) -> None:
    n = 0
    for raw in (x for line in lines for x in re.split(r"\s*[,;•|]\s*", line)):
        m = LANGUAGE.match(BULLET.sub("", raw, count=1).strip())
        if not m:
            continue
        language = m.group(1).strip()
        level = (m.group(2) or m.group(3) or "").strip()
        if not language or any(key(x["idioma"]) == key(language) for x in p["idiomas"]):
            continue
        p["idiomas"].append({"idioma": language, "nivel": level})
        n += 1
    if n:
        filled.append(_count(n, "idioma", "idiomas"))


def _certifications(p: Profile, lines: list[str], filled: list[str]) -> None:
    n = 0
    for raw in lines:
        s = BULLET.sub("", raw, count=1).strip()
        if not s or any(key(c) == key(s) for c in p["certificacoes"]):
            continue
        p["certificacoes"].append(s)
        n += 1
    if n:
        filled.append(_count(n, "certificação", "certificações"))


LINK = re.compile(r"https?://\S+|(?:github|gitlab)\.com/\S+", re.IGNORECASE)


def _projects(p: Profile, lines: list[str], filled: list[str]) -> None:
    n = 0
    for raw in lines:
        s = BULLET.sub("", raw, count=1).strip()
        m = LINK.search(s)
        link = m.group(0) if m else ""
        without = re.sub(r"[-\u2013:|]\s*\Z", "", s.replace(link, "", 1).strip()).strip()
        name, *rest = re.split(r"\s*[:\u2013\u2014]\s+|\s+-\s+", without)
        if not name or any(key(x["nome"]) == key(name) for x in p["projetos"]):
            continue
        p["projetos"].append({"nome": name, "descricao": " - ".join(rest), "link": link})
        n += 1
    if n:
        filled.append(_count(n, "projeto", "projetos"))
