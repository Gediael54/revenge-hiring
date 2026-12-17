import { describe, expect, it, vi } from "vitest";
import { chartLayout, chartSvg, codeBackground, random, seedOf, shapesSvg } from "@/lib/posts/background";
import { GATEWAY_URL, generateBackground, imagePrompt, sniff } from "@/lib/posts/gateway";
import { supabaseCarouselStore, supabaseStore, CACHE_SECONDS } from "@/lib/posts/store";
import type { ImageSet } from "@/lib/posts/styles/sets";
import type { ImageModel } from "@/lib/posts/types";
import { carouselChip, discardedNote, downloadName, firstLine, gatewayToken, imageUrl, postDate, rejectedNote } from "@/lib/posts/view";

const PNG = Uint8Array.from([0x89, 0x50, 0x4e, 0x47, 0, 0, 0, 0]);
const STATS = [
  { label: "Python", share: 0.6 },
  { label: "Airflow", share: 0.4 },
  { label: "Tiny", share: -1 },
  { label: "Over", share: 3 },
  { label: "E", share: 0.1 },
  { label: "Sixth", share: 0.05 },
];

describe("code backgrounds", () => {
  it("seeds and random numbers are stable", () => {
    expect(seedOf("airflow")).toBe(seedOf("airflow"));
    expect(seedOf("airflow")).not.toBe(seedOf("kafka"));
    const a = random(42);
    const b = random(42);
    const seq = [a(), a(), a()];
    expect([b(), b(), b()]).toEqual(seq);
    expect(seq.every((x) => x >= 0 && x < 1)).toBe(true);
  });

  it("the same topic draws the same shapes; another topic draws others", () => {
    const one = shapesSvg("airflow", 1080, 1350);
    expect(shapesSvg("airflow", 1080, 1350)).toBe(one);
    expect(shapesSvg("kafka", 1080, 1350)).not.toBe(one);
    expect(one).toMatch(/^<svg xmlns="http:\/\/www.w3.org\/2000\/svg" width="1080" height="1350"/);
    expect(one).toContain("<circle");
    expect(one).toContain("<rect");
    expect(one).not.toMatch(/<text/); // no text: the composer writes it
  });

  it("lays the chart out: five rows at most, shares clamped, the topic highlighted", () => {
    const bars = chartLayout(STATS, "Airflow", 1000, 1000);
    expect(bars.map((b) => b.label)).toEqual(["Python", "Airflow", "Tiny", "Over", "E"]);
    expect(bars[1].highlight).toBe(true);
    expect(bars[0].width).toBe(504);
    expect(bars[2].width).toBe(20); // never thinner than 2% of the width
    expect(bars[3].width).toBe(840);
    expect(chartLayout([], "x", 100, 100)).toEqual([]);
    const svg = chartSvg(STATS, "Airflow", 1000, 1000);
    expect(svg).toContain("#e9c46a");
    expect(svg.match(/<rect /g)).toHaveLength(11);
  });

  it("picks the style, with shapes when there is no data for a chart", () => {
    const post = { topic_key: "airflow", topic_label: "Airflow", stats: STATS };
    expect(codeBackground("chart", post, 100, 100)).toBe(chartSvg(STATS, "Airflow", 100, 100));
    expect(codeBackground("chart", { ...post, stats: [] }, 100, 100)).toBe(shapesSvg("airflow", 100, 100));
    expect(codeBackground("shapes", post, 100, 100)).toBe(shapesSvg("airflow", 100, 100));
  });
});

describe("gateway", () => {
  const model: ImageModel = { id: "bytedance/seedream-5.5", provider: "vercel_ai_gateway", price_usd: 0.02, request_params: { size: "1440x1800" } };
  const ok = (body: unknown, headers: Record<string, string> = {}) =>
    new Response(JSON.stringify(body), { status: 200, headers: { "content-type": "application/json", ...headers } });

  it("builds the prompt with only the cleaned topic", () => {
    expect(imagePrompt("about {topic}; again {topic}", "Kafka <script>")).toBe("about Kafka script; again Kafka script");
    expect(imagePrompt("about {topic}", "C# / .NET")).toBe("about C# / .NET");
    expect(imagePrompt("about {topic}", "!!!")).toBe("about software");
  });

  it("sniffs image formats", () => {
    expect(sniff(PNG)).toBe("image/png");
    expect(sniff(Uint8Array.from([0xff, 0xd8, 0xff]))).toBe("image/jpeg");
    expect(sniff(Uint8Array.from([0x52, 0x49, 0x46, 0x46, 0, 0, 0, 0, 0x57, 0x45, 0x42, 0x50]))).toBe("image/webp");
    expect(sniff(Uint8Array.from([0x52, 0x49, 0x46, 0x46, 0, 0, 0, 0, 0x41, 0x56]))).toBeNull();
    expect(sniff(Uint8Array.from([1, 2, 3]))).toBeNull();
  });

  it("asks for one base64 image with the model's extra params", async () => {
    const fetcher = vi.fn(async () => ok({ id: "gen_1", created: 1, data: [{ b64_json: Buffer.from(PNG).toString("base64") }] }));
    const g = await generateBackground(model, "a prompt", "tok", fetcher as unknown as typeof fetch);
    expect(g.mediaType).toBe("image/png");
    expect(Array.from(g.bytes)).toEqual(Array.from(PNG));
    expect(g.generationId).toBe("gen_1");
    expect(g.raw).toEqual({ id: "gen_1", created: 1 });
    const [url, init] = fetcher.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe(`${GATEWAY_URL}/images/generations`);
    expect((init.headers as Record<string, string>).Authorization).toBe("Bearer tok");
    expect(JSON.parse(String(init.body))).toEqual({ size: "1440x1800", model: model.id, prompt: "a prompt", n: 1, response_format: "b64_json" });
  });

  it("downloads an image given by URL and takes the generation id from the header", async () => {
    const fetcher = vi.fn(async (url: string) =>
      url.endsWith("/images/generations") ? ok({ data: [{ url: "https://cdn.example/x.png" }] }, { "x-generation-id": "gen_h" }) : new Response(PNG),
    );
    const g = await generateBackground(model, "p", "t", fetcher as unknown as typeof fetch);
    expect(g.generationId).toBe("gen_h");
    expect(g.mediaType).toBe("image/png");
  });

  it("fails with a short reason", async () => {
    const run = (f: (url: string) => Response) => generateBackground(model, "p", "t", (async (u: string) => f(u)) as unknown as typeof fetch);
    await expect(run(() => new Response("no card", { status: 403 }))).rejects.toThrow("gateway 403: no card");
    await expect(run(() => ok({ data: [] }))).rejects.toThrow("without an image");
    await expect(run(() => ok({}))).rejects.toThrow("without an image");
    await expect(run(() => ok({ data: [{ b64_json: Buffer.from("text").toString("base64") }] }))).rejects.toThrow("unknown format");
    await expect(run((u) => (u.endsWith("generations") ? ok({ data: [{ url: "https://x/y" }] }) : new Response("", { status: 404 })))).rejects.toThrow(
      "image download 404",
    );
    const noId = await run(() => ok({ data: [{ b64_json: Buffer.from(PNG).toString("base64") }] }));
    expect(noId.generationId).toBeNull();
  });
});

describe("view helpers", () => {
  it("builds the public image URL", () => {
    expect(imageUrl("p 1/2-x.png", "https://s.supabase.co/")).toBe("https://s.supabase.co/storage/v1/object/public/post-images/p%201/2-x.png");
    vi.stubEnv("NEXT_PUBLIC_SUPABASE_URL", "http://127.0.0.1:54321");
    expect(imageUrl("a.png")).toBe("http://127.0.0.1:54321/storage/v1/object/public/post-images/a.png");
    vi.stubEnv("NEXT_PUBLIC_SUPABASE_URL", undefined as unknown as string);
    expect(imageUrl("a.png")).toBe("/storage/v1/object/public/post-images/a.png");
    vi.unstubAllEnvs();
  });

  it("first line, date, file name and the rejected note", () => {
    expect(firstLine("\n\n  Gancho forte  \nresto")).toBe("Gancho forte");
    expect(firstLine("")).toBe("");
    expect(postDate("2026-12-16")).toBe("16/12/2026");
    expect(downloadName("2026-12-16T10:00", "Migração de Dados!")).toBe("publicacao-2026-12-16-migracao-de-dados.png");
    expect(downloadName("2026-12-16", "!!!")).toBe("publicacao-2026-12-16.png");
    expect(downloadName("2026-12-16", "Airflow", "pdf")).toBe("publicacao-2026-12-16-airflow.pdf");
    expect(carouselChip(6)).toBe("carrossel · 6");
    expect(rejectedNote(1)).toBe("1 rascunho não passou nas regras de boas práticas e ficou de fora.");
    expect(rejectedNote(3)).toBe("3 rascunhos não passaram nas regras de boas práticas e ficaram de fora.");
    expect(discardedNote(1)).toBe("1 rascunho descartado por você.");
    expect(discardedNote(2)).toBe("2 rascunhos descartados por você.");
  });

  it("gateway credential: the request's OIDC header first, then the env vars", () => {
    expect(gatewayToken("hdr", { AI_GATEWAY_API_KEY: "key" })).toBe("hdr");
    expect(gatewayToken(null, { AI_GATEWAY_API_KEY: "key", VERCEL_OIDC_TOKEN: "oidc" })).toBe("key");
    expect(gatewayToken(null, { VERCEL_OIDC_TOKEN: "oidc" })).toBe("oidc");
    expect(gatewayToken("", {})).toBeUndefined();
    vi.stubEnv("VERCEL_OIDC_TOKEN", "from-env");
    vi.stubEnv("AI_GATEWAY_API_KEY", "");
    expect(gatewayToken(null)).toBe("from-env");
    vi.unstubAllEnvs();
  });
});

/** A chainable fake of the parts of the Supabase client the store uses; records every call. */
function fakeClient(results: Record<string, { data?: unknown; error?: { message: string } | null }>) {
  const calls: unknown[][] = [];
  const chain = (table: string): Record<string, unknown> => {
    const q: Record<string, unknown> = {};
    for (const m of ["select", "update", "eq", "is", "or", "order"]) {
      q[m] = (...a: unknown[]) => {
        calls.push([table, m, ...a]);
        if (m === "update") q.kind = "update";
        return q;
      };
    }
    const result = () => results[`${table}.${q.kind ?? "select"}`] ?? { data: null, error: null };
    q.maybeSingle = async () => result();
    q.single = async () => result();
    q.then = (resolve: (v: unknown) => void) => resolve(result());
    return q;
  };
  const upload = vi.fn(async () => results["storage.upload"] ?? { error: null });
  const download = vi.fn(async () => results["storage.download"] ?? { data: null, error: null });
  const client = { from: (t: string) => chain(t), storage: { from: (b: string) => (calls.push(["storage", b]), { upload, download }) } };
  return { client: client as unknown as Parameters<typeof supabaseStore>[0], calls, upload, download };
}

describe("supabase store", () => {
  it("loads, claims, reads settings, uploads and saves", async () => {
    const { client, calls, upload } = fakeClient({
      "posts.select": { data: { id: 7 } },
      "posts.update": { data: [{ id: 7 }] },
      "image_settings.select": { data: { source: "ai", model: { id: "m" } } },
    });
    const store = supabaseStore(client);
    expect(await store.load(7)).toEqual({ id: 7 });
    expect(await store.claim(7, "NOW", "OLD")).toBe(true);
    expect(calls).toContainEqual(["posts", "or", "image_claimed_at.is.null,image_claimed_at.lt.OLD"]);
    expect(await store.settings()).toEqual({ settings: { source: "ai" }, model: { id: "m" } });
    await store.upload("p/1.png", PNG);
    expect(upload).toHaveBeenCalledWith("p/1.png", PNG, { contentType: "image/png", cacheControl: CACHE_SECONDS, upsert: false });
    expect(calls).toContainEqual(["storage", "post-images"]);
    await store.upload("p/1.pdf", PNG, "application/pdf");
    expect(upload).toHaveBeenLastCalledWith("p/1.pdf", PNG, { contentType: "application/pdf", cacheControl: CACHE_SECONDS, upsert: false });
    await store.save(7, { image_error: "" });
    expect(calls).toContainEqual(["posts", "update", { image_error: "" }]);
  });

  it("missing rows and lost claims", async () => {
    const store = supabaseStore(fakeClient({ "posts.update": { data: null } }).client);
    expect(await store.load(1)).toBeNull();
    expect(await store.claim(1, "a", "b")).toBe(false);
  });

  it("turns Supabase errors into exceptions", async () => {
    const error = { message: "denied" };
    const store = supabaseStore(
      fakeClient({ "posts.select": { error }, "posts.update": { error }, "image_settings.select": { error }, "storage.upload": { error } }).client,
    );
    await expect(store.load(1)).rejects.toThrow("post: denied");
    await expect(store.claim(1, "a", "b")).rejects.toThrow("claim: denied");
    await expect(store.settings()).rejects.toThrow("image settings: denied");
    await expect(store.upload("x", PNG)).rejects.toThrow("upload: denied");
    await expect(store.save(1, {})).rejects.toThrow("save: denied");
  });
});

describe("supabase carousel store", () => {
  it("reads the checks in order, downloads a slide, saves the sets, the profile's style and the title", async () => {
    const { client, calls, download } = fakeClient({
      "posts.select": { data: { id: 7 } },
      "image_checks.select": { data: [{ id: "size" }] },
      "storage.download": { data: new Blob([PNG]) },
    });
    const store = supabaseCarouselStore(client);
    expect(await store.load(7)).toEqual({ id: 7 });
    expect(await store.checks()).toEqual([{ id: "size" }]);
    expect(calls).toContainEqual(["image_checks", "order", "position"]);
    expect(Array.from(await store.download("p1/7-a-1.png"))).toEqual(Array.from(PNG));
    expect(download).toHaveBeenCalledWith("p1/7-a-1.png");
    const set = { slide_paths: ["p1/7-a-1.png", "p1/7-a-2.png"] } as unknown as ImageSet;
    await store.saveSets(7, { rabisco: set }, "rabisco");
    // the cover of the shown set is the post's thumbnail
    expect(calls).toContainEqual(["posts", "update", { image_sets: { rabisco: set }, image_style: "rabisco", image_path: "p1/7-a-1.png" }]);
    await store.saveSets(7, {}, "diagrama");
    expect(calls).toContainEqual(["posts", "update", { image_sets: {}, image_style: "diagrama", image_path: null }]);
    await store.rememberStyle("p1", "diagrama");
    expect(calls).toContainEqual(["perfis", "update", { carousel_style: "diagrama" }]);
    expect(calls).toContainEqual(["perfis", "eq", "id", "p1"]);
    await store.saveTitle(7, "Meu título");
    expect(calls).toContainEqual(["posts", "update", { publication_title: "Meu título" }]);
  });

  it("turns Supabase errors into exceptions", async () => {
    const error = { message: "denied" };
    const store = supabaseCarouselStore(
      fakeClient({ "image_checks.select": { error }, "storage.download": { error }, "posts.update": { error }, "perfis.update": { error } }).client,
    );
    await expect(store.checks()).rejects.toThrow("image checks: denied");
    await expect(store.download("x")).rejects.toThrow("download: denied");
    await expect(store.saveSets(1, {}, "sistema")).rejects.toThrow("save sets: denied");
    await expect(store.rememberStyle("p1", "sistema")).rejects.toThrow("profile style: denied");
    await expect(store.saveTitle(1, "t")).rejects.toThrow("save title: denied");
  });
});
