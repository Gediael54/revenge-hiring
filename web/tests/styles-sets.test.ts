// @vitest-environment node
// Making carousel sets (lib/posts/styles/make.ts, sets.ts): AI scene, retries and the code drawing, the set checks
// with the real PDF, the record kept on the post and the redo of one slide. The renderers and pdf-lib run for real;
// the store and the image model are in-memory doubles.
import { PDFDocument } from "pdf-lib";
import { describe, expect, it, vi } from "vitest";
import { DEFAULT_CHECKS, type ImageCheck } from "@/lib/posts/styles/checks";
import { makeSet, makeSlide, SCENE_TEXT, scenePromptOf, type SceneGateway } from "@/lib/posts/styles/make";
import { encodePng } from "@/lib/posts/styles/png";
import { STYLE_IMPL } from "@/lib/posts/styles/render";
import { parseScript, type StyleId } from "@/lib/posts/styles/script";
import {
  cleanTitle,
  generateSet,
  pdfName,
  publicationTitle,
  redoSlide,
  sceneGateway,
  setsOf,
  startStyle,
  studioSets,
  type CarouselStore,
  type ImageSet,
} from "@/lib/posts/styles/sets";
import type { CarouselScript, ImageModel, ImageSettings, Picture, Post } from "@/lib/posts/types";

const RAW_SCRIPT = {
  version: 1,
  publication_title: "Tentar de novo sem medo",
  slides: [
    { kind: "cover", caption: "Tentar de novo sem medo", scene_id: "cover", terms: [] },
    { kind: "why", caption: "Cada etapa espera a anterior", scene_id: "flow", terms: [{ term: "retry", label: "tenta de novo" }], labels: ["extrair", "limpar", "validar", "carregar"] },
    { kind: "before_after", caption: "Antes e depois", scene_id: "code", terms: [], code: { before: "for i in range(3):\n    call()", after: "@retry\ndef call(): ..." } },
  ],
};
const SCRIPT = parseScript(RAW_SCRIPT);

const MODEL: ImageModel = { id: "m", provider: "vercel_ai_gateway", price_usd: 0.007, request_params: {} };
const SETTINGS: ImageSettings = {
  source: "code",
  model_id: "m",
  width: 1080,
  height: 1350,
  price_cap_usd: 0.05,
  prompt_template: "",
  code_style: "shapes",
  carousel_style: "",
};

const post = (extra: Partial<Post> = {}): Post => ({
  id: 9,
  perfil_id: "p1",
  created_on: "2026-12-17",
  topic_key: "python",
  topic_label: "Python",
  reasons: [],
  stats: [],
  title: "Título do post",
  subtitle: "",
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
  format: "carousel",
  carousel: RAW_SCRIPT as unknown as CarouselScript,
  slide_paths: null,
  pdf_path: null,
  ...extra,
});

/** A "model picture" in the given colours (stripes), as the image model would answer. */
function picture(colours: string[]): Picture {
  const side = 64;
  const rgba = new Uint8Array(side * side * 4);
  for (let i = 0; i < side * side; i++) {
    const hex = colours[Math.floor(i / side / 8) % colours.length];
    rgba.set([parseInt(hex.slice(1, 3), 16), parseInt(hex.slice(3, 5), 16), parseInt(hex.slice(5, 7), 16), 255], i * 4);
  }
  return { bytes: encodePng(rgba, side, side), mediaType: "image/png" };
}

/** An in-memory CarouselStore: what was uploaded and saved can be read back. */
function memoryStore(start: Post | null, settings: Partial<ImageSettings> = {}) {
  const files = new Map<string, Uint8Array>();
  let current = start;
  const store = {
    load: vi.fn(async () => current),
    settings: vi.fn(async () => ({ settings: { ...SETTINGS, ...settings }, model: MODEL })),
    checks: vi.fn(async (): Promise<unknown> => null),
    upload: vi.fn(async (path: string, bytes: Uint8Array) => {
      files.set(path, bytes);
    }),
    download: vi.fn(async (path: string) => {
      const b = files.get(path);
      if (!b) throw new Error(`download: ${path} not found`);
      return b;
    }),
    saveSets: vi.fn(async (_id: number, sets: Record<string, ImageSet>, style: StyleId) => {
      current = { ...current!, image_sets: sets, image_style: style };
    }),
    rememberStyle: vi.fn(async () => undefined),
    saveTitle: vi.fn(async () => undefined),
  } satisfies CarouselStore;
  return { store, files, current: () => current };
}

const job = (index: number, extra: Partial<Parameters<typeof makeSlide>[0]> = {}) => ({ script: SCRIPT, index, style: "sistema" as StyleId, topic: "Python", postId: 9, rules: DEFAULT_CHECKS, ...extra });

describe("the prompt of a slide's scene", () => {
  it("is the style's master prompt with the script's scene prompt, cut to plain characters", () => {
    const slide = { ...SCRIPT.slides[1], scene_prompt: "pipes <and> {braces}   and\nlines" };
    const prompt = scenePromptOf("diagrama", slide);
    expect(prompt).toContain("Scene: pipes and braces and lines.");
    expect(prompt.startsWith(STYLE_IMPL.diagrama.prompt.split("{scene}")[0])).toBe(true);
  });

  it("falls back to the scene's own description", () => {
    expect(scenePromptOf("rabisco", SCRIPT.slides[1])).toContain(`Scene: ${SCENE_TEXT.flow}.`);
  });
});

describe("makeSlide", () => {
  it("without the image model, draws by code and passes", async () => {
    const out = await makeSlide(job(1));
    expect([out.source, out.passed, out.attempts, out.note]).toEqual(["code", true, 0, ""]);
    expect(out.results.every((r) => r.passed && r.slide === 2)).toBe(true);
  });

  it("uses the AI scene when it passes every check, on the first try", async () => {
    const gateway = vi.fn<SceneGateway>(async () => picture(STYLE_IMPL.sistema.palette));
    const out = await makeSlide(job(1, { gateway }));
    expect([out.source, out.passed, out.attempts]).toEqual(["ai", true, 1]);
    expect(out.rendered.layout.source).toBe("ai");
    expect(gateway).toHaveBeenCalledWith(scenePromptOf("sistema", SCRIPT.slides[1]));
  });

  it("retries a failing model, then falls back to the code drawing with the reasons in the note", async () => {
    const gateway = vi.fn<SceneGateway>(async () => Promise.reject(new Error("gateway 500")));
    const out = await makeSlide(job(1, { gateway, maxAttempts: 3 }));
    expect([out.source, out.passed, out.attempts]).toEqual(["code", true, 3]);
    expect(out.note).toBe("IA 1: gateway 500 | IA 2: gateway 500 | IA 3: gateway 500");
    const plain = await makeSlide(job(1, { gateway: async () => Promise.reject("offline") }));
    expect(plain.attempts).toBe(2);
    expect(plain.note).toBe("IA 1: offline | IA 2: offline");
  });

  it("an AI scene out of the palette fails the re-check and is not used", async () => {
    const gateway: SceneGateway = async () => picture(["#ff00ff", "#00ff00"]);
    const strict: ImageCheck[] = DEFAULT_CHECKS.map((r) => (r.kind === "palette" ? { ...r, params: { min_share: 0.55, tolerance: 5 } } : r));
    const out = await makeSlide(job(1, { gateway, rules: strict, maxAttempts: 1 }));
    expect([out.source, out.attempts]).toEqual(["code", 1]);
    expect(out.note).toBe("IA 1: palette: cena da IA fora da paleta");
    // without a palette rule the default tolerance applies, and nothing checks the share
    const loose = await makeSlide(job(1, { gateway, rules: DEFAULT_CHECKS.filter((r) => r.kind !== "palette"), maxAttempts: 1 }));
    expect(loose.source).toBe("ai");
    const odd = await makeSlide(job(1, { gateway, rules: strict.map((r) => (r.kind === "palette" ? { ...r, params: { tolerance: "x" } } : r)), maxAttempts: 1 }));
    expect(odd.source).toBe("code");
  });

  it("never asks the model for a text-heavy scene", async () => {
    const gateway = vi.fn<SceneGateway>();
    const out = await makeSlide(job(2, { gateway }));
    expect([out.source, out.attempts]).toEqual(["code", 0]);
    expect(gateway).not.toHaveBeenCalled();
  });

  it("a code drawing that fails a check is logged as a bug and the slide is not passed", async () => {
    const tiny: ImageCheck[] = [{ id: "size", kind: "size", params: { width: 10, height: 10 }, label: "Tamanho" }];
    const log = vi.fn();
    const out = await makeSlide(job(0, { rules: tiny, log }));
    expect(out.passed).toBe(false);
    expect(log).toHaveBeenCalledWith("carousel sistema slide 1 (cover): code drawing failed the re-check: size: imagem fora de 10 x 10");
    const error = vi.spyOn(console, "error").mockImplementation(() => undefined);
    await makeSlide(job(0, { rules: tiny }));
    expect(error).toHaveBeenCalledTimes(1);
    error.mockRestore();
  });
});

describe("makeSet", () => {
  it("draws every slide, makes the PDF with the title and checks the set", async () => {
    const out = await makeSet({ script: SCRIPT, style: "rabisco", topic: "Python", postId: 9, rules: DEFAULT_CHECKS, title: "Meu título" });
    expect(out.slides.map((s) => s.rendered.layout.sceneId)).toEqual(["cover", "flow", "code"]);
    expect(out.passed).toBe(true);
    expect(out.results.filter((r) => r.slide === null).map((r) => r.id)).toEqual(["size_set", "consistency_set"]);
    const pdf = await PDFDocument.load(out.pdf);
    expect(pdf.getPageCount()).toBe(3);
    expect(pdf.getTitle()).toBe("Meu título");
  });

  it("each slide's variant changes its drawing", async () => {
    const base = { script: SCRIPT, style: "rabisco" as StyleId, topic: "Python", postId: 9, rules: DEFAULT_CHECKS, title: "T" };
    const a = await makeSet(base);
    const b = await makeSet({ ...base, variants: [0, 1] });
    expect(b.slides[0].rendered.png).toEqual(a.slides[0].rendered.png);
    expect(b.slides[1].rendered.png).not.toEqual(a.slides[1].rendered.png);
  });
});

describe("what the post screen reads from a post", () => {
  it("setsOf keeps only the known styles", () => {
    expect(setsOf({ image_sets: null })).toEqual({});
    expect(setsOf({ image_sets: { sistema: { passed: true }, editorial: { passed: true } } })).toEqual({ sistema: { passed: true } });
  });

  it("the publication title: the person's, else the script's, else the story's metaphor, else the post's", () => {
    expect(publicationTitle({ publication_title: "Meu", carousel: RAW_SCRIPT as never, title: "T" })).toBe("Meu");
    expect(publicationTitle({ publication_title: null, carousel: RAW_SCRIPT as never, title: "T" })).toBe("Tentar de novo sem medo");
    expect(publicationTitle({ publication_title: null, carousel: { metaphor: "O maestro", slides: [] }, title: "T" })).toBe("O maestro");
    expect(publicationTitle({ publication_title: "", carousel: null, title: "T" })).toBe("T");
  });

  it("studioSets: public URLs, the failed checks in words, the AI note", () => {
    const set = {
      slide_paths: ["a.png", "b.png"],
      passed: false,
      note: "IA 1: offline",
      results: [
        { id: "size", label: "Tamanho", passed: true, slide: 1, detail: "" },
        { id: "no_overlap", label: "Sem sobreposição", passed: false, slide: 2, detail: '"a" sobre "b"' },
        { id: "consistency_set", label: "Mesmo estilo", passed: false, slide: null, detail: "" },
      ],
    };
    expect(studioSets({ image_sets: { diagrama: set } }, (p) => `https://s/${p}`)).toEqual({
      diagrama: { urls: ["https://s/a.png", "https://s/b.png"], passed: false, problems: ['Quadro 2 · Sem sobreposição: "a" sobre "b"', "Conjunto · Mesmo estilo"], aiNote: "IA 1: offline" },
    });
  });

  it("the selector opens on the shown set, else the profile's last style, else Sistema", () => {
    expect(startStyle({ image_style: "rabisco" }, "diagrama")).toBe("rabisco");
    expect(startStyle({ image_style: null }, "diagrama")).toBe("diagrama");
    expect(startStyle({ image_style: "editorial" }, 3)).toBe("sistema");
  });

  it("the title as typed: one line, trimmed, within the limit; the PDF name without characters a disk refuses", () => {
    expect(cleanTitle("  Meu   título\n novo ")).toBe("Meu título novo");
    expect(cleanTitle("   ")).toBeNull();
    expect(cleanTitle("x".repeat(121))).toBeNull();
    expect(pdfName("Meu título: ação?")).toBe("Meu título - ação.pdf");
    expect(pdfName("a/b\\c")).toBe("a - b - c.pdf");
    expect(pdfName("...")).toBe("carrossel.pdf");
  });
});

describe("sceneGateway", () => {
  const png = picture(["#ffffff"]).bytes;
  const fetcher = vi.fn(async () => new Response(JSON.stringify({ data: [{ b64_json: Buffer.from(png).toString("base64") }] })));

  it("only when AI is chosen, there is a token and the model is within the price cap", () => {
    const ai = { ...SETTINGS, source: "ai" as const };
    expect(sceneGateway(SETTINGS, MODEL, "tok", fetcher as unknown as typeof fetch)).toBeUndefined();
    expect(sceneGateway(ai, MODEL, undefined, fetcher as unknown as typeof fetch)).toBeUndefined();
    expect(sceneGateway({ ...ai, price_cap_usd: 0.001 }, MODEL, "tok", fetcher as unknown as typeof fetch)).toBeUndefined();
    expect(sceneGateway(ai, MODEL, "tok", fetcher as unknown as typeof fetch)).toBeTypeOf("function");
  });

  it("asks the image model for the prompt", async () => {
    const gateway = sceneGateway({ ...SETTINGS, source: "ai" }, MODEL, "tok", fetcher as unknown as typeof fetch)!;
    const out = await gateway("a calm scene");
    expect(out.mediaType).toBe("image/png");
    const [, init] = fetcher.mock.calls[0] as unknown as [string, RequestInit];
    expect(JSON.parse(String(init.body))).toMatchObject({ model: "m", prompt: "a calm scene" });
  });
});

describe("generateSet", () => {
  const deps = (store: CarouselStore, extra = {}) => ({ store, now: () => new Date("2026-12-17T10:00:00Z"), randomId: () => "r", ...extra });

  it("draws, uploads and records the set, and remembers the profile's style", async () => {
    const m = memoryStore(post({ image_sets: { rabisco: { passed: true } } }));
    expect(await generateSet(9, "diagrama", deps(m.store))).toEqual({ status: "ready", passed: true });
    expect([...m.files.keys()]).toEqual(["p1/9-diagrama-r-1.png", "p1/9-diagrama-r-2.png", "p1/9-diagrama-r-3.png"]);
    const sets = m.current()!.image_sets as Record<string, ImageSet>;
    expect(Object.keys(sets).sort()).toEqual(["diagrama", "rabisco"]);
    expect(sets.diagrama).toMatchObject({
      style: "diagrama",
      palette_version: STYLE_IMPL.diagrama.paletteVersion,
      sources: ["code", "code", "code"],
      scenes: ["cover", "flow", "code"],
      kinds: ["cover", "why", "before_after"],
      variants: [0, 0, 0],
      passed: true,
      cost_usd: 0,
      note: "",
      created_at: "2026-12-17T10:00:00.000Z",
    });
    expect(m.store.saveSets).toHaveBeenCalledWith(9, sets, "diagrama");
    expect(m.store.rememberStyle).toHaveBeenCalledWith("p1", "diagrama");
  });

  it("with AI on, the cost counts every call to the model and the note keeps the failures", async () => {
    const m = memoryStore(post(), { source: "ai", max_ai_attempts: 1 });
    const fetcher = vi.fn(async () => new Response("down", { status: 503 }));
    const out = await generateSet(9, "sistema", { store: m.store, token: "tok", fetcher: fetcher as unknown as typeof fetch });
    expect(out).toEqual({ status: "ready", passed: true });
    const set = (m.current()!.image_sets as Record<string, ImageSet>).sistema;
    // cover and flow are AI scenes, the code slide never is
    expect(fetcher).toHaveBeenCalledTimes(2);
    expect(set.cost_usd).toBe(0.014);
    expect(set.note).toBe("IA 1: gateway 503: down | IA 1: gateway 503: down");
    expect(set.slide_paths[0]).toMatch(/^p1\/9-sistema-[0-9a-f-]{36}-1\.png$/);
    expect(new Date(set.created_at).getTime()).toBeGreaterThan(0);
  });

  it("a post that is not a carousel (or is gone) is missing; a failing store is an error", async () => {
    expect(await generateSet(9, "sistema", deps(memoryStore(null).store))).toEqual({ status: "missing" });
    expect(await generateSet(9, "sistema", deps(memoryStore(post({ format: "single" })).store))).toEqual({ status: "missing" });
    expect(await generateSet(9, "sistema", deps(memoryStore(post({ carousel: null })).store))).toEqual({ status: "missing" });
    const m = memoryStore(post());
    m.store.upload.mockRejectedValue(new Error("upload: denied"));
    expect(await generateSet(9, "sistema", deps(m.store))).toEqual({ status: "error", message: "upload: denied" });
    m.store.load.mockRejectedValue("offline");
    expect(await generateSet(9, "sistema", deps(m.store))).toEqual({ status: "error", message: "offline" });
  });
});

describe("redoSlide", () => {
  const deps = (store: CarouselStore) => ({ store, now: () => new Date("2026-12-17T10:00:00Z"), randomId: () => "r" });

  async function made() {
    const m = memoryStore(post());
    await generateSet(9, "isometrico", deps(m.store));
    return m;
  }

  it("redraws one slide under a new name, keeps the others and re-checks the set", async () => {
    const m = await made();
    const before = (m.current()!.image_sets as Record<string, ImageSet>).isometrico;
    expect(await redoSlide(9, "isometrico", 1, deps(m.store))).toEqual({ status: "ready", passed: true });
    const after = (m.current()!.image_sets as Record<string, ImageSet>).isometrico;
    expect(after.slide_paths).toEqual(["p1/9-isometrico-r-1.png", "p1/9-isometrico-r-2-r1.png", "p1/9-isometrico-r-3.png"]);
    expect(after.variants).toEqual([0, 1, 0]);
    expect(m.files.get(after.slide_paths[1])).not.toEqual(m.files.get(before.slide_paths[1]));
    expect(m.store.download).toHaveBeenCalledTimes(2);
    expect(after.results.map((r) => r.slide)).toEqual([...before.results.map((r) => r.slide)].sort((a, b) => (a ?? 99) - (b ?? 99)));
    expect(after.created_at).toBe(before.created_at);
    // a second redo replaces the redo mark instead of adding another
    await redoSlide(9, "isometrico", 1, deps(m.store));
    const again = (m.current()!.image_sets as Record<string, ImageSet>).isometrico;
    expect(again.slide_paths[1]).toBe("p1/9-isometrico-r-2-r2.png");
    expect(again.variants).toEqual([0, 2, 0]);
  });

  it("a set recorded without variants starts the slide's count at zero; the set's note stays when the redo had no AI trouble", async () => {
    const m = await made();
    const sets = m.current()!.image_sets as Record<string, ImageSet>;
    await m.store.saveSets(9, { isometrico: { ...sets.isometrico, variants: [], note: "antiga" } }, "isometrico");
    await redoSlide(9, "isometrico", 0, deps(m.store));
    const after = (m.current()!.image_sets as Record<string, ImageSet>).isometrico;
    expect(after.slide_paths[0]).toBe("p1/9-isometrico-r-1-r1.png");
    expect(after.note).toBe("antiga");
  });

  it("missing post, set or slide; a failing download is an error", async () => {
    expect(await redoSlide(9, "isometrico", 0, deps(memoryStore(null).store))).toEqual({ status: "missing" });
    const m = await made();
    expect(await redoSlide(9, "sistema", 0, deps(m.store))).toEqual({ status: "missing" });
    expect(await redoSlide(9, "isometrico", 5, deps(m.store))).toEqual({ status: "missing" });
    m.store.download.mockRejectedValue(new Error("download: gone"));
    expect(await redoSlide(9, "isometrico", 0, deps(m.store))).toEqual({ status: "error", message: "download: gone" });
  });
});
