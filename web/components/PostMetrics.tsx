"use client";

import { useState } from "react";
import ConfirmButton from "@/components/ConfirmButton";
import Notice from "@/components/Notice";
import { metricSummary, type Answer, type MetricInput } from "@/lib/posts/review";
import type { Metric } from "@/lib/posts/types";
import { postDate } from "@/lib/posts/day";

/** How many measurements show at first (docs/ui-rules.md, rule 1). */
export const SHOWN = 6;

const EMPTY = { likes: "", comments: "", views: "" };

/**
 * "Números no LinkedIn": the likes, comments and views the person reads on LinkedIn and types in, with the day.
 * Each day is one row of the history (post_metrics); typing the same day again corrects it.
 */
export default function PostMetrics({
  metrics,
  publishedOn,
  today,
  canAdd,
  save,
  remove,
}: {
  /** newest first */
  metrics: Metric[];
  /** the first day a measurement may have */
  publishedOn: string;
  today: string;
  /** only a published post takes new numbers */
  canAdd: boolean;
  save: (input: MetricInput) => Promise<Answer>;
  remove: (metricId: number) => Promise<Answer>;
}) {
  const [form, setForm] = useState({ measured_on: today, ...EMPTY });
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<{ ok: boolean; text: string } | null>(null);
  const [all, setAll] = useState(false);
  const shown = all ? metrics : metrics.slice(0, SHOWN);

  async function act(work: () => Promise<Answer>, done: string) {
    setBusy(true);
    const answer = await work().catch((e: unknown): Answer => ({ ok: false, message: String(e) }));
    setBusy(false);
    setNote(answer.ok ? { ok: true, text: done } : { ok: false, text: answer.message });
    return answer.ok;
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (await act(() => save(form), "Números salvos.")) setForm({ ...form, ...EMPTY });
  }

  const number = (key: keyof typeof EMPTY, label: string) => (
    <label className="min-w-0 space-y-1">
      <span className="block text-sm font-semibold">{label}</span>
      <input
        className="campo w-full"
        inputMode="numeric"
        pattern="[0-9.]*"
        required
        value={form[key]}
        onChange={(e) => setForm({ ...form, [key]: e.target.value })}
      />
    </label>
  );

  return (
    <section className="space-y-3" aria-label="Números no LinkedIn">
      <h2 className="text-xl font-semibold" style={{ fontFamily: "var(--fonte-titulo)" }}>
        Números no LinkedIn
      </h2>
      {canAdd ? (
        <form onSubmit={submit} className="painel-leve max-w-[900px] space-y-3 p-4" aria-label="Informar números">
          <p className="suave text-sm">Copie do LinkedIn o que a publicação mostra hoje. O mesmo dia corrige o número já salvo.</p>
          <div className="grid gap-3 [grid-template-columns:repeat(auto-fill,minmax(min(100%,160px),1fr))]">
            <label className="min-w-0 space-y-1">
              <span className="block text-sm font-semibold">Dia</span>
              <input
                type="date"
                className="campo w-full"
                required
                min={publishedOn}
                max={today}
                value={form.measured_on}
                onChange={(e) => setForm({ ...form, measured_on: e.target.value })}
              />
            </label>
            {number("likes", "Curtidas")}
            {number("comments", "Comentários")}
            {number("views", "Visualizações")}
          </div>
          <button type="submit" className="botao botao-primario" disabled={busy}>
            {busy ? "Salvando…" : "Salvar números"}
          </button>
        </form>
      ) : null}
      {metrics.length ? (
        <ul className="max-w-[900px] space-y-2">
          {shown.map((m) => (
            <li key={m.id} className="painel-leve flex min-w-0 flex-wrap items-center justify-between gap-2 px-3 py-2 text-sm">
              <span className="min-w-0 break-words">
                <strong>{postDate(m.measured_on)}</strong> · {metricSummary(m)}
              </span>
              <ConfirmButton
                label="Apagar"
                className="botao botao-perigo"
                disabled={busy}
                title="Apagar esta medição?"
                message={`Os números de ${postDate(m.measured_on)} saem do histórico.`}
                confirmLabel="Apagar"
                danger
                onConfirm={() => void act(() => remove(m.id), "Medição apagada.")}
              />
            </li>
          ))}
        </ul>
      ) : (
        <p className="painel-leve max-w-[900px] border-dashed p-3 text-sm">
          {canAdd ? "Nenhum número ainda." : "Os números entram depois que a publicação for marcada como publicada."}
        </p>
      )}
      {metrics.length > SHOWN && !all && (
        <button type="button" className="botao" onClick={() => setAll(true)}>
          Mostrar mais
        </button>
      )}
      {note && <Notice tone={note.ok ? "success" : "error"}>{note.text}</Notice>}
    </section>
  );
}
