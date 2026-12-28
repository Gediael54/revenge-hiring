"""What the profile engines read and write, through the database as the signed-in user (RLS shows each person
only their own profile, entries and jobs)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.modules.rules import DICTIONARY_TABLES, TechDictionary
from app.shared.db import Database

from .base import Profile, to_text

PROFILE_COLUMNS = "id,nome,perfil,perfil_estruturado,cargos,modalidades,salario_minimo,cidades_aceitas"
FORM_COLUMNS = (
    "id,nome,ativo,perfil,perfil_estruturado,cargos,nao_quero,modalidades,salario_minimo,beneficios_desejados,"
    "termos_busca,palavras_incluir,palavras_excluir,max_vagas_dia,cidades_aceitas,grupos_afirmativos"
)
ENTRIES = 30  # how many texts Minha base lists, the newest
DEMAND_JOBS = 300  # how many collected jobs feed "technology the jobs ask for": the newest matching ones


def load_profile(db: Database, user_id: str) -> dict[str, Any] | None:
    """The account's profile row (each account has exactly one)."""
    rows = db.select("perfis", {"select": PROFILE_COLUMNS, "dono": f"eq.{user_id}", "limit": "1"})
    return rows[0] if rows else None


def load_form(db: Database, user_id: str) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    """The profile with every field "Meu perfil" edits, and the affirmative groups it offers."""
    found = db.select_many(
        {
            "perfis": {"select": FORM_COLUMNS, "dono": f"eq.{user_id}", "limit": "1"},
            "affirmative_groups": {"select": "id,label", "order": "position"},
        }
    )
    return (found["perfis"][0] if found["perfis"] else None), found["affirmative_groups"]


def save_form(db: Database, user_id: str, columns: Mapping[str, Any]) -> bool:
    """False when the account has no profile."""
    return bool(db.update("perfis", columns, {"dono": f"eq.{user_id}", "select": "id"}))


def load_dictionary(db: Database) -> TechDictionary:
    return TechDictionary.from_rows({t: db.select(t, {"select": "*"}) for t in DICTIONARY_TABLES})


def load_question_rows(db: Database) -> list[dict[str, Any]]:
    return db.select("interview_questions", {"select": "gap,priority,label,template,hint,enabled"})


def load_dismissed(db: Database) -> list[dict[str, Any]]:
    """The entries answered "não tenho" (their reports carry the gap's key)."""
    return db.select("entradas_perfil", {"select": "relatorio", "relatorio->>dismissed": "eq.true"})


def load_demand_jobs(db: Database) -> list[dict[str, Any]]:
    return db.select(
        "vagas",
        {
            "select": "titulo,requisitos,atividades",
            "aderente": "eq.true",
            "status": "neq.Arquivada",
            "order": "coletada_em.desc",
            "limit": str(DEMAND_JOBS),
        },
    )


def load_job(
    db: Database, job_id: int, columns: str = "titulo,requisitos,atividades"
) -> dict[str, Any] | None:
    rows = db.select("vagas", {"select": columns, "id": f"eq.{job_id}", "limit": "1"})
    return rows[0] if rows else None


def load_translations(db: Database, profile_id: str, language: str) -> dict[str, str]:
    """{line of the profile: the line in ``language``}."""
    rows = db.select(
        "profile_translations",
        {"select": "source,text", "perfil_id": f"eq.{profile_id}", "language": f"eq.{language}"},
    )
    return {r["source"]: r["text"] for r in rows}


def save_profile(
    db: Database, profile_id: str, base: Profile, columns: Mapping[str, Any] | None = None
) -> None:
    """The structure, the text the robot reads, and the search columns an answer changed."""
    values = {"perfil_estruturado": base, "perfil": to_text(base), **(columns or {})}
    db.update("perfis", values, {"id": f"eq.{profile_id}"})


def save_entry(db: Database, profile_id: str, text: str, report: Mapping[str, Any]) -> None:
    """The original text, kept with what it did (Minha base's "Textos enviados")."""
    db.insert("entradas_perfil", {"perfil_id": profile_id, "texto": text, "relatorio": report})


def load_entries(db: Database) -> list[dict[str, Any]]:
    """The newest texts sent to Minha base."""
    return db.select(
        "entradas_perfil",
        {"select": "id,texto,relatorio,criado_em", "order": "criado_em.desc", "limit": str(ENTRIES)},
    )


def delete_entry(db: Database, entry_id: int) -> bool:
    """False when there is no such text, or it is another person's (RLS deletes nothing)."""
    return bool(db.delete("entradas_perfil", {"id": f"eq.{entry_id}"}))
