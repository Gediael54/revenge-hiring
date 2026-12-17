// @vitest-environment node
// next/og (Satori + resvg) renders real PNGs here, so this file runs in Node, not jsdom.
import { describe, expect, it, vi } from "vitest";
import { composePostImage, loadFonts, titleSize } from "@/lib/posts/compose";
import { CLAIM_MS, ensurePostImage, overlayOf, pickBackground, type PostImageFields, type PostStore } from "@/lib/posts/image";
import { shapesSvg } from "@/lib/posts/background";
import type { ImageModel, ImageSettings, Post } from "@/lib/posts/types";

const PNG_HEAD = [0x89, 0x50, 0x4e, 0x47];
const SVG = { bytes: new TextEncoder().encode(shapesSvg("airflow", 540, 675)), mediaType: "image/svg+xml" };

const POST: Post = {
  id: 7,
  perfil_id: "p1",
  created_on: "2026-12-16",
  topic_key: "airflow",
  topic_label: "Airflow",
  reasons: [],
  stats: [{ label: "Airflow", share: 0.4 }],
  title: "Carga de 12 h para 11 min",
  subtitle: "Pedido em 40% das vagas recentes",
  body: "texto",
  rule_results: [],
  status: "draft",
  image_path: null,
  image_source: null,
  image_model: "",
  image_error: "",
  image_width: null,
  image_height: null,
  image_claimed_at: null,
  format: "single",
  carousel: null,
  slide_paths: null,
  pdf_path: null,
};
const MODEL: ImageModel = { id: "bytedance/seedream-5.5", provider: "vercel_ai_gateway", price_usd: 0.02, request_params: {} };
const SETTINGS: ImageSettings = {
  source: "ai",
  model_id: MODEL.id,
  width: 1080,
  height: 1350,
  price_cap_usd: 0.05,
  prompt_template: "about {topic}",
  code_style: "shapes",
  carousel_style: "cartoon: {scene}",
};

function store(over: Partial<PostStore> = {}, settings: Partial<ImageSettings> = {}) {
  const saved: Partial<PostImageFields>[] = [];
  const uploads: string[] = [];
  const claims: string[][] = [];
  const s: PostStore = {
    load: async () => POST,
    claim: async (_id, now, stale) => (claims.push([now, stale]), true),
    settings: async () => ({ settings: { ...SETTINGS, ...settings }, model: MODEL }),
    upload: async (path) => void uploads.push(path),
    save: async (_id, f) => void saved.push(f),
    ...over,
  };
  return { s, saved, uploads, claims };
}

const gatewayPng = async () =>
  new Response(JSON.stringify({ data: [{ b64_json: Buffer.from(Uint8Array.from([...PNG_HEAD, 0, 0])).toString("base64") }] }));
const fakeCompose = vi.fn(async () => Uint8Array.from(PNG_HEAD));
const NOW = new Date("2026-12-16T11:00:00Z");
const deps = (s: PostStore, more: object = {}) => ({ store: s, token: "tok", fetcher: gatewayPng as unknown as typeof fetch, now: () => NOW, randomId: () => "r1", compose: fakeCompose, ...more });

describe("composing the post image", () => {
  it("reports a missing font folder and tries again next time", async () => {
    await expect(loadFonts("/nowhere")).rejects.toThrow();
    expect(await loadFonts()).toHaveLength(3);
  });

  it("title size shrinks for long titles", () => {
    expect(titleSize("curto", 1)).toBe(84);
    expect(titleSize("x".repeat(40), 1)).toBe(72);
    expect(titleSize("x".repeat(50), 0.5)).toBe(30);
  });

  it("renders a PNG, portrait with the chart labels and landscape without a subtitle", async () => {
    const portrait = await composePostImage(SVG, overlayOf({ ...POST, stats: [...POST.stats, { label: "Python", share: 0.7 }] }, true, 540, 675), 540, 675);
    expect(Array.from(portrait.slice(0, 4))).toEqual(PNG_HEAD);
    const landscape = await composePostImage(SVG, { title: "Ação", subtitle: "", topic: "Integração" }, 600, 314);
    expect(Array.from(landscape.slice(0, 4))).toEqual(PNG_HEAD);
  });
});

describe("choosing the background", () => {
  it("code when chosen, too expensive, without a credential or when the AI fails", async () => {
    const f = gatewayPng as unknown as typeof fetch;
    expect((await pickBackground(POST, { ...SETTINGS, source: "code" }, MODEL, "t", f)).source).toBe("code");
    const pricey = await pickBackground(POST, { ...SETTINGS, price_cap_usd: 0.01 }, MODEL, "t", f);
    expect([pricey.source, pricey.note]).toEqual(["code", "preço de bytedance/seedream-5.5 acima do teto"]);
    expect((await pickBackground(POST, SETTINGS, MODEL, undefined, f)).note).toBe("sem credencial do AI Gateway");
    const broken = await pickBackground(POST, SETTINGS, MODEL, "t", (async () => new Response("x", { status: 500 })) as unknown as typeof fetch);
    expect(broken.note).toBe("IA falhou: gateway 500: x");
    const thrown = await pickBackground(POST, SETTINGS, MODEL, "t", (async () => {
      throw "offline";
    }) as unknown as typeof fetch);
    expect(thrown.note).toBe("IA falhou: offline");
  });

  it("AI when possible, priced at the model's list price", async () => {
    const bg = await pickBackground(POST, SETTINGS, MODEL, "t", gatewayPng as unknown as typeof fetch);
    expect([bg.source, bg.model, bg.cost, bg.picture.mediaType]).toEqual(["ai", MODEL.id, 0.02, "image/png"]);
  });
});

describe("ensurePostImage", () => {
  it("missing post, image already there, image being made elsewhere", async () => {
    expect(await ensurePostImage(1, deps(store({ load: async () => null }).s))).toEqual({ status: "missing" });
    expect(await ensurePostImage(1, deps(store({ load: async () => ({ ...POST, image_path: "p1/x.png" }) }).s))).toEqual({
      status: "ready",
      path: "p1/x.png",
    });
    expect(await ensurePostImage(1, deps(store({ claim: async () => false }).s))).toEqual({ status: "busy" });
  });

  it("makes, uploads and records the image once", async () => {
    const t = store();
    expect(await ensurePostImage(7, deps(t.s))).toEqual({ status: "ready", path: "p1/7-r1.png" });
    expect(t.claims).toEqual([[NOW.toISOString(), new Date(NOW.getTime() - CLAIM_MS).toISOString()]]);
    expect(t.uploads).toEqual(["p1/7-r1.png"]);
    expect(t.saved).toEqual([
      {
        image_path: "p1/7-r1.png",
        image_source: "ai",
        image_model: MODEL.id,
        image_cost_usd: 0.02,
        image_error: "",
        image_width: 1080,
        image_height: 1350,
        image_created_at: NOW.toISOString(),
        image_claimed_at: null,
      },
    ]);
  });

  it("chart style passes the bars to the composer only for a code background with data", async () => {
    fakeCompose.mockClear();
    await ensurePostImage(7, deps(store({}, { source: "code", code_style: "chart" }).s));
    expect((fakeCompose.mock.calls[0] as unknown as [unknown, { bars?: unknown[] }])[1].bars).toHaveLength(1);
    await ensurePostImage(7, deps(store({ load: async () => ({ ...POST, stats: [] }) }, { source: "code", code_style: "chart" }).s));
    expect((fakeCompose.mock.calls[1] as unknown as [unknown, { bars?: unknown[] }])[1].bars).toBeUndefined();
  });

  it("an upload failure frees the claim and tells why", async () => {
    const t = store({ upload: async () => Promise.reject(new Error("upload: denied")) });
    expect(await ensurePostImage(7, deps(t.s))).toEqual({ status: "error", message: "upload: denied" });
    expect(t.saved).toEqual([{ image_claimed_at: null, image_error: "upload: denied" }]);
    const u = store({ settings: async () => Promise.reject("boom") });
    expect(await ensurePostImage(7, deps(u.s))).toEqual({ status: "error", message: "boom" });
  });

  it("works with the real defaults (clock, id, composer, fetch)", async () => {
    const t = store({}, { source: "code", width: 300, height: 375 });
    const out = await ensurePostImage(7, { store: t.s });
    expect(out.status).toBe("ready");
    expect(t.uploads[0]).toMatch(/^p1\/7-[0-9a-f-]{36}\.png$/);
    expect(t.saved[0].image_source).toBe("code");
  });
});
