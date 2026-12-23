import { supabaseServidor } from "@/lib/supabase/server";

/**
 * The backend (api/, FastAPI) as the signed-in person: the site's server sends the person's own access token, and
 * the API reads and writes the database as them (RLS applies). The site keeps no business rule of these flows: it
 * passes what was typed and shows what comes back, including the API's messages ("detail", in Portuguese).
 */
export const API_DOWN = "Não deu para falar com o servidor. Tente de novo.";
export const SIGNED_OUT = "Entre de novo para continuar.";

/** `status`: the API's HTTP status (404: not found); absent when the API did not answer or nobody is signed in. */
export type ApiResult<T> = { data: T; erro?: undefined } | { data?: undefined; erro: string; status?: number };

/** GET without a body, POST with one; `method` for the others (PATCH saves part of a record, PUT all of it, DELETE removes it). */
export async function callApi<T>(path: string, body?: unknown, method?: "PATCH" | "PUT" | "DELETE"): Promise<ApiResult<T>> {
  const supabase = await supabaseServidor();
  const {
    data: { session },
  } = await supabase.auth.getSession();
  if (!session) return { erro: SIGNED_OUT };
  let response: Response;
  try {
    response = await fetch(`${process.env.API_URL}${path}`, {
      method: method ?? (body === undefined ? "GET" : "POST"),
      headers: { Authorization: `Bearer ${session.access_token}`, "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
      cache: "no-store",
    });
  } catch {
    return { erro: API_DOWN };
  }
  const answer = await response.json().catch(() => null);
  if (response.ok && answer !== null) return { data: answer as T };
  const detail = answer?.detail;
  // a message for the person comes as a string; anything else (validation lists, HTML of a proxy) is not shown
  return { erro: response.status < 500 && typeof detail === "string" ? detail : API_DOWN, status: response.status };
}
