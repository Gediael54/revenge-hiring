// @vitest-environment node
// next/og and pdf-lib run for real here (Node, not jsdom): the slides are real PNGs and the PDF a real PDF.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { unzipSync } from "fflate";
import { PDFDocument } from "pdf-lib";
import { describe, expect, it } from "vitest";
import { carouselPdf, codeScenes, COVER_HINT, LABELS, scenePrompt, slideBackgrounds, slideCards } from "@/lib/posts/carousel";
import { captionSize, composeSlide, rgba } from "@/lib/posts/compose";
import { ensurePostImage, type PostImageFields, type PostStore } from "@/lib/posts/image";
import { arrow, bit, blockColors, character, digit, howSteps, sceneSvg } from "@/lib/posts/scenes";
import { cardColors, DEFAULT_THEME, sceneName, themeOf } from "@/lib/posts/theme";
import type { CarouselScript, ImageModel, ImageSettings, Post, SlideKind } from "@/lib/posts/types";
import { slidesZip } from "@/lib/posts/zip";

const PNG_HEAD = [0x89, 0x50, 0x4e, 0x47];
const SCRIPT = JSON.parse(readFileSync(join(__dirname, "fixtures/carousel-airflow.json"), "utf8")) as CarouselScript;
const KINDS: SlideKind[] = ["cover", "problem", "turn", "how", "how", "how", "lesson", "question"];

const POST: Post = {
  id: 9,
  perfil_id: "p1",
  created_on: "2026-12-16",
  topic_key: "airflow",
  topic_label: "Airflow",
  reasons: [],
  stats: [],
  title: "O maestro dos dados",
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
  carousel: SCRIPT,
  slide_paths: null,
  pdf_path: null,
};
const MODEL: ImageModel = { id: "recraft/recraft-v4.1-flash-v2", provider: "vercel_ai_gateway", price_usd: 0.007, request_params: {} };
const SETTINGS: ImageSettings = {
  source: "ai",
  model_id: MODEL.id,
  width: 1080,
  height: 1350,
  price_cap_usd: 0.05,
  prompt_template: "about {topic}",
  code_style: "shapes",
  carousel_style: "Cartoon, same character. Scene: {scene}. No text.",
};

const pngAnswer = () => new Response(JSON.stringify({ data: [{ b64_json: Buffer.from(Uint8Array.from([...PNG_HEAD, 0, 0])).toString("base64") }] }));
const okGateway = (async () => pngAnswer()) as unknown as typeof fetch;

describe("scenes drawn by code", () => {
  it("each kind has its own picture, stable for the same topic", () => {
    const svgs = KINDS.map((k, i) => sceneSvg(k, howSteps(KINDS)[i], "airflow", 1080, 1350));
    expect(new Set(svgs).size).toBe(KINDS.length);
    expect(sceneSvg("cover", 0, "airflow", 1080, 1350)).toBe(svgs[0]);
    expect(sceneSvg("cover", 0, "kafka", 1080, 1350)).not.toBe(svgs[0]);
    for (const svg of svgs) {
      expect(svg).toMatch(/^<svg [^>]*viewBox="0 0 1080 1350"/);
      expect(svg).not.toMatch(/<text/);
    }
    // a fourth "how" slide repeats the first drawing
    expect(sceneSvg("how", 3, "airflow", 540, 675).replace(/width="540" height="675"/, "")).toContain("M");
  });

  it("numbers the how slides in order", () => {
    expect(howSteps(KINDS)).toEqual([0, 0, 0, 0, 1, 2, 0, 0]);
  });

  it("every scene is light: its own sky, the theme's outlines, no site green", () => {
    const svgs = KINDS.map((k, i) => sceneSvg(k, howSteps(KINDS)[i], "airflow", 1080, 1350));
    const skies = svgs.map((svg) => svg.match(/<stop offset="0" stop-color="(#[0-9a-f]{6})"/)![1]);
    expect(new Set(skies).size).toBe(8);
    for (const svg of svgs) {
      expect(svg).toContain(DEFAULT_THEME.ink);
      expect(svg).not.toContain("#163b2b");
    }
  });

  it("takes the theme it is given", () => {
    const theme = themeOf({ jacket: "#123456", scenes: { cover: { sky: "#abcdef" } } });
    const svg = sceneSvg("cover", 0, "airflow", 1080, 1350, theme);
    expect(svg).toContain('stop-color="#abcdef"');
    expect(svg).toContain("#123456");
    expect(codeScenes("airflow", SCRIPT.slides.slice(0, 1), 1080, 1350, theme)[0].bytes).toEqual(new TextEncoder().encode(svg));
  });

  it("block colors are shuffled per topic, never lost", () => {
    const a = blockColors(DEFAULT_THEME, "airflow");
    expect([...a].sort()).toEqual([...DEFAULT_THEME.blocks].sort());
    expect(blockColors(DEFAULT_THEME, "airflow")).toEqual(a);
    expect(blockColors(DEFAULT_THEME, "dbt")).not.toEqual(a);
  });

  it("character poses, blocks, digits and arrows", () => {
    const t = DEFAULT_THEME;
    expect(character(t, 0, 0, "baton", "smile")).toContain("M154 -412 L222 -482");
    expect(character(t, 0, 0, "head", "worried", 0.5)).toContain("scale(0.5)");
    expect(character(t, 0, 0, "up", "wow")).toContain('<ellipse cx="0" cy="-336"');
    expect(bit(t, 0, 0, 100, "#ff0000")).toContain('rotate(0 0 0)');
    expect(bit(t, 0, 0, 100, "#ff0000", "wow")).toContain('<ellipse cx="0" cy="20"');
    expect(digit(4, 10, 20, 100, "#000")).toContain("translate(10 20)");
    expect(arrow([0, 0], [100, 0], "#fff")).toContain("<polygon points=\"100,0");
    expect(arrow([0, 0], [100, 0], "#fff", 6, [50, -50])).toContain("Q50 -50 100 0");
    expect(arrow([0, 0], [100, 0], "#fff", 6, undefined, "2 9")).toContain('stroke-dasharray="2 9"');
  });
});

describe("carousel theme", () => {
  it("the database default is the code default", () => {
    const sql = readFileSync(join(__dirname, "../../supabase/migrations/20261216180000_carousel_theme.sql"), "utf8");
    expect(JSON.parse(sql.match(/carousel_theme jsonb not null default '([^']+)'::jsonb/)![1])).toEqual(DEFAULT_THEME);
    // the AI style describes the same character colors
    expect(sql).toContain(DEFAULT_THEME.scarf);
    expect(sql).toContain(DEFAULT_THEME.jacket);
  });

  it("keeps valid colors and falls back on anything else", () => {
    expect(themeOf(null)).toEqual(DEFAULT_THEME);
    expect(themeOf([1, 2])).toEqual(DEFAULT_THEME);
    expect(themeOf("x")).toEqual(DEFAULT_THEME);
    const t = themeOf({ ink: "#000000", paper: "white", blocks: ["#111111", "#222222", "#333333"], scenes: { turn: { accent: "#0000ff", sky: 3 }, flow: [] } });
    expect([t.ink, t.paper, t.blocks.length]).toEqual(["#000000", DEFAULT_THEME.paper, 3]);
    expect(t.scenes.turn).toEqual({ ...DEFAULT_THEME.scenes.turn, accent: "#0000ff" });
    expect(t.scenes.flow).toEqual(DEFAULT_THEME.scenes.flow);
    expect(themeOf({ blocks: ["#111111", "#222222"] }).blocks).toEqual(DEFAULT_THEME.blocks);
    expect(themeOf({ blocks: ["#111111", "#222222", "red"] }).blocks).toEqual(DEFAULT_THEME.blocks);
    expect(themeOf({ blocks: "#111111" }).blocks).toEqual(DEFAULT_THEME.blocks);
  });

  it("names each drawing and gives its card the scene's accent", () => {
    expect(KINDS.map((k, i) => sceneName(k, howSteps(KINDS)[i]))).toEqual(["cover", "problem", "turn", "flow", "schedule", "watch", "lesson", "question"]);
    expect(sceneName("how", 3)).toBe("flow");
    expect(cardColors(DEFAULT_THEME, "watch")).toEqual({ ink: DEFAULT_THEME.ink, paper: DEFAULT_THEME.paper, accent: DEFAULT_THEME.scenes.watch.accent });
    expect(slideCards(SCRIPT.slides).map((c) => c.accent)).toEqual(KINDS.map((k, i) => DEFAULT_THEME.scenes[sceneName(k, howSteps(KINDS)[i])].accent));
    expect(slideCards(SCRIPT.slides.slice(0, 1), themeOf({ scenes: { cover: { accent: "#010203" } } }))[0].accent).toBe("#010203");
  });
});

describe("slide backgrounds", () => {
  it("prompt: the fixed style with the cleaned scene", () => {
    expect(scenePrompt("Style. Scene: {scene}.", "  boxes <b>and</b> arrows\nhttps://x ")).toBe("Style. Scene: boxes b and /b arrows https://x.");
    expect(scenePrompt("S {scene}", "<<>>")).toBe("S the character smiling at the viewer");
  });

  it("code when chosen, too expensive or without a credential", async () => {
    const code = await slideBackgrounds("airflow", SCRIPT.slides, { ...SETTINGS, source: "code" }, MODEL, "t", okGateway);
    expect([code.source, code.pictures.length, code.pictures[0].mediaType, code.cost]).toEqual(["code", 8, "image/svg+xml", 0]);
    const themed = await slideBackgrounds("airflow", SCRIPT.slides, { ...SETTINGS, source: "code", carousel_theme: { scenes: { cover: { sky: "#abcdef" } } } }, MODEL, "t", okGateway);
    expect(new TextDecoder().decode(themed.pictures[0].bytes)).toContain('stop-color="#abcdef"');
    const pricey = await slideBackgrounds("airflow", SCRIPT.slides, { ...SETTINGS, price_cap_usd: 0.001 }, MODEL, "t", okGateway);
    expect(pricey.note).toBe("preço de recraft/recraft-v4.1-flash-v2 acima do teto");
    expect((await slideBackgrounds("airflow", SCRIPT.slides, SETTINGS, MODEL, undefined, okGateway)).note).toBe("sem credencial do AI Gateway");
  });

  it("AI for every slide, side by side, with the style in each prompt", async () => {
    const bodies: string[] = [];
    const fetcher = (async (_u: string, init: RequestInit) => (bodies.push(String(init.body)), pngAnswer())) as unknown as typeof fetch;
    const bg = await slideBackgrounds("airflow", SCRIPT.slides, SETTINGS, MODEL, "t", fetcher);
    expect([bg.source, bg.model, bg.cost, bg.pictures.length, bg.note]).toEqual(["ai", MODEL.id, 0.056, 8, ""]);
    expect(JSON.parse(bodies[1]).prompt).toBe(`Cartoon, same character. Scene: ${SCRIPT.slides[1].scene.replace(/\.$/, "")}.. No text.`);
  });

  it("one failed slide: every slide is drawn by code, what was paid is still counted", async () => {
    let n = 0;
    const fetcher = (async () => (++n === 3 ? new Response("no credit", { status: 402 }) : pngAnswer())) as unknown as typeof fetch;
    const bg = await slideBackgrounds("airflow", SCRIPT.slides, SETTINGS, MODEL, "t", fetcher);
    expect([bg.source, bg.cost, bg.note]).toEqual(["code", 0.049, "IA falhou: gateway 402: no credit"]);
    expect(bg.pictures.every((p) => p.mediaType === "image/svg+xml")).toBe(true);
    const thrown = await slideBackgrounds("airflow", SCRIPT.slides.slice(0, 1), SETTINGS, MODEL, "t", (async () => {
      throw "offline";
    }) as unknown as typeof fetch);
    expect([thrown.note, thrown.cost]).toEqual(["IA falhou: offline", 0]);
  });
});

describe("composing slides and the PDF", () => {
  it("rgba from a hex color", () => {
    expect(rgba("#2d2a4a", 0.5)).toBe("rgba(45, 42, 74, 0.5)");
  });

  it("caption size: the cover is bigger; long captions are smaller", () => {
    expect([captionSize("curta", true, 1), captionSize("x".repeat(50), true, 1), captionSize("x".repeat(70), true, 1), captionSize("x".repeat(80), true, 1)]).toEqual([84, 72, 64, 56]);
    expect([captionSize("curta", false, 1), captionSize("x".repeat(60), false, 1), captionSize("x".repeat(90), false, 0.5)]).toEqual([60, 52, 23]);
  });

  it("renders slide PNGs and a PDF with one page per slide", async () => {
    const scenes = codeScenes("airflow", SCRIPT.slides.slice(0, 2), 540, 675);
    const cover = await composeSlide(scenes[0], { caption: SCRIPT.slides[0].caption, topic: "Airflow", label: LABELS.cover, index: 1, total: 2, cover: true, hint: COVER_HINT }, 540, 675);
    const second = await composeSlide(
      scenes[1],
      { caption: "Integração e ação: ç, ã, é, õ", topic: "Airflow", label: LABELS.problem, index: 2, total: 2, cover: false, hint: "" },
      540,
      675,
      cardColors(DEFAULT_THEME, "problem"),
    );
    expect(Array.from(second.slice(0, 4))).toEqual(PNG_HEAD);
    expect(Array.from(cover.slice(0, 4))).toEqual(PNG_HEAD);
    const pdf = await PDFDocument.load(await carouselPdf([cover, second], 540, 675, SCRIPT.metaphor), { updateMetadata: false });
    expect(pdf.getPageCount()).toBe(2);
    expect(pdf.getPage(1).getSize()).toEqual({ width: 540, height: 675 });
    expect(pdf.getTitle()).toBe(SCRIPT.metaphor);
    expect(pdf.getProducer()).toBeUndefined();
  });
});

function store(post: Post = POST, over: Partial<PostStore> = {}) {
  const saved: Partial<PostImageFields>[] = [];
  const uploads: [string, string | undefined][] = [];
  const s: PostStore = {
    load: async () => post,
    claim: async () => true,
    settings: async () => ({ settings: { ...SETTINGS, source: "code", width: 216, height: 270 }, model: MODEL }),
    upload: async (path, _bytes, type) => void uploads.push([path, type]),
    save: async (_id, f) => void saved.push(f),
    ...over,
  };
  return { s, saved, uploads };
}

describe("ensurePostImage for a carousel", () => {
  it("makes every slide and the PDF, stores them under one name and records them", async () => {
    const t = store();
    const out = await ensurePostImage(9, { store: t.s, randomId: () => "r9", now: () => new Date("2026-12-16T11:00:00Z") });
    expect(out).toEqual({ status: "ready", path: "p1/9-r9-1.png" });
    expect(t.uploads).toEqual([...SCRIPT.slides.map((_, i): [string, undefined] => [`p1/9-r9-${i + 1}.png`, undefined]), ["p1/9-r9.pdf", "application/pdf"]]);
    expect(t.saved[0]).toMatchObject({
      image_path: "p1/9-r9-1.png",
      slide_paths: SCRIPT.slides.map((_, i) => `p1/9-r9-${i + 1}.png`),
      pdf_path: "p1/9-r9.pdf",
      image_source: "code",
      image_cost_usd: 0,
      image_width: 216,
      image_height: 270,
      image_claimed_at: null,
    });
  });

  it("passes the beat, counter and cover hint to the composer; the PDF title falls back to the post title", async () => {
    const calls: { caption: string; label: string; index: number; total: number; cover: boolean; hint: string }[] = [];
    const accents: string[] = [];
    const t = store({ ...POST, carousel: { metaphor: "", slides: SCRIPT.slides.slice(0, 2) } });
    const tiny = readFileSync(join(__dirname, "fixtures/one-pixel.png"));
    await ensurePostImage(9, {
      store: t.s,
      randomId: () => "r",
      composeSlide: async (_bg, o, _w, _h, colors) => (calls.push(o), accents.push(colors!.accent), new Uint8Array(tiny)),
    });
    expect(calls.map((c) => [c.label, c.index, c.total, c.cover, c.hint])).toEqual([
      ["", 1, 2, true, COVER_HINT],
      ["O problema", 2, 2, false, ""],
    ]);
    expect(t.saved[0].pdf_path).toBe("p1/9-r.pdf");
    expect(accents).toEqual([DEFAULT_THEME.scenes.cover.accent, DEFAULT_THEME.scenes.problem.accent]);
  });

  it("a carousel post without slides is made as a single image", async () => {
    const t = store({ ...POST, carousel: { metaphor: "m", slides: [] } });
    const out = await ensurePostImage(9, { store: t.s, randomId: () => "r", compose: async () => Uint8Array.from(PNG_HEAD) });
    expect(out).toEqual({ status: "ready", path: "p1/9-r.png" });
    expect(t.saved[0].slide_paths).toBeUndefined();
    const u = store({ ...POST, carousel: null });
    expect(await ensurePostImage(9, { store: u.s, randomId: () => "r", compose: async () => Uint8Array.from(PNG_HEAD) })).toEqual({ status: "ready", path: "p1/9-r.png" });
  });
});

describe("Baixar imagens", () => {
  it("zips the slides in order", async () => {
    const fetcher = (async (url: string) => new Response(Uint8Array.from([url.length]))) as unknown as typeof fetch;
    const files = unzipSync(await slidesZip(["https://s/a-1.png", "https://s/a-10.png"], fetcher));
    expect(Object.keys(files).sort()).toEqual(["slide-01.png", "slide-02.png"]);
    expect(Array.from(files["slide-02.png"])).toEqual([18]);
  });

  it("fails when a slide does not download", async () => {
    const fetcher = (async () => new Response("x", { status: 404 })) as unknown as typeof fetch;
    await expect(slidesZip(["https://s/a.png"], fetcher)).rejects.toThrow("slide 1: 404");
  });
});
