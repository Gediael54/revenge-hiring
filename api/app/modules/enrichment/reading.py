"""One call to Claude for a job: whether it matches, its fields, the "about me" and the resume's content."""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from app.modules.collection import JobAd
from app.shared.claude import claude_json

RESUME_SKILL = Path(__file__).with_name("resume_skill.md").read_text(encoding="utf-8")
# less than this and the source sent too little of the job to write for it
SHORT = 600
EXTRAS = ("criterios", "prazo", "remuneracao", "beneficios", "senioridade", "contrato", "skills")
WRITTEN = {"sobre_mim", "curriculo"}
READ = ("titulo", "empresa", "idioma", "frente", "senioridade", "requisitos", "atividades")

_text = {"type": "string"}
_texts = {"type": "array", "items": _text}

RESUME_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "nome": _text,
        "subtitulo": _text,
        "contatos": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"texto": _text, "url": _text},
                "required": ["texto"],
            },
        },
        "resumo": _text,
        "competencias": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"categoria": _text, "itens": _text},
                "required": ["categoria", "itens"],
            },
        },
        "experiencias": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "cargo": _text,
                    "empresa": _text,
                    "periodo": _text,
                    "local": _text,
                    "topicos": _texts,
                },
                "required": ["cargo", "empresa", "periodo", "topicos"],
            },
        },
        "projetos": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"nome": _text, "descricao": _text},
                "required": ["nome", "descricao"],
            },
        },
        "formacao": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"curso": _text, "instituicao": _text, "periodo": _text},
                "required": ["curso", "instituicao"],
            },
        },
        "certificacoes": _texts,
        "idiomas": _texts,
    },
    "required": ["nome", "subtitulo", "contatos", "resumo", "competencias", "experiencias", "formacao"],
}

SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "aderente": {
            "type": "boolean",
            "description": "a vaga combina com o perfil e com TODAS as preferências eliminatórias "
            "(cargo, modalidade, salário mínimo) e aceita quem mora no Brasil",
        },
        "vaga_aberta": {"type": "boolean", "description": "false só se a página disser que encerrou"},
        "motivo": _text,
        "idioma": {"type": "string", "enum": ["pt", "en"]},
        "frente": {"type": "string", "enum": ["Backend", "Engenharia de Dados", "Agentes de IA", "Misto"]},
        "salario": {
            "type": "string",
            "description": "faixa salarial e moeda se a vaga informar; senão 'Não informado'",
        },
        "plano_saude": {"type": "string", "enum": ["Sim", "Não", "Não informado"]},
        "contrato": {"type": "string", "description": "CLT, PJ, Cooperado, ou 'Não informado'"},
        "titulo": _text,
        "empresa": _text,
        "tipo": {"type": "string", "enum": ["Remoto", "Híbrido", "Presencial"]},
        "localizacao": {"type": "string", "description": "cidade/UF e regime (CLT/PJ) se informado"},
        "senioridade": {"type": "string", "description": "Júnior, Pleno, Sênior, Especialista ou combinação"},
        "atividades": {
            "type": "string",
            "description": "o que será realizado, em frases separadas por ';'. "
            "Inclua o prazo de inscrição se houver",
        },
        "requisitos": {"type": "string", "description": "requisitos obrigatórios e diferenciais"},
        "beneficios": {"type": "string", "description": "'Não informado' se a vaga não cita"},
        "sobre_mim": {
            "type": "string",
            "description": "3 a 4 frases em 1ª pessoa, no idioma da vaga, até 900 caracteres",
        },
        "curriculo": RESUME_SCHEMA,
    },
    "required": [
        "aderente",
        "vaga_aberta",
        "motivo",
        "idioma",
        "frente",
        "salario",
        "plano_saude",
        "contrato",
        "titulo",
        "empresa",
        "tipo",
        "localizacao",
        "senioridade",
        "atividades",
        "requisitos",
        "beneficios",
        "sobre_mim",
        "curriculo",
    ],
}


@dataclass
class EnrichedJob:
    job: JobAd
    data: dict[str, Any]  # the keys of SCHEMA


# the fixed rules go as system instructions, the same in every call: the model's cache reuses them
SYSTEM = f"""Você ajuda um profissional de tecnologia a se candidatar a vagas. Responda só no JSON pedido.

# O que fazer com cada vaga
1. Decida se a vaga é aderente ao perfil e às preferências e se ainda está aberta. Seja generoso: na dúvida,
   é aderente. Só marque como não aderente quando a vaga for claramente de outra área ou ferir uma preferência
   eliminatória informada na própria vaga (modalidade, salário abaixo do mínimo). Falta de um requisito,
   senioridade um nível acima ou abaixo, ou stack parecida NÃO tornam a vaga não aderente. Em "motivo", diga em uma
   frase por que sim ou por que não. Se não for aderente, preencha os demais campos de forma breve e deixe o
   currículo mínimo (só nome e resumo de uma linha).
2. Extraia os campos SEMPRE EM PORTUGUÊS, mesmo se a vaga for em inglês (título e empresa ficam
   como no anúncio). "tipo" é só Remoto, Híbrido ou Presencial; detalhes vão em "localizacao".
   Vaga "remota" que exige ir ao escritório com frequência não conta como remota.
3. Escreva "sobre_mim": 3 a 4 frases em primeira pessoa, no idioma da vaga, prontas para o campo
   "Sobre mim / Por que você é apto para a vaga", ligando experiências e skills REAIS do perfil ao que a vaga pede.
4. Monte o currículo seguindo a skill abaixo, no idioma da vaga. Idiomas, certificações, datas e cursos
   saem exatamente do perfil: não acrescente nada que não esteja lá. Campos marcados [PREENCHER] no perfil
   ficam de fora do currículo (nunca escreva "[PREENCHER]" nem invente o valor).

{RESUME_SKILL}
"""  # noqa: E501 - the prompt's own lines


def build_prompt(job: JobAd, profile: str, pref: Mapping[str, Any]) -> str:
    """From what repeats to what changes: date, profile and preferences, the same for every job of the
    profile, and the job at the end. So the cache reuses the start of the request between calls."""
    details = job.description.strip()
    open_page = (
        f"\nA descrição abaixo está incompleta: abra {job.url} com WebFetch para ler a vaga inteira. "
        "Se a página não abrir, trabalhe com o que tem e escreva 'Não informado' nos campos sem dado.\n"
        if short_description(job)
        else ""
    )
    extras = "\n".join(f"{k}: {v}" for k, v in job.extra.items() if k in EXTRAS and v)
    work_modes = ", ".join(pref.get("modalidades") or ["qualquer"])
    return f"""Hoje é {date.today():%d/%m/%Y}.

# Perfil real do candidato (aba "Meu Perfil")
{profile}

# O que o candidato procura
- Cargos: {pref.get("cargos", "")}
- Não quer: {pref.get("nao_quero", "")}
- Modalidade aceita (eliminatório): {work_modes}
- Salário mínimo (eliminatório só se a vaga informar valor menor): R$ {pref.get("salario_minimo", 0)}/mês
- Benefícios desejados (não eliminatório, só registre): {pref.get("beneficios_desejados", "")}

# Vaga
Título: {job.title}
Empresa: {job.company}
Local: {job.location} {job.work_mode}
Fonte: {job.source}
Link: {job.url}
{extras}
{open_page}
Descrição:
{details or "(sem descrição)"}
"""


def _schema_without(skip: Collection[str]) -> dict[str, Any]:
    """SCHEMA without the parts written elsewhere (by the deterministic engines)."""
    if not skip:
        return SCHEMA
    return {
        **SCHEMA,
        "properties": {k: v for k, v in SCHEMA["properties"].items() if k not in skip},
        "required": [k for k in SCHEMA["required"] if k not in skip],
    }


def short_description(job: JobAd) -> bool:
    """The source sent too little of the job to write for it."""
    return len(job.description.strip()) < SHORT


def _tools(job: JobAd) -> list[str] | None:
    return ["WebFetch"] if short_description(job) else None


def enrich(
    job: JobAd, profile: str, pref: Mapping[str, Any] | None = None, skip: Collection[str] = frozenset()
) -> EnrichedJob:
    """`skip`: SCHEMA keys (e.g. {"sobre_mim", "curriculo"}) that this call must not write;
    the caller fills them."""
    prompt = build_prompt(job, profile, pref or {})
    if skip:
        prompt += f"\nNesta chamada, NÃO escreva: {', '.join(sorted(skip))} (outro sistema cuida disso).\n"
    data = claude_json(prompt, _schema_without(skip), tools=_tools(job), system=SYSTEM)
    return EnrichedJob(job, data)


def write_parts(
    job: JobAd,
    profile: str,
    pref: Mapping[str, Any] | None,
    parts: Collection[str],
    fields: Mapping[str, Any],
) -> dict[str, Any]:
    """Only the given parts ("sobre_mim", "curriculo") for a job whose fields the engines already extracted.

    Same system prompt as enrich (cache-friendly); the extracted fields go along so Claude does not redo them.
    """
    asked = sorted(WRITTEN.intersection(parts))
    schema = {"type": "object", "properties": {k: SCHEMA["properties"][k] for k in asked}, "required": asked}
    known = "\n".join(f"{k}: {fields.get(k, '')}" for k in READ)
    prompt = (
        build_prompt(job, profile, pref or {})
        + f"\n# Campos já extraídos desta vaga\n{known}\n\nNesta chamada, escreva só: {', '.join(asked)}.\n"
    )
    return claude_json(prompt, schema, tools=_tools(job), system=SYSTEM)
