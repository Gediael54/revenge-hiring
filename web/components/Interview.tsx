"use client";

import { useState } from "react";
import { answerInterview, type InterviewReturn } from "@/app/acoes";
import Notice from "@/components/Notice";
import { SEND_FAILED, useServerForm } from "@/components/useServerForm";
import type { MapItem, Question } from "@/lib/interview";

/**
 * The interview without AI: one question at a time, from the gaps of the profile map, highest priority first
 * (lib/interview.ts, wording in the table interview_questions). The answer goes through the rules and comes back
 * with the scope's questions read again, so the next one shows without waiting for the revalidated page (issue #37);
 * a page that arrives later still wins. "Pular" moves on for this visit only, "não tenho" is not asked again.
 */
export default function Interview({
  perfilId,
  scope,
  questions,
  map,
  title,
  intro,
  done,
}: {
  perfilId: string;
  /** "base" or "job:<id>": which questions the answer brings back (app/interviewData.ts) */
  scope: string;
  questions: Question[];
  map?: MapItem[];
  title: string;
  intro: string;
  /** shown when there is nothing left to ask */
  done: string;
}) {
  // the server action itself, like the raw box: it carries the visit's last exchanges (older ones are in "Textos enviados")
  // useServerForm, not useActionState: see issue #37. A failed call keeps the exchanges already shown.
  const [chat, send, sending] = useServerForm<InterviewReturn>(
    (prev, fd) => answerInterview(prev, fd).catch(() => ({ history: prev.history, erro: SEND_FAILED })),
    { history: [] },
  );
  // the newest of the two sources: the page's props or the action's answer
  const [shown, setShown] = useState({ questions, map });
  const [seen, setSeen] = useState({ questions, chat });
  if (questions !== seen.questions || chat !== seen.chat) {
    setSeen({ questions, chat });
    if (questions !== seen.questions) setShown({ questions, map });
    else if (chat.questions) setShown({ questions: chat.questions, map: chat.map ?? map });
  }
  const [skipped, setSkipped] = useState<string[]>([]);
  const open = shown.questions.filter((q) => !skipped.includes(q.key));
  const current = open[0];

  return (
    <section className="painel space-y-3 p-4" aria-label={title}>
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="m-0 text-lg font-semibold">{title}</h2>
        {open.length > 0 && <span className="suave text-sm">{open.length === 1 ? "1 pergunta" : `${open.length} perguntas`}</span>}
      </div>
      <p className="suave m-0 text-sm">{intro}</p>

      {shown.map && (
        <ul className="m-0 flex list-none flex-wrap gap-1.5 p-0" aria-label="Mapa do perfil">
          {shown.map.map((m) => (
            <li key={m.kind} className={`etiqueta ${m.missing ? "etiqueta-descarte" : "etiqueta-verde"}`}>
              {m.missing ? `${m.label}: falta ${m.missing}` : `${m.label} ✓`}
            </li>
          ))}
        </ul>
      )}

      {chat.history.length > 0 && (
        <ol className="m-0 list-none space-y-2 p-0" aria-label="Respostas desta visita">
          {chat.history.map((x, i) => (
            <li key={i} className="space-y-1 text-sm">
              <p className="m-0 font-semibold">{x.question}</p>
              <p className="painel-leve m-0 ml-6 whitespace-pre-line break-words px-3 py-2">{x.answer}</p>
              <p className="suave m-0 ml-6 text-xs">{x.summary}</p>
            </li>
          ))}
        </ol>
      )}

      {current ? (
        <form onSubmit={send} className="formulario space-y-2">
          <input type="hidden" name="perfil_id" value={perfilId} />
          <input type="hidden" name="scope" value={scope} />
          <input type="hidden" name="question" value={JSON.stringify(current)} />
          <label className="block">
            <span className="block font-semibold">{current.text}</span>
            {current.jobs ? <span className="suave block text-xs">{current.jobs === 1 ? "Pedida em 1 vaga coletada." : `Pedida em ${current.jobs} vagas coletadas.`}</span> : null}
            <textarea
              key={current.key}
              name="texto"
              aria-label="Sua resposta"
              className="campo mt-1 min-h-24"
              placeholder={current.hint}
            />
          </label>
          <div className="flex flex-wrap items-center gap-2">
            <button className="botao botao-primario" disabled={sending}>
              {sending ? "Salvando…" : "Responder"}
            </button>
            <button type="button" className="botao" onClick={() => setSkipped((s) => [...s, current.key])}>
              Pular
            </button>
            <span className="suave text-xs">Responda do seu jeito. “Não tenho” tira a pergunta da fila.</span>
          </div>
          {chat.erro && <Notice tone="error">{chat.erro}</Notice>}
        </form>
      ) : (
        <p className="m-0 text-sm">{done}</p>
      )}
    </section>
  );
}
