"use client";

import { useEffect, useState } from "react";
import Notice from "@/components/Notice";
import PostChips from "@/components/PostChips";
import type { TextAnswer, TextInput, TextLimits } from "@/lib/posts/review";
import type { RuleResult } from "@/lib/posts/types";

/** How long the typing must stop before the text is checked. */
export const CHECK_AFTER_MS = 500;

function ruleChips(results: RuleResult[]) {
  return results.map((r) => ({ text: `${r.passed ? "✓" : "✗"} ${r.label}`, tone: r.passed ? ("" as const) : ("flower" as const) }));
}

const count = (s: string) => [...s.trim()].length;

/**
 * The post's text and its best-practice results. On a draft, "Editar texto" opens the form in the flow (title,
 * subtitle, body); the API checks the text (the same rules the robot runs) when the typing stops, and again when it
 * is saved.
 */
export default function PostText({
  text,
  results: checked,
  limits,
  editable,
  check,
  save,
}: {
  text: TextInput;
  results: RuleResult[];
  limits: TextLimits;
  editable: boolean;
  /** the results for a text not saved yet; null when they could not be read */
  check: (body: string) => Promise<RuleResult[] | null>;
  save: (input: TextInput) => Promise<TextAnswer>;
}) {
  const [saved, setSaved] = useState(text);
  const [results, setResults] = useState(checked);
  const [form, setForm] = useState<TextInput | null>(null);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<{ ok: boolean; text: string } | null>(null);
  const [preview, setPreview] = useState(checked);
  const typed = form?.body;

  useEffect(() => {
    if (typed === undefined) return;
    let current = true; // an answer for an older text is dropped
    const timer = setTimeout(async () => {
      const found = await check(typed).catch(() => null);
      if (current && found) setPreview(found);
    }, CHECK_AFTER_MS);
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, [typed, check]);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    const answer = await save(form!).catch((err: unknown): TextAnswer => ({ ok: false, message: String(err) }));
    setBusy(false);
    if (!answer.ok) return setNote({ ok: false, text: answer.message });
    setSaved(answer.text);
    setResults(answer.results);
    setForm(null);
    setNote({ ok: true, text: answer.imageReset ? "Texto salvo. A imagem será refeita com o novo título." : "Texto salvo e conferido de novo." });
  }

  const field = (key: keyof TextInput) => ({
    value: form![key],
    onChange: (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => setForm({ ...form!, [key]: e.target.value }),
  });

  return (
    <div className="min-w-0 space-y-3">
      {form ? (
        <form onSubmit={submit} className="painel-leve max-w-[900px] space-y-3 p-4" aria-label="Editar texto">
          <label className="block space-y-1">
            <span className="text-sm font-semibold">Título</span>
            <input className="campo w-full" maxLength={limits.title} required {...field("title")} />
          </label>
          <label className="block space-y-1">
            <span className="text-sm font-semibold">Subtítulo</span>
            <input className="campo w-full" maxLength={limits.subtitle} {...field("subtitle")} />
          </label>
          <label className="block space-y-1">
            <span className="text-sm font-semibold">Texto da publicação</span>
            <textarea className="campo w-full text-[15px] leading-relaxed" required aria-describedby="post-text-count" {...field("body")} />
          </label>
          <p id="post-text-count" className={`text-xs ${count(form.body) > limits.body ? "erro" : "suave"}`}>
            {count(form.body)} de {limits.body} caracteres
          </p>
          <PostChips label="Boas práticas (prévia):" chips={ruleChips(preview)} />
          <div className="flex flex-wrap gap-2">
            <button type="submit" className="botao botao-primario" disabled={busy}>
              {busy ? "Salvando…" : "Salvar texto"}
            </button>
            <button type="button" className="botao" disabled={busy} onClick={() => setForm(null)}>
              Cancelar
            </button>
          </div>
        </form>
      ) : (
        <>
          <div className="painel-leve max-w-[75ch] whitespace-pre-line break-words p-4 text-[15px] leading-relaxed">{saved.body}</div>
          <PostChips label="Boas práticas:" chips={ruleChips(results)} />
          {editable && (
            <button
              type="button"
              className="botao"
              onClick={() => {
                setNote(null);
                setPreview(results);
                setForm(saved);
              }}
            >
              Editar texto
            </button>
          )}
        </>
      )}
      {note && <Notice tone={note.ok ? "success" : "error"}>{note.text}</Notice>}
    </div>
  );
}
