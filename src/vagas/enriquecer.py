"""Uma chamada ao Claude por vaga: confere aderência, extrai os campos da planilha,
escreve o "Sobre Mim" e monta o conteúdo do currículo ATS."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

from .llm import claude_json
from .modelos import Vaga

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
        "aderente": {"type": "boolean", "description": "a vaga combina com o perfil (Dados/BI/Analytics ou Agentes de IA) e é no Brasil ou aceita quem mora no Brasil"},
        "vaga_aberta": {"type": "boolean", "description": "false só se a página disser que encerrou"},
        "motivo": _texto,
        "idioma": {"type": "string", "enum": ["pt", "en"]},
        "frente": {"type": "string", "enum": ["Dados", "Agentes de IA", "Dados + Agentes de IA"]},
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
        "aderente", "vaga_aberta", "motivo", "idioma", "frente", "titulo", "empresa", "tipo", "localizacao",
        "senioridade", "atividades", "requisitos", "beneficios", "sobre_mim", "curriculo",
    ],
}


@dataclass
class VagaEnriquecida:
    vaga: Vaga
    dados: dict


def montar_prompt(vaga: Vaga, perfil: str) -> str:
    detalhes = vaga.descricao.strip()
    precisa_buscar = len(detalhes) < 600
    instrucao_busca = (
        f"\nA descrição abaixo está incompleta: abra {vaga.url} com WebFetch para ler a vaga inteira. "
        "Se a página não abrir, trabalhe com o que tem e escreva 'Não informado' nos campos sem dado.\n"
        if precisa_buscar
        else ""
    )
    extras = "\n".join(f"{k}: {v}" for k, v in vaga.extra.items() if k in ("criterios", "prazo", "remuneracao", "beneficios", "senioridade", "contrato", "skills") and v)
    return f"""Você ajuda um profissional de dados a se candidatar a vagas. Hoje é {date.today():%d/%m/%Y}.

# Perfil real do candidato (aba "Meu Perfil")
{perfil}

# Vaga
Título: {vaga.titulo}
Empresa: {vaga.empresa}
Local: {vaga.localizacao} {vaga.modalidade}
Fonte: {vaga.fonte}
Link: {vaga.url}
{extras}
{instrucao_busca}
Descrição:
{detalhes or "(sem descrição)"}

# O que fazer
1. Decida se a vaga é aderente ao perfil e se ainda está aberta. Se não for aderente, preencha os
   demais campos de forma breve e deixe o currículo mínimo.
2. Extraia os campos da planilha SEMPRE EM PORTUGUÊS, mesmo se a vaga for em inglês (título e empresa ficam
   como no anúncio). "tipo" é só Remoto, Híbrido ou Presencial; detalhes vão em "localizacao".
3. Escreva "sobre_mim": 3 a 4 frases em primeira pessoa, no idioma da vaga, prontas para o campo
   "Sobre mim / Por que você é apto para a vaga", ligando experiências e skills REAIS do perfil ao que a vaga pede.
4. Monte o currículo seguindo a skill abaixo, no idioma da vaga. Idiomas, certificações, datas e cursos
   saem exatamente do perfil: não acrescente nada que não esteja lá (nem "português nativo").

{SKILL_CURRICULO}
"""


def enriquecer(vaga: Vaga, perfil: str) -> VagaEnriquecida:
    ferramentas = ["WebFetch"] if len(vaga.descricao.strip()) < 600 else None
    dados = claude_json(montar_prompt(vaga, perfil), SCHEMA, ferramentas=ferramentas)
    return VagaEnriquecida(vaga, dados)
