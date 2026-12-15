import { describe, expect, it, vi } from "vitest";
import { checkPage, findDuplicate, isPublicUrl, looksLikeJobsPage, normalizeUrl } from "@/lib/careerSites";

const sites = [
  { empresa: "Itaú", url: "https://vemproitau.gupy.io/", sistema: "Gupy" },
  { empresa: "Onetopia", url: "https://onetopia.com.br/carreiras/#vagas", sistema: "Página (Claude)" },
];

describe("normalizeUrl", () => {
  it("ignores protocol, www, query, hash and trailing slash", () => {
    expect(normalizeUrl("https://www.Onetopia.com.br/carreiras/?a=1#vagas")).toBe("onetopia.com.br/carreiras");
    expect(normalizeUrl("not a url ")).toBe("not a url");
  });
});

describe("findDuplicate", () => {
  it("finds by page or by company name, ignoring accents and case", () => {
    expect(findDuplicate(sites, "Outra", "http://onetopia.com.br/carreiras")?.empresa).toBe("Onetopia");
    expect(findDuplicate(sites, "itau", "https://itau.com.br/carreiras")?.sistema).toBe("Gupy");
    expect(findDuplicate(sites, "Nova", "https://nova.com/jobs")).toBeNull();
    expect(findDuplicate(sites, "", "https://nova.com/jobs")).toBeNull();
  });
});

describe("looksLikeJobsPage", () => {
  it("reads visible text only", () => {
    expect(looksLikeJobsPage("<h1>Trabalhe conosco</h1>")).toBe(true);
    expect(looksLikeJobsPage("<p>Open positions</p>")).toBe(true);
    expect(looksLikeJobsPage("<script>var vagas=1</script><p>Sobre nós</p>")).toBe(false);
  });
});

describe("checkPage", () => {
  it("ok with or without job signs, error status and network failure", async () => {
    const ok = vi.fn(async () => new Response("<p>Vagas abertas</p>", { status: 200 }));
    expect(await checkPage("https://x", ok as unknown as typeof fetch)).toEqual({ ok: true, looksLikeJobs: true });
    const home = vi.fn(async () => new Response("<p>Bem-vindo</p>", { status: 200 }));
    expect(await checkPage("https://x", home as unknown as typeof fetch)).toEqual({ ok: true, looksLikeJobs: false });
    const notFound = vi.fn(async () => new Response("", { status: 404 }));
    expect(await checkPage("https://x", notFound as unknown as typeof fetch)).toEqual({ ok: false, reason: "a página respondeu com erro 404" });
    const down = vi.fn(async () => {
      throw new Error("x");
    });
    expect((await checkPage("https://x", down as unknown as typeof fetch)).ok).toBe(false);
  });
});

describe("isPublicUrl (SSRF guard)", () => {
  it("blocks internal addresses and other schemes", () => {
    for (const bad of ["http://localhost/x", "http://127.0.0.1:3000", "http://10.0.0.5", "http://192.168.1.1", "http://172.20.0.1",
      "http://169.254.169.254/latest/meta-data", "http://[::1]/", "http://2130706433/", "file:///etc/passwd", "ftp://x.com", "nada",
      "http://db.internal", "http://[fd00::1]/"]) {
      expect(isPublicUrl(bad, false), bad).toBe(false);
    }
    expect(isPublicUrl("https://onetopia.com.br/carreiras", false)).toBe(true);
    expect(isPublicUrl("http://127.0.0.1:3000/login", true)).toBe(true);
  });
  it("checkPage refuses blocked addresses before any request", async () => {
    const f = vi.fn();
    const prev = process.env.ALLOW_PRIVATE_URLS;
    delete process.env.ALLOW_PRIVATE_URLS;
    expect(await checkPage("http://169.254.169.254/", f as unknown as typeof fetch)).toEqual({ ok: false, reason: "esse endereço não é permitido" });
    expect(f).not.toHaveBeenCalled();
    if (prev !== undefined) process.env.ALLOW_PRIVATE_URLS = prev;
  });
});
