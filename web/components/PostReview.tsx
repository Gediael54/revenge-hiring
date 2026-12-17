"use client";

import { useState } from "react";
import ConfirmButton from "@/components/ConfirmButton";
import Notice from "@/components/Notice";
import { STATUS_LABELS, type Answer } from "@/lib/posts/review";
import type { PostStatus, Transition } from "@/lib/posts/types";
import { postDate } from "@/lib/posts/day";

const TONE: Record<PostStatus, string> = { draft: "", approved: "etiqueta-verde", published: "etiqueta-verde", rejected: "etiqueta-flor" };

/** The status chip: "Rascunho", "Aprovada", "Publicada em 17/12/2026", "Descartada". */
export function StatusChip({ status, publishedOn }: { status: PostStatus; publishedOn?: string | null }) {
  return (
    <span className={`etiqueta ${TONE[status]}`}>
      {status === "published" && publishedOn ? `Publicada em ${postDate(publishedOn)}` : STATUS_LABELS[status]}
    </span>
  );
}

/**
 * The post's status and the changes the person may make from it (rows of post_transitions, in their order):
 * approving and marking as published are the main action, discarding asks first, going back is secondary. Marking
 * as published opens, in the flow, the day it went out on LinkedIn.
 */
export default function PostReview({
  status,
  publishedOn,
  moves,
  createdOn,
  today,
  move,
}: {
  status: PostStatus;
  publishedOn: string | null;
  moves: Transition[];
  createdOn: string;
  today: string;
  move: (to: PostStatus, publishedOn: string | null) => Promise<Answer>;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [asking, setAsking] = useState(false);
  const [day, setDay] = useState(today);

  async function run(to: PostStatus, on: string | null = null) {
    setBusy(true);
    setError("");
    const answer = await move(to, on).catch((e: unknown): Answer => ({ ok: false, message: String(e) }));
    setBusy(false);
    if (!answer.ok) return setError(answer.message);
    setAsking(false);
  }

  return (
    <section className="space-y-2" aria-label="Situação da publicação">
      <div className="flex flex-wrap items-center gap-2">
        <span className="suave text-[11px] font-semibold uppercase tracking-wide">Situação:</span>
        <StatusChip status={status} publishedOn={publishedOn} />
        {moves.map((t) =>
          t.to_status === "rejected" ? (
            <ConfirmButton
              key={t.to_status}
              label={t.label}
              className="botao botao-perigo"
              disabled={busy}
              title="Descartar este rascunho?"
              message="Ele sai da lista de publicações e não volta."
              confirmLabel={t.label}
              danger
              onConfirm={() => void run(t.to_status)}
            />
          ) : t.to_status === "published" ? (
            <button key={t.to_status} type="button" className="botao botao-primario" disabled={busy || asking} onClick={() => setAsking(true)}>
              {t.label}
            </button>
          ) : (
            <button
              key={t.to_status}
              type="button"
              className={t.to_status === "approved" ? "botao botao-primario" : "botao"}
              disabled={busy}
              onClick={() => void run(t.to_status)}
            >
              {t.label}
            </button>
          ),
        )}
      </div>
      {asking && (
        <form
          className="painel-leve flex max-w-[900px] flex-wrap items-end gap-2 p-3"
          aria-label="Dia da publicação"
          onSubmit={(e) => {
            e.preventDefault();
            void run("published", day);
          }}
        >
          <label className="space-y-1">
            <span className="block text-sm font-semibold">Publicada no LinkedIn em</span>
            <input type="date" className="campo" required min={createdOn.slice(0, 10)} max={today} value={day} onChange={(e) => setDay(e.target.value)} />
          </label>
          <button type="submit" className="botao botao-primario" disabled={busy}>
            {busy ? "Salvando…" : "Confirmar"}
          </button>
          <button type="button" className="botao" disabled={busy} onClick={() => setAsking(false)}>
            Cancelar
          </button>
        </form>
      )}
      {error && <Notice tone="error">{error}</Notice>}
    </section>
  );
}
