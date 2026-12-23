"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { API_DOWN } from "@/lib/messages";
import type { JobList, Status } from "@/lib/tipos";

export const TYPING_MS = 400;

/**
 * The job list the API answers for `query` (lib/vagas.ts, listQuery), starting from the one the page came with
 * (`initial`, for `initialQuery`). While a new answer is on its way the last one stays on the screen; a newer
 * query cancels the one before. `typing`: the search text is changing, so wait for a pause.
 */
export function useJobList(initial: JobList, initialQuery: string, query: string, typing: boolean) {
  const [list, setList] = useState(initial);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [round, setRound] = useState(0);
  const answered = useRef<string | null>(initialQuery);

  useEffect(() => {
    if (answered.current === query) {
      setError("");
      return;
    }
    const abort = new AbortController();
    setBusy(true);
    const timer = setTimeout(
      async () => {
        let problem = "";
        try {
          const response = await fetch(`/api/jobs?${query}`, { signal: abort.signal });
          const body = await response.json();
          if (abort.signal.aborted) return;
          if (response.ok) {
            answered.current = query;
            setList(body);
          } else problem = body.error;
        } catch {
          if (abort.signal.aborted) return;
          problem = API_DOWN;
        }
        setError(problem);
        setBusy(false);
      },
      typing ? TYPING_MS : 0,
    );
    return () => {
      clearTimeout(timer);
      abort.abort();
      setBusy(false);
    };
    // `typing` only says how long to wait when the query changes
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [query, round]);

  /** Asks again for the same query (something changed in the database, or the last try failed). */
  const refresh = useCallback(() => {
    answered.current = null;
    setRound((n) => n + 1);
  }, []);
  /** Shows a job's new status at once, before the API's next answer. */
  const showStatus = useCallback(
    (id: number, status: Status) => setList((l) => ({ ...l, jobs: l.jobs.map((j) => (j.id === id ? { ...j, status } : j)) })),
    [],
  );
  return { list, busy, error, refresh, showStatus };
}
