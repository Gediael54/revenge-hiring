import { afterEach, describe, expect, it, vi } from "vitest";
import { dispararRobo } from "@/lib/github";

afterEach(() => {
  delete process.env.GITHUB_TOKEN;
  delete process.env.GITHUB_REPOSITORIO;
});

describe("dispararRobo", () => {
  it("sem token não chama o GitHub", async () => {
    const f = vi.fn();
    expect(await dispararRobo({}, f)).toBe(false);
    expect(f).not.toHaveBeenCalled();
  });
  it("chama o workflow_dispatch do robo.yml na main", async () => {
    process.env.GITHUB_TOKEN = "t";
    process.env.GITHUB_REPOSITORIO = "dono/repo";
    const f = vi.fn(async () => new Response(null, { status: 204 }));
    expect(await dispararRobo({ so_pedidos: "true" }, f as unknown as typeof fetch)).toBe(true);
    const [url, init] = f.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("https://api.github.com/repos/dono/repo/actions/workflows/robo.yml/dispatches");
    expect(JSON.parse(String(init.body))).toEqual({ ref: "main", inputs: { so_pedidos: "true" } });
    expect((init.headers as Record<string, string>).Authorization).toBe("Bearer t");
  });
  it("falha do GitHub vira false", async () => {
    process.env.GITHUB_TOKEN = "t";
    process.env.GITHUB_REPOSITORIO = "dono/repo";
    const f = vi.fn(async () => new Response("x", { status: 403 }));
    expect(await dispararRobo({}, f as unknown as typeof fetch)).toBe(false);
  });
});
