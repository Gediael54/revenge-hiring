"use client";

import Image from "next/image";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import Notice from "@/components/Notice";
import type { ImageOutcome } from "@/lib/posts/image";

/** Waits between tries while another request is making the same image. */
export const BUSY_RETRY_MS = 4000;
const MAX_BUSY_TRIES = 15;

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
  const router = useRouter();
  const [state, setState] = useState<"idle" | "working" | "error">(src ? "idle" : "working");
  const [message, setMessage] = useState("");

  const run = useCallback(
    async (tries: number) => {
      setState("working");
      const outcome = await make().catch((e: unknown): ImageOutcome => ({ status: "error", message: String(e) }));
      if (outcome.status === "ready") return router.refresh();
      if (outcome.status === "busy" && tries < MAX_BUSY_TRIES) {
        setTimeout(() => void run(tries + 1), BUSY_RETRY_MS);
        return;
      }
      setMessage(outcome.status === "error" ? outcome.message : "A imagem não ficou pronta.");
      setState("error");
    },
    [make, router],
  );

  // once per page: re-renders (a new router object, the state changes) must not ask again
  const asked = useRef(false);
  useEffect(() => {
    if (src || asked.current) return;
    asked.current = true;
    void run(0);
  }, [src, run]);

  const box = { aspectRatio: `${width} / ${height}` };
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
        style={{ ...box, borderColor: "var(--borda)", background: "var(--painel)" }}
        aria-busy={state === "working"}
      >
        {state === "working" ? "Gerando a imagem… leva alguns segundos." : "Sem imagem por enquanto."}
      </div>
      {state === "error" && (
        <>
          <Notice tone="error">Não consegui gerar a imagem: {message}</Notice>
          <button type="button" className="botao" onClick={() => void run(0)}>
            Tentar de novo
          </button>
        </>
      )}
    </div>
  );
}
