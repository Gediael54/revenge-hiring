"use client";

import Link from "next/link";
import { useState } from "react";
import { saveTranslation, type Retorno } from "@/app/acoes";
import Notice from "@/components/Notice";
import PageHeader from "@/components/PageHeader";
import { SEND_FAILED } from "@/components/useServerForm";
import type { TranslatedLine, Translations } from "@/lib/tipos";

const LANGUAGE = { en: "inglês", pt: "português" } as const;

/** The name of each field of the profile, as "Meu perfil" shows it. */
const FIELD: Record<string, string> = {
  resumo: "Resumo",
  categoria: "Grupo de skills",
  itens: "Skills",
  cargo: "Cargo",
  periodo: "Período",
  local: "Local",
  conquista: "Conquista",
  resultado: "Conquista: resultado",
  metrica: "Conquista: número",
  acao: "Conquista: como fez",
  curso: "Curso",
  status: "Situação do curso",
  certificacao: "Certificação",
  idioma: "Idioma",
  nivel: "Nível do idioma",
  nome: "Projeto",
  descricao: "Descrição do projeto",
};

export default function ProfileTranslations({ language, lines }: Translations) {
  const missing = lines.filter((l) => l.text === null).length;
  return (
    <div className="space-y-4">
      <PageHeader
        title="Traduções do perfil"
        context={`Com estas linhas em ${LANGUAGE[language]}, o robô escreve o currículo e o "Sobre Mim" das vagas em ${LANGUAGE[language]}. O que você corrigir vale para as próximas vagas e não é trocado pelo robô.`}
        action={
          <Link href="/perfil" className="botao">
            ← Meu perfil
          </Link>
        }
      />
      {lines.length === 0 && <p className="painel suave m-0 p-4 text-sm">Seu perfil ainda não tem linhas para traduzir. Preencha o Meu perfil primeiro.</p>}
      {missing > 0 && (
        <Notice tone="info">
          {missing === 1 ? "Falta traduzir 1 linha" : `Falta traduzir ${missing} linhas`}. O robô traduz na próxima execução, ou escreva você.
        </Notice>
      )}
      <ul className="m-0 list-none space-y-3 p-0">
        {lines.map((l) => (
          <Line key={l.source} line={l} />
        ))}
      </ul>
    </div>
  );
}

function Line({ line }: { line: TranslatedLine }) {
  const [saved, setSaved] = useState(line.text ?? "");
  const [edited, setEdited] = useState(line.edited);
  const [text, setText] = useState(saved);
  const [saving, setSaving] = useState(false);
  const [answer, setAnswer] = useState<Retorno>({});
  const name = FIELD[line.field] ?? line.field;

  async function save() {
    setSaving(true);
    const r = await saveTranslation(line.source, text).catch((): Retorno => ({ erro: SEND_FAILED }));
    setSaving(false);
    setAnswer(r);
    if (r.erro) return;
    setSaved(text);
    setEdited(true);
  }

  return (
    <li className="painel-leve grid gap-3 p-4 text-sm md:grid-cols-2">
      <div className="min-w-0">
        <div className="mb-1 flex flex-wrap items-center gap-2">
          <span className="font-semibold">{name}</span>
          {edited && <span className="etiqueta etiqueta-verde">corrigida por você</span>}
          {!saved && <span className="etiqueta etiqueta-flor">sem tradução</span>}
        </div>
        <p className="m-0 whitespace-pre-line break-words">{line.source}</p>
      </div>
      <div className="min-w-0 space-y-2">
        <textarea
          className="campo"
          aria-label={`Tradução de ${name}: ${line.source}`}
          rows={Math.min(6, Math.ceil(Math.max(line.source.length, 1) / 60))}
          value={text}
          onChange={(e) => {
            setText(e.target.value);
            setAnswer({});
          }}
        />
        {text !== saved && (
          <button type="button" className="botao botao-primario text-xs" onClick={save} disabled={saving}>
            {saving ? "Salvando…" : "Salvar tradução"}
          </button>
        )}
        {answer.erro && <Notice tone="error">{answer.erro}</Notice>}
        {answer.ok && <Notice tone={answer.warning ? "warning" : "success"}>{answer.ok}</Notice>}
      </div>
    </li>
  );
}
