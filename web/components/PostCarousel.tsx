"use client";

import Image from "next/image";
import Notice from "@/components/Notice";
import { useMadeImage } from "@/components/useMadeImage";
import type { ImageOutcome } from "@/lib/posts/image";

/**
 * A carousel post's slides in a row that wraps (no inner scrollbar, docs/ui-rules.md rule 1). When the slides do
 * not exist yet, asks the server to make them (once) and shows placeholders of the same size meanwhile.
 */
export default function PostCarousel({
  slides,
  count,
  captions,
  width,
  height,
  make,
}: {
  slides: string[] | null;
  count: number;
  captions: string[];
  width: number;
  height: number;
  make: () => Promise<ImageOutcome>;
}) {
  const { state, message, retry } = useMadeImage(Boolean(slides?.length), make);
  const box = { aspectRatio: `${width} / ${height}`, borderColor: "var(--borda)" };
  return (
    <div className="space-y-2">
      <ol className="grid gap-3 [grid-template-columns:repeat(auto-fill,minmax(min(100%,200px),1fr))]" aria-label={`Carrossel de ${count} slides`}>
        {slides?.length
          ? slides.map((src, i) => (
              <li key={src} className="min-w-0">
                <Image
                  src={src}
                  alt={`Slide ${i + 1} de ${slides.length}: ${captions[i] ?? ""}`}
                  width={width}
                  height={height}
                  sizes="(min-width: 1024px) 280px, (min-width: 640px) 33vw, 100vw"
                  priority={i < 4}
                  className="h-auto w-full rounded-xl border-2"
                  style={box}
                />
              </li>
            ))
          : Array.from({ length: count }, (_, i) => (
              <li key={i} className="min-w-0">
                <div
                  className="flex w-full items-center justify-center rounded-xl border-2 border-dashed p-3 text-center text-sm"
                  style={{ ...box, background: "var(--painel)" }}
                  aria-busy={state === "working"}
                >
                  {i ? `Slide ${i + 1}` : state === "working" ? "Gerando os slides… leva alguns segundos." : "Sem slides por enquanto."}
                </div>
              </li>
            ))}
      </ol>
      {state === "error" && (
        <>
          <Notice tone="error">Não consegui gerar os slides: {message}</Notice>
          <button type="button" className="botao" onClick={retry}>
            Tentar de novo
          </button>
        </>
      )}
    </div>
  );
}
