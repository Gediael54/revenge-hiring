"use client";

import Image from "next/image";
import { useState } from "react";
import FilterPill from "@/components/FilterPill";
import Notice from "@/components/Notice";
import OptionPicker from "@/components/OptionPicker";
import { carouselPdf } from "@/lib/posts/pdfFile";
import { STYLE_LABELS, STYLES, type StyleId } from "@/lib/posts/styles/script";
import { cleanTitle, pdfName } from "@/lib/posts/styles/title";
import { slidesZip } from "@/lib/posts/zip";

/** A set as the screen needs it: the slide URLs and what the re-check found. */
export type StudioSet = { urls: string[]; passed: boolean; problems: string[]; aiNote: string };
export type SetAnswer = { status: "ready"; passed: boolean } | { status: "missing" } | { status: "error"; message: string };
export type TitleAnswer = { ok: true; title: string } | { ok: false; message: string };

const OPTIONS = STYLES.map((s) => ({ value: s, label: STYLE_LABELS[s] }));

function save(bytes: Uint8Array, type: string, name: string) {
  const href = URL.createObjectURL(new Blob([bytes as BlobPart], { type }));
  const a = document.createElement("a");
  a.href = href;
  a.download = name;
  a.click();
  URL.revokeObjectURL(href);
}

async function fetchAll(urls: string[]): Promise<Uint8Array[]> {
  return Promise.all(
    urls.map(async (url, i) => {
      const res = await fetch(url);
      if (!res.ok) throw new Error(`slide ${i + 1}: ${res.status}`);
      return new Uint8Array(await res.arrayBuffer());
    }),
  );
}

/**
 * The carousel's images on the post screen (docs/posts.md, "Carousel"): the design selector (an OptionPicker in a
 * filter pill, docs/ui-rules.md), "Gerar imagens" (nothing is drawn before it), the slides in a row that wraps, each
 * with "Refazer este quadro", the publication title (the PDF's title and file name) and the downloads, shown only
 * when the set passed the image re-check.
 */
export default function CarouselStudio({
  count,
  captions,
  width,
  height,
  initialStyle,
  sets,
  legacy,
  title,
  zipName,
  generate,
  redo,
  saveTitle,
}: {
  count: number;
  captions: string[];
  width: number;
  height: number;
  initialStyle: StyleId;
  sets: Partial<Record<StyleId, StudioSet>>;
  /** slides of the old drawing (before the designs): shown until a set is made, never offered for download */
  legacy: string[] | null;
  title: string;
  zipName: string;
  generate: (style: StyleId) => Promise<SetAnswer>;
  redo: (style: StyleId, index: number) => Promise<SetAnswer>;
  saveTitle: (title: string) => Promise<TitleAnswer>;
}) {
  const [style, setStyle] = useState<StyleId>(initialStyle);
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState<"" | "set" | number>("");
  const [error, setError] = useState("");
  const [draft, setDraft] = useState(title);
  const [saved, setSaved] = useState(title);
  const [titleNote, setTitleNote] = useState<{ ok: boolean; text: string } | null>(null);
  const [downloading, setDownloading] = useState<"" | "pdf" | "zip" | "fail">("");
  const set = sets[style];
  const shown = set?.urls ?? (Object.keys(sets).length ? null : legacy);
  const box = { aspectRatio: `${width} / ${height}`, borderColor: "var(--borda)" };

  async function run(what: "set" | number) {
    setBusy(what);
    setError("");
    const answer = await (what === "set" ? generate(style) : redo(style, what)).catch((e: unknown): SetAnswer => ({ status: "error", message: String(e) }));
    if (answer.status === "error") setError(answer.message);
    else if (answer.status === "missing") setError("Esta publicação não tem roteiro de carrossel.");
    setBusy("");
  }

  async function keepTitle() {
    const clean = cleanTitle(draft);
    if (!clean) return setTitleNote({ ok: false, text: "O título precisa ter de 1 a 120 caracteres." });
    const answer = await saveTitle(clean).catch((e: unknown): TitleAnswer => ({ ok: false, message: String(e) }));
    if (!answer.ok) return setTitleNote({ ok: false, text: answer.message });
    setSaved(answer.title);
    setDraft(answer.title);
    setTitleNote({ ok: true, text: "Título salvo." });
  }

  async function download(kind: "pdf" | "zip", urls: string[]) {
    setDownloading(kind);
    try {
      if (kind === "pdf") save(await carouselPdf(await fetchAll(urls), width, height, saved), "application/pdf", pdfName(saved));
      else save(await slidesZip(urls), "application/zip", zipName);
      setDownloading("");
    } catch {
      setDownloading("fail");
    }
  }

  return (
    <section className="space-y-3" aria-label="Imagens do carrossel">
      <div className="flex flex-wrap items-center gap-2">
        <FilterPill label={`Design: ${STYLE_LABELS[style]}`} open={open} onOpenChange={setOpen}>
          <OptionPicker
            title="Design do carrossel"
            options={OPTIONS}
            selected={[style]}
            single
            onToggle={(v) => setStyle(v as StyleId)}
            onDone={() => setOpen(false)}
            onClose={() => setOpen(false)}
            doneLabel="Usar este design"
            note="Cada design gera um conjunto próprio de imagens."
          />
        </FilterPill>
        <button type="button" className="botao botao-primario" disabled={busy !== ""} onClick={() => void run("set")}>
          {busy === "set" ? "Gerando imagens…" : "Gerar imagens"}
        </button>
        {set?.passed && (
          <>
            <button type="button" className="botao" disabled={downloading === "pdf"} onClick={() => void download("pdf", set.urls)}>
              {downloading === "pdf" ? "Montando o PDF…" : "Baixar carrossel (PDF)"}
            </button>
            <button type="button" className="botao" disabled={downloading === "zip"} onClick={() => void download("zip", set.urls)}>
              {downloading === "zip" ? "Preparando imagens…" : "Baixar imagens"}
            </button>
          </>
        )}
      </div>

      <div className="flex flex-wrap items-end gap-2">
        <label className="flex min-w-0 flex-1 flex-col gap-1 text-sm font-semibold" style={{ flexBasis: "min(100%, 420px)" }}>
          Título da publicação
          <input className="campo" value={draft} maxLength={120} onChange={(e) => setDraft(e.target.value)} />
        </label>
        <button type="button" className="botao" disabled={draft === saved} onClick={() => void keepTitle()}>
          Salvar título
        </button>
      </div>
      {titleNote && <Notice tone={titleNote.ok ? "success" : "error"}>{titleNote.text}</Notice>}
      <p className="suave m-0 text-xs">O título vai no PDF e no nome do arquivo: {pdfName(saved)}</p>

      {error && <Notice tone="error">Não consegui gerar as imagens: {error}</Notice>}
      {set && !set.passed && (
        <Notice tone="warning">
          As imagens não passaram na conferência, por isso os downloads não aparecem. Refaça o quadro com problema ou gere de novo.
          {set.problems.length > 0 && (
            <ul className="m-0 mt-1 list-disc pl-5">
              {set.problems.slice(0, 5).map((p) => (
                <li key={p}>{p}</li>
              ))}
            </ul>
          )}
        </Notice>
      )}
      {set?.aiNote && <p className="suave m-0 text-xs">Alguns quadros foram desenhados sem IA ({set.aiNote}).</p>}
      {!set && legacy && shown && <p className="suave m-0 text-sm">Estas são as imagens do desenho antigo. Gere as imagens em um dos designs para baixar.</p>}

      <ol className="grid gap-3 [grid-template-columns:repeat(auto-fill,minmax(min(100%,200px),1fr))]" aria-label={`Carrossel de ${count} quadros`}>
        {shown
          ? shown.map((src, i) => (
              <li key={src} className="min-w-0 space-y-1">
                <Image
                  src={src}
                  alt={`Quadro ${i + 1} de ${shown.length}: ${captions[i] ?? ""}`}
                  width={width}
                  height={height}
                  sizes="(min-width: 1024px) 280px, (min-width: 640px) 33vw, 100vw"
                  priority={i < 4}
                  className="h-auto w-full rounded-xl border-2"
                  style={box}
                />
                {set && (
                  <button type="button" className="botao w-full" disabled={busy !== ""} onClick={() => void run(i)}>
                    {busy === i ? "Refazendo…" : "Refazer este quadro"}
                  </button>
                )}
              </li>
            ))
          : Array.from({ length: count }, (_, i) => (
              <li key={i} className="min-w-0">
                <div
                  className="flex w-full items-center justify-center rounded-xl border-2 border-dashed p-3 text-center text-sm"
                  style={{ ...box, background: "var(--painel)" }}
                  aria-busy={busy === "set"}
                >
                  {i ? `Quadro ${i + 1}` : busy === "set" ? "Gerando as imagens… leva alguns segundos." : "Escolha o design e clique em Gerar imagens."}
                </div>
              </li>
            ))}
      </ol>
      {downloading === "fail" && (
        <span role="alert" className="erro text-sm">
          Não consegui baixar. Tente de novo.
        </span>
      )}
    </section>
  );
}
