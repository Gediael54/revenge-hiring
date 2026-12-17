// @vitest-environment node
// Every style draws every scene_id and passes every check, with the longest text the contract allows; the robot's
// fixtures render the same bytes every time (golden hashes in tests/fixtures/carousel-golden.json).
import { createHash } from "node:crypto";
import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { checkSet, checkSlide, DEFAULT_CHECKS } from "@/lib/posts/styles/checks";
import { decode, encodePng, quantise, AI_SIDE } from "@/lib/posts/styles/png";
import { AI_SCENES, buildSlide, renderSlide, STYLE_IMPL } from "@/lib/posts/styles/render";
import { parseScript, SCENE_IDS, STYLES, type Script, type StyleId } from "@/lib/posts/styles/script";
import { stressScript } from "./support/stress";

const FIXTURES = ["python-tenacity", "airflow-pools"] as const;
const TOPIC = { "python-tenacity": "Python", "airflow-pools": "Airflow" };
const script = (name: string) => parseScript(JSON.parse(readFileSync(join(__dirname, "fixtures", `tip-script-${name}.json`), "utf8")));
const GOLDEN_FILE = join(__dirname, "fixtures", "carousel-golden.json");
const golden = JSON.parse(readFileSync(GOLDEN_FILE, "utf8")) as Record<string, string>;
const sha = (b: Uint8Array) => createHash("sha256").update(b).digest("hex");
const failures = (r: ReturnType<typeof renderSlide>, s: Script) => checkSlide(DEFAULT_CHECKS, r, s).filter((c) => !c.passed);

describe("every style draws every scene at the contract's limits", () => {
  const cases = STYLES.flatMap((style) => SCENE_IDS.map((scene) => [style, scene] as const));
  it.each(cases)("%s / %s", (style, scene) => {
    const s = stressScript(scene);
    const index = scene === "cover" ? 0 : 1;
    const r = renderSlide({ script: s, index, style, topic: "Python", postId: 1 });
    expect(failures(r, s)).toEqual([]);
    expect(r.layout.sceneId).toBe(scene);
    expect(r.layout.texts.filter((t) => t.role === "chip").map((t) => t.text).sort()).toEqual(s.slides[index].terms.map((t) => t.term).sort());
  });

  it.each(STYLES)("%s draws the question slide and slides with no terms, labels or tip", (style) => {
    const s = stressScript("flow");
    for (const index of [2]) expect(failures(renderSlide({ script: s, index, style, topic: "Python", postId: 1 }), s)).toEqual([]);
    const bare: Script = { ...s, tip: undefined, slides: s.slides.map((x) => ({ ...x, terms: [], labels: undefined })) };
    for (const index of [0, 1, 2]) expect(failures(renderSlide({ script: bare, index, style, topic: "Python", postId: 1 }), bare)).toEqual([]);
  });

  it.each(STYLES)("%s draws the doc scene without a tip and the code scene with one block", (style) => {
    const doc = stressScript("doc");
    const noTip: Script = { ...doc, tip: undefined };
    expect(failures(renderSlide({ script: noTip, index: 1, style, topic: "SQL", postId: 2 }), noTip)).toEqual([]);
    const code = stressScript("code");
    const one: Script = { ...code, slides: code.slides.map((x, i) => (i === 1 ? { ...x, kind: "fix" as const, scene_id: "code" as const, code: { after: "print('olá')" } } : x)) };
    expect(failures(renderSlide({ script: one, index: 1, style, topic: "SQL", postId: 2 }), one)).toEqual([]);
  });
});

describe("the robot's fixtures in every style", () => {
  const computed: Record<string, string> = {};
  const cases = FIXTURES.flatMap((name) => STYLES.map((style) => [name, style] as const));
  it.each(cases)("%s / %s: every slide and the set pass, the bytes match the golden hash", async (name, style) => {
    const s = script(name);
    const slides = s.slides.map((_, index) => renderSlide({ script: s, index, style, topic: TOPIC[name], postId: name }));
    for (const r of slides) expect(failures(r, s)).toEqual([]);
    expect(checkSet(DEFAULT_CHECKS, slides.map((r) => r.layout), s, { pages: s.slides.length, bytes: 1 }).every((c) => c.passed)).toBe(true);
    const hash = sha(Uint8Array.from(slides.flatMap((r) => [...createHash("sha256").update(r.png).digest()])));
    computed[`${name}/${style}`] = hash;
    if (process.env.UPDATE_GOLDEN) writeFileSync(GOLDEN_FILE, JSON.stringify({ ...golden, ...computed }, null, 2) + "\n");
    expect(hash).toBe(golden[`${name}/${style}`]);
  });
});

describe("determinism", () => {
  const s = stressScript("flow");
  const at = (style: StyleId, postId: number | string, variant = 0, index = 1) => renderSlide({ script: s, index, style, topic: "Python", postId, variant }).png;

  it.each(STYLES)("%s: same input, same bytes; a redo (variant) or another post changes the seed", (style) => {
    const one = sha(at(style, 7));
    expect(sha(at(style, 7))).toBe(one);
    expect(new Set([one, sha(at(style, 7, 1)), sha(at(style, 8))]).size).toBe(3);
  });

  it("the layout is plain data and identical across builds", () => {
    const a = buildSlide({ script: s, index: 1, style: "sistema", topic: "Python", postId: 1 }).layout;
    const b = buildSlide({ script: s, index: 1, style: "sistema", topic: "Python", postId: 1 }).layout;
    expect(JSON.parse(JSON.stringify(a))).toEqual(b);
    expect(a.source).toBe("code");
  });
});

describe("an AI scene with the text drawn by code", () => {
  /** a "model picture": stripes in the style's own colours, so the palette share is high */
  const picture = (style: StyleId, colours = STYLE_IMPL[style].palette) => {
    const side = 64;
    const rgba = new Uint8Array(side * side * 4);
    for (let i = 0; i < side * side; i++) {
      const hex = colours[Math.floor(i / side / 8) % colours.length];
      rgba.set([parseInt(hex.slice(1, 3), 16), parseInt(hex.slice(3, 5), 16), parseInt(hex.slice(5, 7), 16), 255], i * 4);
    }
    return { bytes: encodePng(rgba, side, side), mediaType: "image/png" };
  };

  it.each(STYLES)("%s: the scene is the model's, quantised; captions and chips still pass every check", (style) => {
    const s = stressScript("flow");
    const q = quantise(decode(picture(style)), STYLE_IMPL[style].palette, 60);
    expect(q.share).toBeGreaterThan(0.9);
    const r = renderSlide({ script: s, index: 1, style, topic: "Python", postId: 1, ai: encodePng(q.rgba, AI_SIDE, AI_SIDE), aiShare: q.share });
    expect(r.layout.source).toBe("ai");
    expect(r.layout.paletteShare).toBe(q.share);
    expect(failures(r, s)).toEqual([]);
    const off = renderSlide({ script: s, index: 1, style, topic: "Python", postId: 1, ai: encodePng(q.rgba, AI_SIDE, AI_SIDE) });
    expect(failures(off, s).map((c) => c.id)).toEqual(["palette"]);
  });

  it("text-heavy scenes ignore the AI picture; a slide without terms keeps the whole area", () => {
    expect(AI_SCENES).not.toContain("code");
    const s = stressScript("code");
    const q = encodePng(new Uint8Array(AI_SIDE * AI_SIDE * 4).fill(255), AI_SIDE, AI_SIDE);
    expect(renderSlide({ script: s, index: 1, style: "diagrama", topic: "Python", postId: 1, ai: q }).layout.source).toBe("code");
    const bare = { ...s, slides: s.slides.map((x) => ({ ...x, terms: [] })) };
    const cover = buildSlide({ script: bare, index: 0, style: "rabisco", topic: "Python", postId: 1, ai: q }).layout;
    expect(cover.source).toBe("ai");
    expect(cover.key.h).toBe(cover.scene.h);
  });
});
