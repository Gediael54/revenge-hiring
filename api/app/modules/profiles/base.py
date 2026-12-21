"""The structured profile as the site edits and stores it (perfis.perfil_estruturado): its full shape, a story
as one resume line, the text the robot reads, and the reading of an old profile that has only text.

A faithful port of web/lib/perfil.ts (docs/plan.md, step 8): the same input gives the same output, checked by
the parity cases in tests/fixtures/profile_parity.json against the TypeScript engine while both exist. The
stored keys stay as the site writes them (Portuguese, they are data); the code is in English. Unlike
``structured.normalize`` (the robot's view, cleaned for a prompt), nothing is dropped here: empty lines and
story ids are kept, so the editor gets back what it saved."""

from __future__ import annotations

import itertools
import re
import secrets
import time
import unicodedata
from typing import Any

Profile = dict[str, Any]
Story = dict[str, Any]
Achievement = str | Story

CONTACT_KEYS = ("nome", "email", "telefone", "cidade", "linkedin", "github", "portfolio")


def empty() -> Profile:
    return {
        "contatos": dict.fromkeys(CONTACT_KEYS, ""),
        "resumo": "",
        "skills": [],
        "experiencias": [],
        "formacao": [],
        "certificacoes": [],
        "idiomas": [],
        "projetos": [],
        "preferencias_texto": "",
    }


def new_education() -> dict[str, str]:
    return {"curso": "", "instituicao": "", "periodo": "", "status": ""}


def new_project() -> dict[str, str]:
    return {"nome": "", "descricao": "", "link": ""}


# ------------------------------------------------------------------ normalizing (any JSON from the form)
def _txt(v: object) -> str:
    if isinstance(v, str):
        return v
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return _js_number(v)
    return ""


def _js_number(v: float) -> str:
    """String(n) as JavaScript writes it: 3 for 3.0."""
    return str(int(v)) if isinstance(v, float) and v.is_integer() else str(v)


def _obj(v: object) -> dict[str, Any]:
    return v if isinstance(v, dict) else {}


def _arr(v: object) -> list[Any]:
    return v if isinstance(v, list) else []


def is_story(a: object) -> bool:
    return isinstance(a, dict)


_counter = itertools.count()


def _base36(n: int) -> str:
    digits = "0123456789abcdefghijklmnopqrstuvwxyz"
    out = ""
    while True:
        n, r = divmod(n, 36)
        out = digits[r] + out
        if not n:
            return out


def new_id() -> str:
    """A story id like the site's: "h" + time + counter + random, all base 36."""
    return f"h{_base36(int(time.time() * 1000))}{_base36(next(_counter))}{secrets.token_hex(2)}"


def story(value: object) -> Story:
    o = _obj(value)
    s: Story = {
        "id": _txt(o.get("id")) or new_id(),
        "contexto": _txt(o.get("contexto")),
        "acao": _txt(o.get("acao")),
        "resultado": _txt(o.get("resultado")),
        "metrica": _txt(o.get("metrica")),
        "tecnologias": [t for t in map(_txt, _arr(o.get("tecnologias"))) if t],
    }
    if o.get("novo") is True:
        s["novo"] = True
    return s


def normalize(value: object) -> Profile:
    """The full shape, with strings in every field (accepts any JSON)."""
    e = _obj(value)
    c = _obj(e.get("contatos"))
    return {
        "contatos": {k: _txt(c.get(k)) for k in CONTACT_KEYS},
        "resumo": _txt(e.get("resumo")),
        "skills": [
            {"categoria": _txt(_obj(s).get("categoria")), "itens": _txt(_obj(s).get("itens"))}
            for s in _arr(e.get("skills"))
        ],
        "experiencias": [
            {
                "empresa": _txt(_obj(x).get("empresa")),
                "cargo": _txt(_obj(x).get("cargo")),
                "periodo": _txt(_obj(x).get("periodo")),
                "local": _txt(_obj(x).get("local")),
                "conquistas": [_achievement(a) for a in _arr(_obj(x).get("conquistas"))],
            }
            for x in _arr(e.get("experiencias"))
        ],
        "formacao": [
            {k: _txt(_obj(x).get(k)) for k in ("curso", "instituicao", "periodo", "status")}
            for x in _arr(e.get("formacao"))
        ],
        "certificacoes": [_txt(x) for x in _arr(e.get("certificacoes"))],
        "idiomas": [
            {"idioma": _txt(_obj(x).get("idioma")), "nivel": _txt(_obj(x).get("nivel"))}
            for x in _arr(e.get("idiomas"))
        ],
        "projetos": [
            {k: _txt(_obj(x).get(k)) for k in ("nome", "descricao", "link")} for x in _arr(e.get("projetos"))
        ],
        "preferencias_texto": _txt(e.get("preferencias_texto")),
    }


def _achievement(a: object) -> Achievement:
    return story(a) if isinstance(a, dict) else _txt(a)


# ------------------------------------------------------------------ a story as one line
def _no_stop(t: str) -> str:
    return re.sub(r"[.;]+$", "", t.strip())


def _with_technologies(action: str, technologies: list[str], rest: str = "") -> str:
    said = f"{rest} {action}".lower()
    missing = [t for t in technologies if t.lower() not in said]
    if not missing:
        return action
    return f"{action}{' ' if action else ''}({', '.join(missing)})"


def xyz_line(h: Story) -> str:
    """The story as one resume line, Google XYZ (result and number, then how); without a result the action
    leads."""
    result = _no_stop(h["resultado"])
    metric = _no_stop(h["metrica"])
    action = _with_technologies(_no_stop(h["acao"]), h["tecnologias"], f"{result} {metric}")
    if result:
        head = " ".join(x for x in (result, metric) if x)
        return ", ".join(x for x in (head, action) if x) + "."
    if not action:
        return ""
    return f"{action} ({metric})." if metric else f"{action}."


def achievement_text(a: Achievement) -> str:
    """Text of an achievement for the robot's prompt: the XYZ line plus the situation, when there is one."""
    if not isinstance(a, dict):
        return a
    ctx = _no_stop(a["contexto"])
    return " ".join(x for x in (xyz_line(a), f"Contexto: {ctx}." if ctx else "") if x)


# ------------------------------------------------------------------ the text the robot reads
PLACEHOLDER = re.compile(r"\[[^\]]*PREENCHER[^\]]*\]", re.IGNORECASE)
OTHER_LABEL = "Outras informações"
CONTACT_LABELS = (
    ("nome", "Nome"),
    ("email", "E-mail"),
    ("telefone", "Telefone"),
    ("cidade", "Cidade"),
    ("linkedin", "LinkedIn"),
    ("github", "GitHub"),
    ("portfolio", "Portfólio"),
)


def _clean(v: str) -> str:
    """A value on one line: no placeholder, no "|" (the separator), no line breaks."""
    v = PLACEHOLDER.sub("", v)
    v = re.sub(r"\s*\|\s*", " / ", v)
    return re.sub(r"\s+", " ", v).strip()


def _line(section: str, *fields: str) -> str | None:
    full = [x for x in map(_clean, fields) if x]
    return " | ".join([section, *full]) if full else None


def _labeled(label: str, v: str) -> str:
    return f"{label}: {_clean(v)}" if _clean(v) else ""


def to_text(p: Profile) -> str:
    """The profile's text: one fact per line, empty fields left out, achievements on indented lines."""
    lines: list[str | None] = []
    for key, label in CONTACT_LABELS:
        if _clean(p["contatos"][key]):
            lines.append(_line("Contatos", label, p["contatos"][key]))
    for paragraph in re.split(r"\n+", p["resumo"]):
        lines.append(_line("Resumo", paragraph))
    for s in p["skills"]:
        lines.append(_line("Skills", s["categoria"], s["itens"]))
    for e in p["experiencias"]:
        achievements = [x for x in (_clean(achievement_text(c)) for c in e["conquistas"]) if x]
        head = _line(
            "Experiência",
            _labeled("Empresa", e["empresa"]),
            _labeled("Cargo", e["cargo"]),
            _labeled("Período", e["periodo"]),
            _labeled("Local", e["local"]),
        )
        if not head and not achievements:
            continue
        lines.append(head or "Experiência")
        lines.extend(f"  - {c}" for c in achievements)
    for f in p["formacao"]:
        lines.append(
            _line(
                "Formação",
                _labeled("Curso", f["curso"]),
                _labeled("Instituição", f["instituicao"]),
                _labeled("Período", f["periodo"]),
                _labeled("Situação", f["status"]),
            )
        )
    for c in p["certificacoes"]:
        lines.append(_line("Certificações", c))
    for i in p["idiomas"]:
        level = _labeled("Nível", i["nivel"])
        lines.append(_line("Idiomas", i["idioma"], level) if _clean(i["idioma"]) else _line("Idiomas", level))
    for pr in p["projetos"]:
        lines.append(
            _line(
                "Projetos",
                _labeled("Nome", pr["nome"]),
                _labeled("Descrição", pr["descricao"]),
                _labeled("Link", pr["link"]),
            )
        )
    for other in p["preferencias_texto"].split("\n"):
        t = PLACEHOLDER.sub("", other).strip()
        if not t:
            continue
        # old lines nobody recognized ("Preferências | Remoto | …") come back as they were
        lines.append(t if "|" in t and not t.startswith("-") else f"{OTHER_LABEL} | {re.sub(r'\s+', ' ', t)}")
    return "\n".join(x for x in lines if x)


# ------------------------------------------------------------------ reading an old text-only profile
def plain(s: str) -> str:
    """Lowercase, accent-free, trimmed (the site's semAcento in perfil.ts)."""
    return re.sub(r"[\u0300-\u036f]", "", unicodedata.normalize("NFD", s)).lower().strip()


def _section(field: str) -> str | None:
    s = plain(field)
    rules = (
        (r"outras informacoes", "outras"),
        (r"contato", "contatos"),
        (r"(resumo|objetivo|sobre mim|perfil profissional)", "resumo"),
        (r"(skills?|habilidade|competencia|tecnologia|conhecimento|hard skill|soft skill)", "skills"),
        (r"(experiencia|trajetoria|historico profissional)", "experiencias"),
        (r"(certifica|cursos? complementar)", "certificacoes"),
        (r"(idioma|lingua)", "idiomas"),
        (r"(formacao|educacao|escolaridade)", "formacao"),
        (r"projeto", "projetos"),
    )
    return next((name for pattern, name in rules if re.match(pattern, s)), None)


GROUP = re.compile(r"(extras|informacoes adicionais|adicionais|outros)")


CONTACT_LABEL_PATTERNS = (
    (r"mail", "email"),
    (r"telefone|whatsapp|celular|fone", "telefone"),
    (r"cidade|estado|localiza|endereco|onde mora", "cidade"),
    (r"^nome", "nome"),
)


def _contact_key(label: str, value: str) -> str | None:
    s = plain(label)
    if "linkedin" in s:
        return "linkedin"
    gh = "github" in s
    port = re.search(r"portfolio|site", s) is not None
    if gh and port:
        return "github" if re.search(r"github\.com", value, re.IGNORECASE) else "portfolio"
    if gh or port:
        return "github" if gh else "portfolio"
    return next((key for pattern, key in CONTACT_LABEL_PATTERNS if re.search(pattern, s)), None)


PERIOD = re.compile(
    r"(\d{4}|\batual\b|\bpresente\b|\bhoje\b|\bcurrent\b|\bpresent\b)", re.IGNORECASE | re.ASCII
)
ROLE = re.compile(
    r"\b(analista|desenvolvedor|developer|engenheir|engineer|cientista|scientist|arquitet|architect|estagiari|"
    r"intern|trainee|coordenador|gerente|manager|diretor|lider|lead|head|especialista|specialist|consultor|"
    r"consultant|programador|tecnico|assistente|auxiliar|analyst|designer|pleno|senior|junior|socio|fundador|"
    r"founder|cto|ceo|dev\b|devops|sre\b|dba\b|qa\b|tester|product owner|scrum master|tech lead)",
    re.ASCII,
)


def looks_like_role(s: str) -> bool:
    return ROLE.search(plain(s)) is not None


LABEL = re.compile(
    r"^(empresa|cargo|per[ií]odo|local|curso|institui[cç][aã]o|situa[cç][aã]o|status|nome|descri[cç][aã]o|"
    r"link|n[ií]vel)\s*:\s*",
    re.IGNORECASE,
)
BULLET = re.compile(r"^\s*[-•*\u2013]\s+")
URL = re.compile(r"https?://\S+")
KNOWN_LANGUAGES = re.compile(
    r"(portugues|ingles|espanhol|frances|alemao|italiano|mandarim|chines|japones|coreano|russo|arabe|libras|"
    r"english|spanish|portuguese|french|german)"
)
EDUCATION_STATUS = re.compile(
    r"(andamento|conclu|previs|prev\.|cursando|trancad|incomplet|complet)", re.IGNORECASE
)


def _by_semicolon(s: str) -> list[str]:
    """Splits at ";" outside parentheses."""
    parts: list[str] = []
    level = 0
    current = ""
    for ch in s:
        if ch == "(":
            level += 1
        if ch == ")":
            level = max(0, level - 1)
        if ch == ";" and level == 0:
            parts.append(current)
            current = ""
        else:
            current += ch
    parts.append(current)
    return [x for x in (p.strip() for p in parts) if x]


def _labels(fields: list[str]) -> tuple[dict[str, str], list[str], bool]:
    """ "Label: value" fields become a map; the others stay loose."""
    found: dict[str, str] = {}
    loose: list[str] = []
    for c in fields:
        m = LABEL.match(c)
        if m:
            found[plain(m.group(1))] = c[m.end() :].strip()
        else:
            loose.append(c)
    return found, loose, bool(found)


def _language(s: str) -> dict[str, str]:
    p = re.match(r"^(.+?)\s*\((.+)\)\Z", s) or re.match(r"^(.+?)\s*[:\u2013-]\s*(.+)\Z", s)
    if p:
        return {"idioma": p.group(1).strip(), "nivel": p.group(2).strip()}
    first, *rest = re.split(r"\s+", s)
    if rest and KNOWN_LANGUAGES.fullmatch(plain(first)):
        return {"idioma": first, "nivel": " ".join(rest)}
    return {"idioma": s, "nivel": ""}


def _education(s: str) -> dict[str, str]:
    f = new_education()
    rest = s
    par = re.search(r"\s*\(([^()]+)\)\s*\Z", rest)
    if par and EDUCATION_STATUS.search(par.group(1)):
        f["status"] = par.group(1).strip()
        rest = rest[: par.start()].strip()
    course, *institution = re.split(r"\s+[\u2013\u2014-]\s+", rest)
    f["curso"] = course.strip()
    f["instituicao"] = " - ".join(institution).strip()
    return f


def _project(s: str) -> dict[str, str]:
    p = new_project()
    rest = s
    url = URL.search(rest)
    if url:
        p["link"] = re.sub(r"[).,;]+$", "", url.group(0))
        rest = rest.replace(p["link"], "", 1)
        rest = re.sub(r"\(\s*\)", "", re.sub(r"\s{2,}", " ", rest)).strip()
    m = re.match(r"^([^:]{2,80}?):\s+(.+)\Z", rest, re.DOTALL)
    if m:
        p["nome"] = m.group(1).strip()
        p["descricao"] = m.group(2).strip()
    else:
        p["descricao"] = rest
    return p


def from_text(text: str) -> Profile:
    """Reads an old profile text into sections. What it does not recognize goes to "Outras informações"."""
    reader = _TextReader()
    for raw in text.replace("\r", "").split("\n"):
        reader.line(raw.strip())
    return reader.done()


class _TextReader:
    """One pass over the lines of an old profile text; ``last`` is the section a continuation line joins."""

    def __init__(self) -> None:
        self.p = empty()
        self.others: list[str] = []
        self.last: str | None = None
        self.in_lines: set[int] = set()  # ids of experiences whose achievements came one per line

    def add_other(self, s: str) -> None:
        self.others.append(s)
        self.last = "outras"

    def add_contact(self, label: str, value: str, original: str) -> None:
        key = _contact_key(label, value)
        if not value:
            return
        if key and not self.p["contatos"][key]:
            self.p["contatos"][key] = value
        else:
            self.add_other(original)

    def line(self, original: str) -> None:
        no_ph = re.sub(r"[ \t]{2,}", " ", PLACEHOLDER.sub("", original)).strip()
        if not no_ph:
            return
        if BULLET.match(original) or "|" not in no_ph:
            self.continuation(no_ph)
            return
        fields = [c.strip() for c in no_ph.split("|")]
        section = _section(fields[0])
        values = fields[1:]
        if not section and GROUP.fullmatch(plain(fields[0])) and len(values) > 1 and _section(values[0]):
            section = _section(values[0])
            values = values[1:]
        elif section and section not in ("skills", "contatos") and len(values) > 1:
            # a spreadsheet header in the 2nd field: "Experiência 1 (Empresa, Cargo, …)", "Idiomas", …
            sub = _section(values[0])
            if sub:
                section = sub
                values = values[1:]
        if not section:
            # "Nome | Fulano", "E-mail | x@y" outside "Contatos"
            if values and _contact_key(fields[0], " | ".join(values)):
                self.add_contact(fields[0], " | ".join(v for v in values if v), original)
                self.last = "contatos"
            else:
                self.add_other(no_ph)
            return
        full = [v for v in values if v]
        getattr(self, f"read_{section}")(values, full, no_ph, original)
        if section != "outras" or full:
            self.last = section

    def continuation(self, no_ph: str) -> None:
        """A bullet ("- …") or loose text without "|": it joins the section before it."""
        body = BULLET.sub("", no_ph, count=1).strip()
        p = self.p
        if self.last == "experiencias" and p["experiencias"]:
            p["experiencias"][-1]["conquistas"].append(body)
            self.in_lines.add(id(p["experiencias"][-1]))
        elif self.last == "projetos":
            p["projetos"].append(_project(body))
        elif self.last == "resumo":
            p["resumo"] += f"\n{body}"
        elif self.last == "certificacoes":
            p["certificacoes"].extend(_by_semicolon(body))
        else:
            self.others.append(re.sub(rf"^{OTHER_LABEL}\s*:?\s*", "", no_ph, count=1, flags=re.IGNORECASE))

    def read_outras(self, _values: list[str], full: list[str], _no_ph: str, _original: str) -> None:
        if full:
            self.others.append(" | ".join(full))

    def read_contatos(self, values: list[str], full: list[str], no_ph: str, original: str) -> None:
        if len(values) > 1:
            self.add_contact(values[0], " | ".join(v for v in values[1:] if v), original)
        elif full:
            self.add_other(no_ph)

    def read_resumo(self, _values: list[str], full: list[str], _no_ph: str, _original: str) -> None:
        r = " | ".join(full)
        if r:
            self.p["resumo"] = f"{self.p['resumo']}\n{r}" if self.p["resumo"] else r

    def read_skills(self, _values: list[str], full: list[str], _no_ph: str, _original: str) -> None:
        if len(full) == 1:
            self.p["skills"].append({"categoria": "", "itens": full[0]})
        elif full:
            category = re.sub(r"\s*\([^)]*etc\.?\)\s*$", "", full[0], flags=re.IGNORECASE).strip()
            self.p["skills"].append({"categoria": category, "itens": " | ".join(full[1:])})

    def read_experiencias(self, values: list[str], _full: list[str], _no_ph: str, _original: str) -> None:
        _experience(self.p, values, self.in_lines)

    def read_formacao(self, values: list[str], full: list[str], _no_ph: str, _original: str) -> None:
        found, loose, any_label = _labels(full)
        if any_label:
            self.p["formacao"].append(
                {
                    "curso": found.get("curso", " | ".join(loose)),
                    "instituicao": found.get("instituicao", ""),
                    "periodo": found.get("periodo", ""),
                    "status": found.get("situacao", found.get("status", "")),
                }
            )
        elif len(full) == 1:
            self.p["formacao"].extend(map(_education, _by_semicolon(full[0])))
        elif full:
            # positional: course (status), institution, period, notes…
            f = _education(values[0])
            f["instituicao"] = values[1]
            f["periodo"] = next(iter(values[2:]), "")
            notes = values[3:]
            if notes and notes[0]:
                joined = " | ".join(notes)
                f["status"] = f"{f['status']}; {joined}" if f["status"] else " | ".join(v for v in notes if v)
            self.p["formacao"].append(f)

    def read_certificacoes(self, _values: list[str], full: list[str], _no_ph: str, _original: str) -> None:
        for c in full:
            self.p["certificacoes"].extend(_by_semicolon(c))

    def read_idiomas(self, _values: list[str], full: list[str], _no_ph: str, _original: str) -> None:
        found, loose, any_label = _labels(full)
        if any_label:
            self.p["idiomas"].append({"idioma": " | ".join(loose), "nivel": found.get("nivel", "")})
            return
        for c in full:
            self.p["idiomas"].extend(_language(i) for i in re.split(r"\s*[;,]\s*|\s+e\s+", c) if i)

    def read_projetos(self, _values: list[str], full: list[str], _no_ph: str, _original: str) -> None:
        found, loose, any_label = _labels(full)
        if any_label:
            self.p["projetos"].append(
                {
                    "nome": found.get("nome", ""),
                    "descricao": found.get("descricao", " | ".join(loose)),
                    "link": found.get("link", ""),
                }
            )
        elif len(full) == 1:
            self.p["projetos"].append(_project(full[0]))
        elif full:
            link = next((c for c in full if URL.search(c) and not re.search(r"\s", c)), "")
            rest = [c for c in full if c != link]
            self.p["projetos"].append(
                {"nome": rest[0] if rest else "", "descricao": " | ".join(rest[1:]), "link": link}
            )

    def done(self) -> Profile:
        # "a; b; c" on one line (spreadsheet): one achievement per sentence; one per line stays as written
        for e in self.p["experiencias"]:
            if id(e) not in self.in_lines:
                e["conquistas"] = [x for c in e["conquistas"] for x in _by_semicolon(c)]
        self.p["preferencias_texto"] = "\n".join(self.others)
        return self.p


PERIOD_MAX_LENGTH = 40


def _experience(p: Profile, values: list[str], in_lines: set[int]) -> None:
    found, loose, any_label = _labels([v for v in values if v])
    if any_label and "empresa" not in found and "cargo" not in found and loose:
        # "Experiência | Beta | Dev | 2020 | Local: Recife": positional with some labels
        _experience(p, loose, in_lines)
        e = p["experiencias"][-1]
        e["local"] = found.get("local", e["local"])
        e["periodo"] = found.get("periodo", e["periodo"])
        return
    if any_label:
        p["experiencias"].append(
            {
                "empresa": found.get("empresa", ""),
                "cargo": found.get("cargo", ""),
                "periodo": found.get("periodo", ""),
                "local": found.get("local", ""),
                "conquistas": loose,
            }
        )
        return
    # positional: [company|role, role|company, period, achievements…]
    a, b, third = [*values, "", "", ""][:3]
    rest = values[3:]
    # without a recognizable period the 3rd field is already an achievement
    is_period = PERIOD.search(third) is not None and len(third) <= PERIOD_MAX_LENGTH
    period = third if is_period else ""
    achievements = [x for x in (rest if is_period else [third, *rest]) if x]
    previous = p["experiencias"][-1] if p["experiencias"] else None
    # "Experiência | Unimed | | | another achievement": continues the previous experience
    if (
        previous is not None
        and not b
        and not period
        and achievements
        and (not a or a in (previous["empresa"], previous["cargo"]))
    ):
        previous["conquistas"].extend(achievements)
        in_lines.add(id(previous))
        return
    company, role = (b, a) if looks_like_role(a) and not looks_like_role(b) else (a, b)
    p["experiencias"].append(
        {"empresa": company, "cargo": role, "periodo": period, "local": "", "conquistas": achievements}
    )
