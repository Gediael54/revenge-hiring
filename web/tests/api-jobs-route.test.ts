import { NextRequest } from "next/server";
import { expect, it, vi } from "vitest";

const callApi = vi.fn();
vi.mock("@/lib/api", () => ({ callApi: (path: string) => callApi(path) }));

import { GET } from "@/app/api/jobs/route";

const get = () => GET(new NextRequest("http://site/api/jobs?stack=C%2B%2B&stack=Go"));

it("passes the query to the API and its answer back", async () => {
  callApi.mockResolvedValueOnce({ data: { total: 3 } });
  const r = await get();
  expect(callApi).toHaveBeenCalledWith("/jobs?stack=C%2B%2B&stack=Go");
  expect([r.status, await r.json(), r.headers.get("Cache-Control")]).toEqual([200, { total: 3 }, "no-store"]);
});

it("passes the message and the status of a refusal; without an answer, 502", async () => {
  callApi.mockResolvedValueOnce({ erro: "Sem perfil.", status: 404 });
  let r = await get();
  expect([r.status, await r.json()]).toEqual([404, { error: "Sem perfil." }]);
  callApi.mockResolvedValueOnce({ erro: "Fora do ar." });
  r = await get();
  expect(r.status).toBe(502);
});
