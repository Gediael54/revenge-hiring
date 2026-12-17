"use client";

import Image from "next/image";
import Notice from "@/components/Notice";
import { useMadeImage } from "@/components/useMadeImage";
import type { ImageOutcome } from "@/lib/posts/image";

export { BUSY_RETRY_MS } from "@/components/useMadeImage";

/**
 * The post's full image. When it does not exist yet, asks the server to make it (once) and shows a placeholder of
 * the same size meanwhile, so nothing below jumps.
 */
export default function PostImage({
  src,
  alt,
  width,
  height,
  make,
}: {
  src: string | null;
  alt: string;
  width: number;
  height: number;
  make: () => Promise<ImageOutcome>;
}) {
  const { state, message, retry } = useMadeImage(Boolean(src), make);
  if (src)
    return (
      <Image
        src={src}
        alt={alt}
        width={width}
        height={height}
        sizes="(min-width: 1024px) 540px, 100vw"
        priority
        className="h-auto w-full rounded-xl border-2"
        style={{ borderColor: "var(--borda)" }}
      />
    );
  return (
    <div className="space-y-2">
      <div
        className="flex w-full items-center justify-center rounded-xl border-2 border-dashed p-4 text-center text-sm"
        style={{ aspectRatio: `${width} / ${height}`, borderColor: "var(--borda)", background: "var(--painel)" }}
        aria-busy={state === "working"}
      >
        {state === "working" ? "Gerando a imagem… leva alguns segundos." : "Sem imagem por enquanto."}
      </div>
      {state === "error" && (
        <>
          <Notice tone="error">Não consegui gerar a imagem: {message}</Notice>
          <button type="button" className="botao" onClick={retry}>
            Tentar de novo
          </button>
        </>
      )}
    </div>
  );
}
