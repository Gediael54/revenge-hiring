"""Job fields without an LLM: work mode, seniority, salary, contract, health plan, benefits, activities,
requirements, language, track ("frente") and application deadline, from the job title, description and
extras.

Values that end up on screen ("Remoto", "Não informado", ...) stay in Portuguese: they are the contract of the
"vagas" table and of the Claude path (enriquecer.SCHEMA).
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, TypedDict

from app.modules.rules import Catalog, Doc, clean_item, cut, key, plain, sentences, skill_key, strip_version

from .posting import JobPosting, work_mode_of

NOT_INFORMED = "Não informado"
REMOTE, HYBRID, ONSITE = "Remoto", "Híbrido", "Presencial"
MAX_FIELD = 900  # characters for activities, requirements and benefits
MAX_NICE = 300  # characters for the nice-to-haves appended to the requirements
MAX_REQUIREMENTS_WITH_NICE = MAX_FIELD - 200  # the requirements leave room for the nice-to-haves
MAX_SENTENCE = 400  # a longer "sentence" is a paragraph, not an item
MAX_BENEFIT_SENTENCE = 300
MAX_HEADER = 70  # a line this short can be a section header on its own
MAX_INLINE_HEADER = 400  # "Requisitos: Python, SQL" up to this length is a header with its content
FEW_LINES = 3  # a description with fewer line breaks may have its headers inline
SENIOR_YEARS, MID_YEARS = 5, 3  # years of experience asked -> Sênior / Pleno (fewer: Júnior)
YEARLY_FROM = 60000  # a BRL amount without a period from this value up is a yearly salary
THOUSANDS = 3  # digits of a thousands group ("12.000")

# ------------------------------------------------------------------ section headers (matched on plain text)
_HEADERS = {
    "activities": (
        r"responsabilidades( e atribuicoes)?|principais responsabilidades|atribuicoes"
        r"|atividades( e responsabilidades)?"
        r"|principais atividades|o que (voce|vc) (vai|ira) fazer|o que voce fara"
        r"|suas (principais )?(responsabilidades|atividades|atribuicoes)"
        r"|seus desafios|desafios|no dia a dia|seu dia a dia|what you( ?'| wi)ll do|what you will be doing"
        r"|responsibilities"
        r"|your responsibilities|key responsibilities|day to day|day-to-day|in this role,? you will"
        r"|your mission|what you'?ll be doing"
    ),
    "role": (
        r"sobre a vaga|a vaga|descricao da vaga|about the role|the role|job description"
        r"|about the job|your role"
    ),
    "requirements": (
        r"requisitos( e qualificacoes| obrigatorios| tecnicos| necessarios)?|qualificacoes( necessarias)?"
        r"|pre-?requisitos"
        r"|o que (voce precisa ter|precisamos|esperamos de voce|buscamos|procuramos)|o que esperamos"
        r"|quem (voce e|buscamos|procuramos)"
        r"|perfil( desejado| da vaga| profissional)?|conhecimentos( necessarios| obrigatorios| tecnicos)?"
        r"|competencias( tecnicas)?"
        r"|requirements|requisites|qualifications|(basic|minimum|required) qualifications|what you( ?'"
        r"| wi)ll need"
        r"|what we('re| are) looking for|what you bring|who you are|about you|must[- ]haves?"
        r"|skills( and experience)?"
    ),
    "nice": (
        r"diferenciais|desejaveis?|requisitos desejaveis|sera um diferencial|sera um plus|plus"
        r"|nice[- ]to[- ]haves?"
        r"|bonus points|preferred qualifications|good to have|it'?s a plus|extra points"
    ),
    "benefits": (
        r"beneficios|nossos beneficios|o que oferecemos|oferecemos|vantagens|remuneracao e beneficios"
        r"|benefits"
        r"|perks( and benefits)?|what we offer|compensation and benefits|why join us|why work with us"
    ),
    "other": (
        r"sobre (nos|a empresa|o time|a equipe)|quem somos|about (us|the company|the team)"
        r"|etapas( do processo)?"
        r"|processo seletivo|hiring process|our values|nossos valores|informacoes adicionais"
        r"|additional information"
        r"|local de trabalho|modelo de trabalho|modelo de contratacao|faixa salarial|salario|remuneracao"
        r"|compensation|salary( range)?"
        r"|pay range|equal opportunity.*"
    ),
}
_HEADER_ONLY = {k: re.compile(rf"^(?:{v})\s*[:\-–]?$") for k, v in _HEADERS.items()}  # noqa: RUF001
_HEADER_INLINE = {k: re.compile(rf"^(?:{v})\s*:\s*(.+)$") for k, v in _HEADERS.items()}
_ALL_HEADERS = "|".join(f"(?:{v})" for v in _HEADERS.values())
# "...valores. Requisitos: Python" in a single-line description: break the line before the header
_INLINE_SPLIT = re.compile(rf"(?<=[.!?])\s+(?=(?:{_ALL_HEADERS})\s*:)", re.I)


def _header_text(line: str) -> str:
    return plain(re.sub(r"^[#*_\s>]+|[*_\s]+$", "", clean_item(line)))


def split_sections(description: str) -> dict[str, list[str]]:
    """Description lines grouped by section ('intro' before the first header). Header lines are dropped."""
    text = description or ""
    if text.count("\n") < FEW_LINES:
        text = _break_inline_headers(text)
    sections: dict[str, list[str]] = {"intro": []}
    current = "intro"
    for line in text.splitlines():
        if not line.strip():
            continue
        h = _header_text(line)
        if len(h) <= MAX_HEADER:
            kind = next((k for k, rx in _HEADER_ONLY.items() if rx.match(h)), None)
            if kind:
                current = kind
                sections.setdefault(kind, [])
                continue
        if len(h) <= MAX_INLINE_HEADER:
            kind = next((k for k, rx in _HEADER_INLINE.items() if rx.match(h)), None)
            if kind:
                current = kind
                sections.setdefault(kind, []).append(line.split(":", 1)[1].strip())
                continue
        sections[current].append(line)
    return sections


def _break_inline_headers(text: str) -> str:
    """Put a line break before headers written inline ("... valores. Requisitos: Python ...")."""
    # one base character per original character, so match positions map back to the original text
    base = "".join(unicodedata.normalize("NFKD", c)[0] for c in text)
    for m in reversed(list(_INLINE_SPLIT.finditer(base))):
        text = text[: m.start()] + "\n" + text[m.end() :]
    return text


def _items(lines: list[str]) -> list[str]:
    """Section lines -> items: bullets stripped, long lines split into sentences."""
    return [s.rstrip(".;") for s in sentences("\n".join(lines))]


def _join(items: list[str], limit: int = MAX_FIELD) -> str:
    out: list[str] = []
    size = 0
    for it in items:
        if size + len(it) + 2 > limit:
            if not out:
                out.append(cut(it, limit))
            break
        out.append(it)
        size += len(it) + 2
    return "; ".join(out)


# ------------------------------------------------------------------ work mode
_HYBRID = re.compile(
    r"hibrid|hybrid|\b[1-4]\s*(x|vezes|dias?)\s*(por|na|a|ao)?\s*semana|\b[1-4]\s*(days?|times)\s*(a"
    r"|per)\s*week"
    r"|dias presenciais|in-office days"
)
# "remoto ou híbrido": the person chooses, so a remote job stays remote
_EITHER = re.compile(
    r"remot\w*(\s+(ou|or)\s+|\s*/\s*)h[iy]brid\w*|h[iy]brid\w*(\s+(ou|or)\s+|\s*/\s*)remot\w*"
)
_NOT_REMOTE = re.compile(r"(nao|not)\s+(e\s+|sera\s+|is\s+|a\s+)?(100%\s*)?remot")
_REMOTE = re.compile(
    r"100\s*%\s*remot|totalmente remot|fully remote|remote[- ]first|trabalho remoto|modelo remoto|vaga remota"
    r"|home[- ]?office|work from home|anywhere|teletrabalho|\bremot[oa]s?\b|\bremote\b"
)
_ONSITE = re.compile(r"presencial|on-?site|in-?office|no escritorio|in the office|100% no local")


def work_mode(job: JobPosting, text: str) -> tuple[str, bool]:
    """(Remoto/Híbrido/Presencial, stated). The source's own field wins, except a 'remote' job whose text asks
    for office days, which is hybrid. Nothing stated -> ('Não informado', False)."""
    p = _EITHER.sub("remoto", plain(text))
    source = work_mode_of(job.work_mode)
    if source == REMOTE and _HYBRID.search(p):
        return HYBRID, True
    if source:
        return source, True
    # checked in this order: "2 dias por semana" beats "remoto", "não é remoto" beats "remoto"
    for pattern, mode in ((_HYBRID, HYBRID), (_NOT_REMOTE, ONSITE), (_REMOTE, REMOTE), (_ONSITE, ONSITE)):
        if pattern.search(p):
            return mode, True
    from_location = work_mode_of(job.location)
    return (from_location, True) if from_location else (NOT_INFORMED, False)


# ------------------------------------------------------------------ seniority
LEVELS = ["Estágio", "Júnior", "Pleno", "Sênior", "Especialista"]
_LEVEL_WORDS = [
    ("Estágio", r"estagi|\bintern\b|internship"),
    ("Júnior", r"\bjunior\b|\bjr\b|entry[- ]level|\bassociate\b"),
    ("Pleno", r"\bpleno\b|\bpl\b(?!/)|mid[- ]?level|\bintermediate\b"),
    ("Sênior", r"\bsenior\b|\bsr\b"),
    (
        "Especialista",
        r"especialista|specialist|\bstaff\b|\bprincipal\b|\blead\b|tech lead|lider tecnico|\bexpert\b",
    ),
]
_ROMAN = {"I": "Júnior", "II": "Pleno", "III": "Sênior", "IV": "Especialista"}
_ROMAN_RX = re.compile(r"(?<![A-Za-z0-9])(IV|III|II|I)(?![A-Za-z0-9])")
_LEVEL_LABEL = re.compile(
    r"(?:nivel|senioridade|seniority|level)\s*:?\s*(junior|jr|pleno|senior|sr|especialista|staff|estagio)"
)
_YEARS = re.compile(
    r"(\d{1,2})\s*\+?\s*(?:anos?|years?)[^.\n]{0,40}?(?:experiencia|experience)"
    r"|(?:experiencia|experience)[^.\n]{0,30}?(\d{1,2})\s*\+?\s*(?:anos?|years?)"
)


def _levels_in(text: str) -> list[str]:
    p = plain(text)
    return [name for name, rx in _LEVEL_WORDS if re.search(rx, p)]


def seniority(job: JobPosting, text: str) -> str:
    """From the title (words and I/II/III), then the source's field, an explicit 'Nível: X' in the text, and
    finally the years of experience asked (5+ Sênior, 3-4 Pleno, less Júnior)."""
    found = set(_levels_in(job.title))
    found |= {_ROMAN[m.group(1)] for m in _ROMAN_RX.finditer(job.title)}
    if not found and job.extra.get("senioridade"):
        found = set(_levels_in(_text(job.extra["senioridade"])))
    if not found:
        m = _LEVEL_LABEL.search(plain(text))
        if m:
            found = set(_levels_in(m.group(1)))
    if found:
        return "/".join(lv for lv in LEVELS if lv in found)
    m = _YEARS.search(plain(text))
    if m:
        years = int(m.group(1) or m.group(2))
        return "Sênior" if years >= SENIOR_YEARS else "Pleno" if years >= MID_YEARS else "Júnior"
    return NOT_INFORMED


# ------------------------------------------------------------------ salary
@dataclass
class Salary:
    text: str = NOT_INFORMED
    currency: str = ""  # BRL, USD, EUR
    low: float | None = None
    high: float | None = None
    period: str = ""  # month, year, hour or '' when the job does not say

    def monthly_brl_high(self) -> float | None:
        """Highest monthly value in BRL, for the minimum-salary check; None when unknown or not
        BRL/monthly."""
        if self.currency != "BRL" or self.high is None or self.period == "hour":
            return None
        if self.period == "year" or (not self.period and self.high >= YEARLY_FROM):
            return self.high / 12
        return self.high


_CURRENCY = r"(R\$|US\$|U\$|USD|BRL|EUR|€|\$)"
_NUMBER = r"(\d{1,3}(?:[.,\s]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d+)?)\s*(k|mil)?(?![\w])"
_PERIOD = (
    r"(?:\s*(?:/|por|per|ao|a|an?)\s*(m[eê]s|month|mo|ano|year|yr|hora|hour|h)\b"
    r"|\s*(mensal|mensais|monthly|anual|annual|yearly|per annum|hourly))?"
)
_SALARY = re.compile(
    rf"{_CURRENCY}\s*{_NUMBER}"
    rf"(?:\s*(?:-|–|—|a|até|to|e)\s*{_CURRENCY}?\s*{_NUMBER})?{_PERIOD}",  # noqa: RUF001
    re.I,
)
_LABELED = re.compile(
    rf"(?:sal[aá]rio|remunera[cç][aã]o|salary|compensation|pay range)\s*(?:de|:)?\s*:?\s*{_NUMBER}"
    rf"(?:\s*(?:-|–|a|até|to)\s*{_NUMBER})?{_PERIOD}",  # noqa: RUF001
    re.I,
)
_TO_AGREE = re.compile(
    r"a combinar|compativel com o mercado|negociavel|negotiable|competitive salary|salario competitivo"
)
_BENEFIT_WORDS = re.compile(
    r"\bvale\b|auxilio|\bvr\b|\bva\b|bonus|allowance|stipend|reembolso|subsidio|gympass|wellhub"
    r"|ajuda de custo|\bplr\b"
)
_SALARY_WORDS = re.compile(r"salario|remuneracao|salary|compensation|faixa|pay range|bolsa")


def _number(raw: str, mult: str | None) -> float:
    s = raw.replace(" ", "")
    if "." in s and "," in s:
        dec = "." if s.rfind(".") > s.rfind(",") else ","
        s = s.replace("," if dec == "." else ".", "").replace(dec, ".")
    elif "." in s or "," in s:
        sep = "." if "." in s else ","
        groups = s.split(sep)
        s = "".join(groups) if all(len(g) == THOUSANDS for g in groups[1:]) else s.replace(sep, ".")
    value = float(s)
    if mult and mult.lower() in ("k", "mil"):
        value *= 1000
    return value


def _period(m: re.Match[str], first: int) -> str:
    unit = plain(m.group(first) or m.group(first + 1) or "")
    if unit.startswith(("mes", "month", "mo", "mensa")):
        return "month"
    if unit.startswith(("ano", "year", "yr", "anua", "annual", "per annum")):
        return "year"
    if unit.startswith(("hora", "hour", "h")):
        return "hour"
    return ""


def _currency(symbol: str, language_hint: str) -> str:
    s = symbol.upper()
    if s in ("R$", "BRL"):
        return "BRL"
    if s in ("€", "EUR"):
        return "EUR"
    if s == "$" and language_hint == "pt":
        return "BRL"  # "$ 8.000" in a Portuguese job is almost always reais
    return "USD"


def salary(job: JobPosting, text: str, language: str) -> Salary:
    """First salary in the job that is not a benefit amount ("R$ 500 de auxílio home office" is skipped)."""
    sources = [_text(job.extra.get("remuneracao")), text]
    for src in sources:
        if not src:
            continue
        for line in src.splitlines():
            p = plain(line)
            if _BENEFIT_WORDS.search(p) and not _SALARY_WORDS.search(p):
                continue
            m = _SALARY.search(line)
            if m:
                low = _number(m.group(2), m.group(3))
                high = _number(m.group(5), m.group(6)) if m.group(5) else low
                return Salary(
                    re.sub(r"\s+", " ", m.group(0)).strip(),
                    _currency(m.group(1), language),
                    min(low, high),
                    max(low, high),
                    _period(m, 7),
                )
            m = _LABELED.search(line)
            if m:
                low = _number(m.group(1), m.group(2))
                high = _number(m.group(3), m.group(4)) if m.group(3) else low
                cur = "BRL" if language == "pt" else "USD"
                return Salary(
                    re.sub(r"\s+", " ", m.group(0)).strip(),
                    cur,
                    min(low, high),
                    max(low, high),
                    _period(m, 5),
                )
    return Salary()


# ------------------------------------------------------------------ contract, health plan, benefits, status
_CONTRACTS = [
    ("CLT", r"\bclt\b|efetivo"),
    ("PJ", r"\bpj\b|pessoa juridica|\bcontractor\b|prestacao de servicos"),
    ("Cooperado", r"cooperad"),
    ("Estágio", r"contrato de estagio|vaga de estagio|bolsa[- ]estagio|\binternship\b"),
]


def contract(job: JobPosting, text: str) -> str:
    """CLT, PJ, Cooperado, Estágio, or several joined by ' ou '."""
    p = plain(f"{_text(job.extra.get('contrato'))}\n{job.title}\n{text}")
    found = [name for name, rx in _CONTRACTS if re.search(rx, p)]
    if not found and re.search(r"estagi", plain(job.title)):
        found = ["Estágio"]
    return " ou ".join(found) or NOT_INFORMED


_HEALTH = re.compile(
    r"plano de saude|assistencia medica|plano medico|convenio medico|seguro saude|health insurance"
    r"|medical insurance"
    r"|health plan|medical,? dental|health coverage|healthcare|medical coverage|plano de saude e odontologico"
)
_NO_HEALTH = re.compile(r"(sem|nao oferece|nao oferecemos|no) (plano de saude|health insurance)")


def health_plan(text: str) -> str:
    p = plain(text)
    if _NO_HEALTH.search(p):
        return "Não"
    return "Sim" if _HEALTH.search(p) else NOT_INFORMED


_BENEFIT_LINE = re.compile(
    r"plano de saude|plano odontologico|assistencia medica|vale[- ](refeicao|alimentacao|transporte)|\bvr\b"
    r"|\bva\b"
    r"|gympass|wellhub|totalpass|\bplr\b|participacao nos lucros|seguro de vida|auxilio|day off"
    r"|folga no aniversario"
    r"|health insurance|dental|life insurance|stock options|equity|401k|paid time off|\bpto\b|meal allowance"
    r"|home office allowance|learning budget|bonus|ferias remuneradas|licenca (maternidade|paternidade)"
    r"|parental leave"
)


def benefits(job: JobPosting, sections: dict[str, list[str]], text: str) -> str:
    items = _items(sections.get("benefits", []))
    if not items:
        items = [
            s.rstrip(".;")
            for s in sentences(text)
            if _BENEFIT_LINE.search(plain(s)) and len(s) <= MAX_BENEFIT_SENTENCE
        ]
    extra = _text(job.extra.get("beneficios"))
    if extra:
        items = [*_items([extra]), *items]
    items = list(dict.fromkeys(i for i in items if i))
    return _join(items) or NOT_INFORMED


_CLOSED = re.compile(
    r"vaga (encerrada|fechada|preenchida)|esta vaga (nao esta mais disponivel|foi encerrada)"
    r"|nao estamos mais aceitando"
    r"|inscricoes encerradas|no longer accepting applications|position has been filled"
    r"|job is no longer available"
    r"|this job (has )?(expired|closed)|this position is closed"
)
_ABROAD_ONLY = re.compile(
    r"(must|need to|required to|should) (be )?(based|located|reside|live|residing) in (the )?"
    r"(us|u\.s\.|usa|united states|uk|united kingdom|europe|eu|canada|germany|india)\b"
    r"|\b(us|usa|u\.s\.|uk|eu) only\b|(authorized|eligible|authorization) to work in the (us|u\.s\."
    r"|united states|uk)"
    r"|(us|u\.s\.) citizens? only|security clearance"
)


def is_closed(text: str) -> bool:
    return bool(_CLOSED.search(plain(text)))


def abroad_only(text: str) -> bool:
    """The job states that candidates must live outside Brazil (US/UK/EU work authorization, 'US only')."""
    return bool(_ABROAD_ONLY.search(plain(text)))


# ------------------------------------------------------------------ language, deadline
_PT_WORDS = set(
    "de da do das dos que para com uma um em na no nas nos por voce nossa nosso nossos sera como mais ou sao "
    "seu sua experiencia conhecimento conhecimentos vaga trabalho equipe empresa desenvolvimento atuar "
    "buscamos".split()
)
_EN_WORDS = set(
    "the and to of in for with you we our is are will on as be your this experience team work role or "
    "skills building looking have who what about strong".split()
)


def language(text: str) -> str:
    """'en' when English stopwords outnumber Portuguese ones; 'pt' otherwise (including empty text)."""
    words = re.findall(r"[a-z]+", plain(text))
    pt = sum(w in _PT_WORDS for w in words)
    en = sum(w in _EN_WORDS for w in words)
    return "en" if en > pt else "pt"


_DEADLINE = re.compile(
    r"(?:inscri[cç][oõ]es|candidaturas?|prazo|apply by|applications? (?:close|deadline)|deadline)"
    r"[^\n.]{0,40}?(\d{1,2}/\d{1,2}(?:/\d{2,4})?|\d{1,2} de [a-zç]+(?: de \d{4})?"
    r"|[A-Z][a-z]+ \d{1,2},? \d{4})",
    re.I,
)


def deadline(job: JobPosting, text: str) -> str:
    if job.extra.get("prazo"):
        return _text(job.extra["prazo"])
    m = _DEADLINE.search(text)
    return m.group(1) if m else ""


# ------------------------------------------------------------------ activities and requirements
_REQUIREMENT_CUE = re.compile(
    r"experiencia (com|em|de|solida)|conhecimento (em|de)|dominio (de|em)|vivencia|familiaridade|formacao"
    r"|graduacao"
    r"|experience (with|in)|proficien|knowledge of|familiar(ity)? with|years of|anos de|degree in"
    r"|solid understanding"
    r"|hands-on|strong (skills|background)"
)


def activities_and_requirements(
    job: JobPosting, sections: dict[str, list[str]], text: str
) -> tuple[str, str]:
    """Activities from the activities section (or 'about the role'); requirements from the requirements
    section, with the nice-to-haves after 'Diferenciais:'. Without sections: first sentences /
    requirement-like sentences."""
    acts = _items(sections.get("activities") or sections.get("role") or [])
    reqs = _items(sections.get("requirements", []))
    nice = _items(sections.get("nice", []))
    extra_req = _text(job.extra.get("criterios")) or _text(job.extra.get("skills"))
    if extra_req and not reqs:
        reqs = _items([extra_req])
    if not reqs and not acts:
        all_sentences = [s.rstrip(".;") for s in sentences(text) if len(s) <= MAX_SENTENCE]
        reqs = [s for s in all_sentences if _REQUIREMENT_CUE.search(plain(s))]
        acts = [s for s in all_sentences if s not in reqs][:4]
    requirements = _join(reqs, MAX_REQUIREMENTS_WITH_NICE if nice else MAX_FIELD)
    if nice:
        requirements = (
            f"{requirements}; Diferenciais: {_join(nice, MAX_NICE)}"
            if requirements
            else f"Diferenciais: {_join(nice, MAX_NICE)}"
        )
    return _join(acts) or NOT_INFORMED, requirements or NOT_INFORMED


# ------------------------------------------------------------------ everything together
def _text(value: object) -> str:
    if isinstance(value, (list, tuple)):
        return "; ".join(str(v) for v in value if v)
    return str(value or "").strip()


class JobContract(TypedDict):
    """The fields as the "vagas" table and the Claude path name them (enriquecer.SCHEMA)."""

    titulo: str
    empresa: str
    tipo: str
    localizacao: str
    senioridade: str
    salario: str
    contrato: str
    plano_saude: str
    beneficios: str
    atividades: str
    requisitos: str
    idioma: str
    frente: str
    vaga_aberta: bool


@dataclass
class ExtractedJob:
    title: str
    company: str
    work_mode: str
    work_mode_stated: bool
    location: str
    seniority: str
    salary: Salary
    contract: str
    health_plan: str
    benefits: str
    activities: str
    requirements: str
    language: str
    track: str
    deadline: str
    is_open: bool
    abroad_only: bool
    extra: Mapping[str, Any] = field(default_factory=dict)

    def as_contract(self) -> JobContract:
        """The fields with the keys of enriquecer.SCHEMA (what the rest of the pipeline reads)."""
        activities = self.activities
        if self.deadline:
            note = f"Prazo de inscrição: {self.deadline}"
            activities = note if activities == NOT_INFORMED else f"{activities}; {note}"
        return {
            "titulo": self.title,
            "empresa": self.company,
            "tipo": self.work_mode,
            "localizacao": self.location,
            "senioridade": self.seniority,
            "salario": self.salary.text,
            "contrato": self.contract,
            "plano_saude": self.health_plan,
            "beneficios": self.benefits,
            "atividades": activities,
            "requisitos": self.requirements,
            "idioma": self.language,
            "frente": self.track,
            "vaga_aberta": self.is_open,
        }


def full_text(job: JobPosting) -> str:
    extras = "\n".join(
        _text(job.extra.get(k))
        for k in ("remuneracao", "beneficios", "contrato", "senioridade")
        if job.extra.get(k)
    )
    return "\n".join(x for x in (job.title, job.description or "", extras) if x)


def extract_fields(job: JobPosting, catalog: Catalog) -> ExtractedJob:
    text = full_text(job)
    sections = split_sections(job.description or "")
    lang = language(job.description or job.title)
    mode, stated = work_mode(job, text)
    acts, reqs = activities_and_requirements(job, sections, job.description or "")
    contract_ = contract(job, job.description or "")
    location = job.location.strip() or NOT_INFORMED
    if contract_ != NOT_INFORMED:
        location = f"{location} · {contract_}"
    return ExtractedJob(
        title=job.title,
        company=job.company,
        work_mode=mode,
        work_mode_stated=stated,
        location=location,
        seniority=seniority(job, job.description or ""),
        salary=salary(job, job.description or "", lang),
        contract=contract_,
        health_plan=health_plan(text),
        benefits=benefits(job, sections, job.description or ""),
        activities=acts,
        requirements=reqs,
        language=lang,
        track=catalog.track_of(job.title, job.description or ""),
        deadline=deadline(job, text),
        is_open=not is_closed(text),
        abroad_only=abroad_only(text),
        extra=dict(job.extra),
    )


# ------------------------------------------------------------------ skills the job asks for
MAX_JOB_SKILLS = 25

# Upper-case words and capitalized words that look like tech names but are not skills.
_NOT_SKILLS = {
    plain(w)
    for w in (
        "CLT PJ VR VA PLR RH TI PCD PCDs CEO CTO CFO LTDA SA EUA USA US UK EU BR SP RJ PE MG RS PR SC UTC "
        "GMT OU AND OR "
        "IA AI ML BI QA UX UI PO PM HR OKR OKRs KPI TBD ASAP CV CVs IAs FAQ NDA LGBTQIA LGBTQIA+ ESG ONG "
        "CNPJ CPF "
        "Brasil Brazil Latin America América Latina LATAM Mexico México Colombia Colômbia Argentina Chile "
        "Europa Europe "
        "São Paulo Rio Janeiro Recife Curitiba Porto Alegre Florianópolis Belo Horizonte Campinas Brasília "
        "Inglês English Português Portuguese Espanhol Spanish "
        "Janeiro Fevereiro Março Abril Maio Junho Julho Agosto Setembro Outubro Novembro Dezembro January "
        "February March "
        "April May June July August September October November December Monday Friday "
        "Produto Product Engenharia Engineering Dados Data Negócio Negócios Business Time Team Cliente "
        "Clientes Customer "
        "Customers Marketing Vendas Sales Finanças Finance Saúde Health Tecnologia Technology Software "
        "Plataforma Platform "
        "Developer Developers Engineer Engineers Desenvolvedor Desenvolvedora Engenheiro Engenheira Analista "
        "Analyst "
        "Pleno Sênior Senior Júnior Junior Staff Lead Especialista Specialist Remoto Remote Híbrido Hybrid "
        "Presencial "
        "Você Nós We You Our Nossa Nosso The This Somos Buscamos Diferenciais Requisitos Responsabilidades "
        "Benefícios "
        "Experiência Experience Conhecimento Knowledge Vivência Desejável Atividades"
    ).split()
}
_ACRONYM = re.compile(r"(?<![\w.#+/])([A-Z][A-Z0-9]{1,5}(?:/[A-Z]{2,5})?)(?![\w#+/])")
_CAMEL = re.compile(
    r"(?<![\w.])([a-z]+[A-Z][A-Za-z0-9]*|[A-Z][a-z]+[A-Z][A-Za-z0-9]*|[A-Z]{2,}[a-z]+[A-Za-z0-9]*)(?![\w])"
)
_SPECIAL = re.compile(r"(?<![\w.])(\.NET|C\+\+|C#|F#|[A-Za-z]+\.js)(?![\w])")
# capitalized word after a list separator or a connector ("com Terraform", ", Snowflake", "e Grafana")
_CAPWORD = re.compile(
    r"(?:[,;(/]\s*|\b(?:com|em|de|e|ou|with|in|using|and|or|like|como)\s)([A-Z][a-z]{2,}[a-z0-9]*)(?![\w])"
)
_SUFFIX = re.compile(r" ([A-Z][A-Za-z]+)(?![\w])")
_VERSION_AFTER = re.compile(r" \d+(?:\.\d+)*(?![\w%+])(?!\s*(?:anos?|years?|meses|months?|dias|days|x\b))")


def _free(span: tuple[int, int], taken: list[tuple[int, int]]) -> bool:
    return all(span[1] <= s or span[0] >= e for s, e in taken)


def _extend(text: str, end: int, catalog: Catalog) -> int:
    """Grow a catalog match with a version ('Java 17') or one product word ('dbt Cloud', 'SQL Server')."""
    m = _VERSION_AFTER.match(text, end)
    if m:
        return m.end()
    m = _SUFFIX.match(text, end)
    if m and plain(m.group(1)) not in _NOT_SKILLS and key(m.group(1)) not in catalog.vocabulary:
        return m.end()
    return end


def _skills_in(text: str, catalog: Catalog, blocked: set[str], loose: bool) -> list[tuple[int, str]]:
    """(position, wording) of the skills in one piece of text. `loose` also accepts capitalized words and
    catalog-match extensions (used in sections, not in the title)."""
    doc = Doc(text)
    found: list[tuple[int, str]] = []
    taken: list[tuple[int, int]] = []
    # catalog first, longest keys first, so "Spring Boot" wins over "Spring"
    for k, display in sorted(catalog.vocabulary.items(), key=lambda kv: -len(kv[0])):
        first = True
        for span in doc.spans(k, display):
            if not _free(span, taken):
                continue
            end = _extend(text, span[1], catalog) if loose else span[1]
            taken.append((span[0], end))  # every occurrence is taken; the first one is reported
            if first:
                found.append((span[0], text[span[0] : end]))
                first = False
    patterns = [_SPECIAL, _CAMEL, _ACRONYM] + ([_CAPWORD] if loose else [])
    for rx in patterns:
        for m in rx.finditer(text):
            word = m.group(1)
            span = m.span(1)
            if plain(word) in _NOT_SKILLS or plain(word) in blocked or not _free(span, taken):
                continue
            end = m.end(1)
            v = _VERSION_AFTER.match(text, end)
            if v and loose:
                end = v.end()
            taken.append((span[0], end))
            found.append((span[0], text[span[0] : end]))
    return sorted(found)


def job_skills(job: JobPosting, catalog: Catalog) -> list[str]:
    """Skills, technologies and practices the job asks for, in the job's own wording ('Java 17', 'dbt Cloud',
    'pipelines de dados'), without repeats (synonyms and versions collapse), most important first: title,
    requirements, activities, then nice-to-haves. Benefits and company sections are ignored."""
    sections = split_sections(job.description or "")
    blocked = {plain(w) for w in re.findall(r"\w+", job.company or "")}
    requirements = sections.get("requirements") or []
    extra = _text(job.extra.get("criterios")) or _text(job.extra.get("skills"))
    if extra:
        requirements = [*requirements, extra]
    sources = [
        (job.title, False),
        ("\n".join(requirements), True),
        ("\n".join(sections.get("activities") or sections.get("role") or []), True),
        ("\n".join(sections.get("nice") or []), True),
    ]
    if not any(t for t, _ in sources[1:]):
        sources.append((job.description or "", True))  # no sections: the whole description
    out: dict[str, str] = {}
    for text, loose in sources:
        for _, found in _skills_in(text, catalog, blocked, loose):
            k, wording = skill_key(found), found.strip()
            if k not in out:
                out[k] = wording
            elif out[k] == strip_version(wording):
                out[k] = (
                    wording  # "Java" in the title, "Java 17" in the requirements: keep the precise wording
                )
    return list(out.values())[:MAX_JOB_SKILLS]
