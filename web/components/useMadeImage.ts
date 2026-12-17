"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import type { ImageOutcome } from "@/lib/posts/image";

/** Waits between tries while another request is making the same image. */
export const BUSY_RETRY_MS = 4000;
const MAX_BUSY_TRIES = 15;

/**
 * Asks the server to make a post's image (or carousel) once when it does not exist yet, waits while another request
 * holds it, and refreshes the page when it is ready. `retry` starts over after an error.
 */
export function useMadeImage(ready: boolean, make: () => Promise<ImageOutcome>) {
  const router = useRouter();
  const [state, setState] = useState<"idle" | "working" | "error">(ready ? "idle" : "working");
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
    if (ready || asked.current) return;
    asked.current = true;
    void run(0);
  }, [ready, run]);

  return { state, message, retry: () => void run(0) };
}
