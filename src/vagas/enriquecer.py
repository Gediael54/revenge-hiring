"""Uma chamada ao Claude por vaga: confere aderência, extrai os campos da planilha,
escreve o "Sobre Mim" e monta o conteúdo do currículo ATS."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

from .llm import claude_json
from app.modules.collection.sources.job_ad import JobAd

RAIZ = Path(__file__).resolve().parents[2]
SKILL_CURRICULO = (RAIZ / "prompts" / "criacao-curriculo-ats.md").read_text(encoding="utf-8")

_texto = {"type": "string"}
_lista_texto = {"type": "array", "items": _texto}

SCHEMA_CURRICULO = {
    "type": "object",
    "properties": {
        "nome": _texto,
        "subtitulo": _texto,
        "contatos": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"texto": _texto, "url": _texto},
                "required": ["texto"],
            },
        },
        "resumo": _texto,
        "competencias": {
            "type": "array",
            "items": {"type": "object", "properties": {"categoria": _texto, "itens": _texto}, "required": ["categoria", "itens"]},
        },
        "experiencias": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"cargo": _texto, "empresa": _texto, "periodo": _texto, "local": _texto, "topicos": _lista_texto},
                "required": ["cargo", "empresa", "periodo", "topicos"],
            },
        },
        "projetos": {
            "type": "array",
            "items": {"type": "object", "properties": {"nome": _texto, "descricao": _texto}, "required": ["nome", "descricao"]},
        },
        "formacao": {
            "type": "array",
            "items": {"type": "object", "properties": {"curso": _texto, "instituicao": _texto, "periodo": _texto}, "required": ["curso", "instituicao"]},
        },
        "certificacoes": _lista_texto,
        "idiomas": _lista_texto,
    },
    "required": ["nome", "subtitulo", "contatos", "resumo", "competencias", "experiencias", "formacao"],
}

SCHEMA = {
    "type": "object",
    "properties": {
        "aderente": {"type": "boolean", "description": "a vaga combina com o perfil e com TODAS as preferências eliminatórias (cargo, modalidade, salário mínimo) e aceita quem mora no Brasil"},
        "vaga_aberta": {"type": "boolean", "description": "false só se a página disser que encerrou"},
        "motivo": _texto,
        "idioma": {"type": "string", "enum": ["pt", "en"]},
        "frente": {"type": "string", "enum": ["Backend", "Engenharia de Dados", "Agentes de IA", "Misto"]},
        "salario": {"type": "string", "description": "faixa salarial e moeda se a vaga informar; senão 'Não informado'"},
        "plano_saude": {"type": "string", "enum": ["Sim", "Não", "Não informado"]},
        "contrato": {"type": "string", "description": "CLT, PJ, Cooperado, ou 'Não informado'"},
        "titulo": _texto,
        "empresa": _texto,
        "tipo": {"type": "string", "enum": ["Remoto", "Híbrido", "Presencial"]},
        "localizacao": {"type": "string", "description": "cidade/UF e regime (CLT/PJ) se informado"},
        "senioridade": {"type": "string", "description": "Júnior, Pleno, Sênior, Especialista ou combinação"},
        "atividades": {"type": "string", "description": "o que será realizado, em frases separadas por ';'. Inclua o prazo de inscrição se houver"},
        "requisitos": {"type": "string", "description": "requisitos obrigatórios e diferenciais"},
        "beneficios": {"type": "string", "description": "'Não informado' se a vaga não cita"},
        "sobre_mim": {"type": "string", "description": "3 a 4 frases em 1ª pessoa, no idioma da vaga, até 900 caracteres"},
        "curriculo": SCHEMA_CURRICULO,
    },
    "required": [
        "aderente", "vaga_aberta", "motivo", "idioma", "frente", "salario", "plano_saude", "contrato", "titulo", "empresa", "tipo", "localizacao",
        "senioridade", "atividades", "requisitos", "beneficios", "sobre_mim", "curriculo",
    ],
}


@dataclass
class VagaEnriquecida:
    vaga: JobAd
    dados: dict


# Regras fixas: vão como instruções de sistema, iguais em todas as chamadas (o cache do modelo reaproveita).
SISTEMA = f"""Você ajuda um profissional de tecnologia a se candidatar a vagas. Responda só no JSON pedido.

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

{SKILL_CURRICULO}
"""


def montar_prompt(vaga: JobAd, perfil: str, pref: dict) -> str:
    """Do que se repete para o que muda: data, perfil e preferências (iguais para todas as vagas do perfil) e,
    por último, a vaga. Assim o começo do pedido é reaproveitado do cache entre as chamadas."""
    detalhes = vaga.description.strip()
    precisa_buscar = len(detalhes) < 600
    instrucao_busca = (
        f"\nA descrição abaixo está incompleta: abra {vaga.url} com WebFetch para ler a vaga inteira. "
        "Se a página não abrir, trabalhe com o que tem e escreva 'Não informado' nos campos sem dado.\n"
        if precisa_buscar
        else ""
    )
    extras = "\n".join(f"{k}: {v}" for k, v in vaga.extra.items() if k in ("criterios", "prazo", "remuneracao", "beneficios", "senioridade", "contrato", "skills") and v)
    modalidades = ", ".join(pref.get("modalidades") or ["qualquer"])
    return f"""Hoje é {date.today():%d/%m/%Y}.

# Perfil real do candidato (aba "Meu Perfil")
{perfil}

# O que o candidato procura
- Cargos: {pref.get("cargos", "")}
- Não quer: {pref.get("nao_quero", "")}
- Modalidade aceita (eliminatório): {modalidades}
- Salário mínimo (eliminatório só se a vaga informar valor menor): R$ {pref.get("salario_minimo", 0)}/mês
- Benefícios desejados (não eliminatório, só registre): {pref.get("beneficios_desejados", "")}

# Vaga
Título: {vaga.title}
Empresa: {vaga.company}
Local: {vaga.location} {vaga.work_mode}
Fonte: {vaga.source}
Link: {vaga.url}
{extras}
{instrucao_busca}
Descrição:
{detalhes or "(sem descrição)"}
"""


def _schema_without(skip) -> dict:
    """SCHEMA without the parts written elsewhere (by the deterministic engines)."""
    if not skip:
        return SCHEMA
    return {
        **SCHEMA,
        "properties": {k: v for k, v in SCHEMA["properties"].items() if k not in skip},
        "required": [k for k in SCHEMA["required"] if k not in skip],
    }


def short_description(vaga: JobAd) -> bool:
    """The source sent too little of the job to write for it."""
    return len(vaga.description.strip()) < 600


def _tools(vaga: JobAd) -> list[str] | None:
    return ["WebFetch"] if short_description(vaga) else None


def enriquecer(vaga: JobAd, perfil: str, pref: dict | None = None, skip: frozenset[str] | set[str] = frozenset()) -> VagaEnriquecida:
    """`skip`: SCHEMA keys (e.g. {"sobre_mim", "curriculo"}) that this call must not write; the caller fills them."""
    prompt = montar_prompt(vaga, perfil, pref or {})
    if skip:
        prompt += f"\nNesta chamada, NÃO escreva: {', '.join(sorted(skip))} (outro sistema cuida disso).\n"
    dados = claude_json(prompt, _schema_without(skip), ferramentas=_tools(vaga), sistema=SISTEMA)
    return VagaEnriquecida(vaga, dados)


def write_parts(vaga: JobAd, perfil: str, pref: dict | None, parts: set[str], fields: dict) -> dict:
    """Only the given parts ("sobre_mim", "curriculo") for a job whose fields the engines already extracted.

    Same system prompt as enriquecer (cache-friendly); the extracted fields go along so Claude does not redo them.
    """
    parts = sorted(set(parts) & {"sobre_mim", "curriculo"})
    schema = {"type": "object", "properties": {k: SCHEMA["properties"][k] for k in parts}, "required": parts}
    resumo = "\n".join(f"{k}: {fields.get(k, '')}" for k in ("titulo", "empresa", "idioma", "frente", "senioridade", "requisitos", "atividades"))
    prompt = (
        montar_prompt(vaga, perfil, pref or {})
        + f"\n# Campos já extraídos desta vaga\n{resumo}\n\nNesta chamada, escreva só: {', '.join(parts)}.\n"
    )
    return claude_json(prompt, schema, ferramentas=_tools(vaga), sistema=SISTEMA)
