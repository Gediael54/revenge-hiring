import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const getSession = vi.fn();
vi.mock("@/lib/supabase/server", () => ({ supabaseServidor: async () => ({ auth: { getSession } }) }));

import { API_DOWN, callApi, SIGNED_OUT } from "@/lib/api";

const fetchMock = vi.fn();
const reply = (status: number, body: unknown) =>
  fetchMock.mockResolvedValueOnce(new Response(typeof body === "string" ? body : JSON.stringify(body), { status }));

beforeEach(() => {
  vi.stubGlobal("fetch", fetchMock);
  vi.stubEnv("API_URL", "http://api");
  getSession.mockResolvedValue({ data: { session: { access_token: "tok" } } });
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
  fetchMock.mockReset();
});

describe("callApi", () => {
  it("posts the body with the person's own token and returns the answer", async () => {
    reply(200, { report: { historias: [] } });
    expect(await callApi("/profiles/raw-text", { text: "x" })).toEqual({ data: { report: { historias: [] } } });
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("http://api/profiles/raw-text");
    expect(init).toMatchObject({ method: "POST", body: '{"text":"x"}', cache: "no-store" });
    expect(init.headers).toEqual({ Authorization: "Bearer tok", "Content-Type": "application/json" });
  });

  it("gets without a body", async () => {
    reply(200, { questions: [] });
    await callApi("/profiles/interview?scope=base");
    expect(fetchMock.mock.calls[0][1]).toMatchObject({ method: "GET", body: undefined });
  });

  it("shows the API's message for the person", async () => {
    reply(422, { detail: "Escreva ou cole algum texto." });
    expect(await callApi("/x", {})).toEqual({ erro: "Escreva ou cole algum texto.", status: 422 });
  });

  it("saves part of a record with PATCH", async () => {
    reply(200, { message: "Status atualizado." });
    expect(await callApi("/jobs/7", { status: "Nova" }, "PATCH")).toEqual({ data: { message: "Status atualizado." } });
    expect(fetchMock.mock.lastCall![1]).toMatchObject({ method: "PATCH", body: '{"status":"Nova"}' });
  });

  it("removes a record with DELETE, without a body", async () => {
    reply(200, { message: "Site removido." });
    expect(await callApi("/career-sites/2", undefined, "DELETE")).toEqual({ data: { message: "Site removido." } });
    expect(fetchMock.mock.lastCall![1]).toMatchObject({ method: "DELETE", body: undefined });
  });

  it("hides anything else behind one message", async () => {
    reply(422, { detail: [{ loc: ["body"], msg: "invalid" }] });
    reply(500, { detail: "Internal" });
    reply(502, "<html>bad gateway</html>");
    reply(200, "not json");
    for (const status of [422, 500, 502, 200]) expect(await callApi("/x")).toEqual({ erro: API_DOWN, status });
  });

  it("answers without calling when the API cannot be reached or nobody is signed in", async () => {
    fetchMock.mockRejectedValueOnce(new TypeError("fetch failed"));
    expect(await callApi("/x")).toEqual({ erro: API_DOWN });
    getSession.mockResolvedValueOnce({ data: { session: null } });
    expect(await callApi("/x")).toEqual({ erro: SIGNED_OUT });
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
});
