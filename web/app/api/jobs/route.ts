import type { NextRequest } from "next/server";
import { callApi } from "@/lib/api";
import type { JobList } from "@/lib/tipos";

/** The job list for the browser: the same query, sent to the API as the signed-in person (GET /jobs). */
export async function GET(req: NextRequest) {
  const r = await callApi<JobList>(`/jobs?${req.nextUrl.searchParams}`);
  if (r.erro !== undefined) return Response.json({ error: r.erro }, { status: r.status ?? 502 });
  return Response.json(r.data, { headers: { "Cache-Control": "no-store" } });
}
