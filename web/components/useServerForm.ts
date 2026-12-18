"use client";

import { type FormEvent, useRef, useState } from "react";

/** Shown when the action could not be reached or failed on the server (network down, server error). */
export const SEND_FAILED = "Não foi possível enviar. Confira a conexão e tente de novo.";

/**
 * Runs a form's server action and keeps its result and "sending" flag in plain state, outside any transition.
 *
 * Why not `useActionState` (issue #37): its state and `isPending` only change when the transition that ran the action
 * commits, and that transition also carries the router update Next.js dispatches for every server action. With the
 * React build vendored by Next.js 15.5 (19.2.0-canary-0bdb9206-20250818) that transition sometimes suspends and is
 * never retried although the action answered (vercel/next.js#86055, facebook/react#35399), so the button stayed on
 * "Enviando…" for good. Here the result is set by an ordinary update once the action's promise resolves, which always
 * commits (and makes React retry the stranded router update).
 *
 * The form is cleared after a success only: on an error, what the person typed stays in the boxes. A form whose
 * fields are the saved record itself (Meu perfil) passes `reset: false`, so they keep the values just saved.
 */
export function useServerForm<S extends { erro?: string }>(
  action: (prev: S, fd: FormData) => Promise<S>,
  initial: S,
  { reset = true }: { reset?: boolean } = {},
) {
  const [state, setState] = useState(initial);
  const [pending, setPending] = useState(false);
  const latest = useRef(initial);
  const busy = useRef(false);

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (busy.current) return;
    busy.current = true;
    const form = e.currentTarget;
    setPending(true);
    let next: S;
    try {
      next = await action(latest.current, new FormData(form));
    } catch {
      next = { erro: SEND_FAILED } as S;
    }
    latest.current = next;
    busy.current = false;
    if (!next.erro && reset) form.reset();
    setState(next);
    setPending(false);
  }

  return [state, onSubmit, pending] as const;
}
