"use client";

import { useState, type ReactNode } from "react";
import Notice from "@/components/Notice";
import { SEND_FAILED } from "@/components/useServerForm";

const FIRST = 6; // docs/ui-rules.md, rule 1: a long list shows 6 items and "Mostrar mais"

type Answer = { erro?: string; ok?: string };

/**
 * A set of rules edited as a draft: "Conferir" asks the API what is wrong and what would change, and only a checked
 * draft can be saved. `runSave` may answer the draft as it was stored, which takes the place of the one typed.
 */
export function useCheckedDraft<Draft, Check>(
  stored: { version: string; draft: Draft },
  runCheck: (draft: Draft) => Promise<{ erro?: string; check?: Check }>,
  runSave: (version: string, draft: Draft) => Promise<Answer & { version?: string; draft?: Draft }>,
) {
  const [saved, setSaved] = useState(stored);
  const [draft, setDraft] = useState(stored.draft);
  const [check, setCheck] = useState<Check>();
  const [answer, setAnswer] = useState<Answer>({});
  const [busy, setBusy] = useState(false);

  return {
    draft,
    check,
    answer,
    busy,
    edited: draft !== saved.draft,
    change(next: Draft) {
      setDraft(next);
      setCheck(undefined);
      setAnswer({});
    },
    async verify() {
      setBusy(true);
      const r = await runCheck(draft).catch(() => ({ erro: SEND_FAILED, check: undefined }));
      setBusy(false);
      setCheck(r.check);
      setAnswer({ erro: r.erro });
    },
    async save() {
      setBusy(true);
      const r = await runSave(saved.version, draft).catch(() => ({ erro: SEND_FAILED, ok: undefined, version: undefined, draft: undefined }));
      setBusy(false);
      setAnswer({ erro: r.erro, ok: r.ok });
      if (r.version) {
        const now = r.draft ?? draft;
        setDraft(now);
        setSaved({ version: r.version, draft: now });
        setCheck(undefined);
      }
    },
  };
}

type State = Pick<ReturnType<typeof useCheckedDraft>, "check" | "answer" | "busy" | "edited" | "verify" | "save">;

/** The two buttons, what the API answered and, as children, what the check found. */
export function DraftPanel({ state, saveLabel, field, children }: { state: State; saveLabel: string; field?: ReactNode; children: ReactNode }) {
  const { check, answer, busy, edited, verify, save } = state;
  return (
    <section className="painel space-y-3 p-4" aria-label="Conferir e salvar">
      <div className="flex flex-wrap items-end gap-3">
        {field}
        <button type="button" className="botao" onClick={verify} disabled={busy}>
          {busy ? "Aguarde…" : "Conferir"}
        </button>
        <button type="button" className="botao botao-primario" onClick={save} disabled={busy || !edited || !check}>
          {saveLabel}
        </button>
      </div>
      {edited && !check && !answer.erro && <p className="suave m-0 text-sm">Há alterações não salvas. Confira antes de salvar.</p>}
      {answer.erro && <Notice tone="error">{answer.erro}</Notice>}
      {answer.ok && <Notice tone="success">{answer.ok}</Notice>}
      {children}
    </section>
  );
}

/** The jobs a draft would change; `children` says what changes in each. `changed`: how many there are in all. */
export function JobChanges<C extends { title: string; company: string }>({ changed, changes, children }: { changed: number; changes: C[]; children: (change: C) => ReactNode }) {
  const [all, setAll] = useState(false);
  const shown = all ? changes : changes.slice(0, FIRST);
  return (
    <>
      {shown.length > 0 && (
        <ul className="m-0 list-none space-y-1 p-0">
          {shown.map((c, i) => (
            <li key={i} className="break-words">
              <b>{c.title}</b>
              {c.company && ` (${c.company})`}
              {children(c)}
            </li>
          ))}
        </ul>
      )}
      {shown.length < changes.length && (
        <button type="button" className="botao text-xs" onClick={() => setAll(true)}>
          Mostrar mais
        </button>
      )}
      {all && changes.length < changed && <p className="suave m-0">Mostrando as {changes.length} primeiras.</p>}
    </>
  );
}
