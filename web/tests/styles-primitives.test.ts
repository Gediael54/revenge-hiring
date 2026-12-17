// @vitest-environment node
// The drawing primitives the styles share (canvas, text, kit, scenes) and the style primitives on inputs the scenes of
// the fixtures do not produce: edges in every direction, titled plain panels, a node label with no room left, and
// the scenes without labels, terms or one of the code blocks.
import { describe, expect, it } from "vitest";
import { Canvas, SAFE_RECT } from "@/lib/posts/styles/canvas";
import { checkSlide, DEFAULT_CHECKS } from "@/lib/posts/styles/checks";
import { C as DIAGRAMA, diagrama } from "@/lib/posts/styles/diagrama";
import { C as ISOMETRICO, isometrico } from "@/lib/posts/styles/isometrico";
import { rng, wobble, type Rect } from "@/lib/posts/styles/kit";
import { rabisco } from "@/lib/posts/styles/rabisco";
import { renderSlide } from "@/lib/posts/styles/render";
import { breakUrl } from "@/lib/posts/styles/scenes";
import { STYLES, type Script, type ScriptSlide } from "@/lib/posts/styles/script";
import { arrow, K, sistema } from "@/lib/posts/styles/sistema";
import type { Ctx, NodeSpec, Placed, Style } from "@/lib/posts/styles/style";
import { shape, wrap } from "@/lib/posts/styles/text";
import { stressScript } from "./support/stress";

const SLIDE: ScriptSlide = { kind: "why", caption: "Legenda", scene_id: "flow", terms: [] };

function ctx(area: Rect = SAFE_RECT): Ctx {
  return { cv: new Canvas(), seed: 7, rnd: rng(7), dark: false, slide: SLIDE, index: 1, total: 3, topic: "Python", kindLabel: "Por quê", area };
}

/** A drawn node at (x, y) with a 100 x 100 box, as the scenes hand it to edge(). */
const placed = (id: string, x: number, y: number): Placed => {
  const spec: NodeSpec = { id, c: [x, y], size: 100, state: "idle", icon: "load", maxW: 200 };
  return { ...spec, box: { x: x - 50, y: y - 50, w: 100, h: 100 }, anchor: [x, y + 50] };
};

/** Every number of an SVG path, in order. */
const numbers = (svg: string) => (svg.match(/d="([^"]+)"/)?.[1].match(/-?\d+(\.\d+)?/g) ?? []).map(Number);

describe("canvas, text and kit", () => {
  it("right-aligned text ends at x, line by line", () => {
    const cv = new Canvas();
    const t = cv.text({ text: "Fim", font: "sans", size: 40, x: 500, y: 100, color: "#000000", role: "chrome", align: "right" });
    expect(t.box.x + t.box.w).toBeCloseTo(500);
  });

  it("a line of highlighted words only is drawn in the highlight colour", () => {
    const cv = new Canvas();
    cv.text({ text: "retry", font: "sans", size: 40, x: 0, y: 0, color: "#000000", role: "caption", highlight: { words: ["retry"], color: "#ff0000" } });
    expect(cv.glyphs).toHaveLength(1);
    expect(cv.glyphs[0]).toContain('fill="#ff0000"');
  });

  it("a character the font lacks is reported as missing; blank text wraps to no lines", () => {
    expect(shape("sans", "a中", 40).missing).toEqual(["中"]);
    expect(shape("sans", "ação", 40).missing).toEqual([]);
    expect(wrap("sans", "   ", 40, 300)).toEqual([]);
  });

  it("a wobbly line through a repeated point stays a valid path", () => {
    const d = wobble([[0, 0], [0, 0], [100, 0]], 3);
    expect(d).not.toContain("NaN");
    expect(d.startsWith("M0")).toBe(true);
  });

  it("an address breaks after its slashes, and a segment wider than the line is cut anywhere", () => {
    expect(breakUrl("https://a.dev/b/c", 10_000, 22)).toEqual(["https://a.dev/b/c"]);
    expect(breakUrl("ab", 5, 22)).toEqual(["a", "b"]);
  });

  it("sistema's arrow between boxes with the same centre is still a valid path", () => {
    const r = { x: 0, y: 0, w: 10, h: 10 };
    expect(arrow(r, r, K.ink, 5, 24)).not.toContain("NaN");
  });
});

describe("edges", () => {
  it("diagrama: a step to the left leaves the left side of the first box and ends beside the second", () => {
    const d = numbers(diagrama.edge(ctx(), placed("a", 600, 300), placed("b", 200, 340), "go"));
    expect(d[0]).toBe(550);
    expect(d[d.length - 1]).toBe(260);
  });

  it("diagrama: boxes at the same height are joined by a straight line", () => {
    const svg = diagrama.edge(ctx(), placed("a", 200, 300), placed("b", 600, 301), "dashed");
    expect(svg).toMatch(/d="M250,300 H540"/);
    expect(svg).toContain('stroke-dasharray="9 9"');
  });

  it("diagrama: stacked boxes are joined by a curve from the bottom down, or from the top up", () => {
    const down = numbers(diagrama.edge(ctx(), placed("a", 300, 200), placed("b", 320, 600), "go"));
    expect(down.slice(0, 2)).toEqual([300, 250]);
    expect(down.slice(-2)).toEqual([320, 540]);
    const up = numbers(diagrama.edge(ctx(), placed("a", 300, 600), placed("b", 320, 200), "go"));
    expect(up.slice(0, 2)).toEqual([300, 550]);
    expect(up.slice(-2)).toEqual([320, 260]);
  });

  it("rabisco: boxes at the same height get a flatter curve than a step up or down", () => {
    const bow = (dy: number) => {
      const ys = numbers(rabisco.edge(ctx(), placed("a", 200, 400), placed("b", 700, 400 + dy), "go")).filter((_, i) => i % 2 === 1);
      return Math.max(...ys) - Math.min(...ys) - Math.abs(dy);
    };
    expect(bow(0)).toBeLessThan(bow(1));
    expect(bow(0)).toBeLessThan(bow(-1));
  });
});

describe("panels with a title", () => {
  const cases: [Style, (c: Ctx) => string][] = [
    [diagrama, (c) => c.cv.texts[0].color],
    [isometrico, (c) => c.cv.art.find((a) => a.includes('height="40"'))!],
    [sistema, (c) => c.cv.art.find((a) => a.includes('height="44"'))!],
  ];

  it.each(cases)("%s: a plain panel's title is in the neutral colour, a bad one in red", (st, tag) => {
    const plain = ctx();
    st.panel(plain, { x: 100, y: 100, w: 600, h: 300 }, "plain", "Página");
    const bad = ctx();
    st.panel(bad, { x: 100, y: 100, w: 600, h: 300 }, "bad", "Antes");
    expect(plain.cv.texts.map((t) => [t.role, t.text])).toEqual([["heading", st.id === "diagrama" ? "PÁGINA" : "Página"]]);
    expect(tag(plain)).not.toBe(tag(bad));
    const neutral = { diagrama: DIAGRAMA.blue, isometrico: ISOMETRICO.ink, sistema: K.ink }[st.id as "diagrama" | "isometrico" | "sistema"];
    expect(tag(plain)).toContain(neutral);
  });
});

describe("isometrico: a node's name with no room around it", () => {
  it("goes right above the object, on its own leader", () => {
    const c = ctx({ x: 400, y: 400, w: 40, h: 40 });
    const node = isometrico.node(c, { id: "a", c: [420, 420], size: 104, state: "run", icon: "clean", label: "extrair", n: "1", maxW: 300 });
    const chip = c.cv.obstacles[c.cv.obstacles.length - 1];
    expect(chip.y + chip.h).toBeCloseTo(node.box.y - 30);
    expect(c.cv.texts.map((t) => [t.role, t.text])).toEqual([
      ["badge", "1"],
      ["node", "extrair"],
    ]);
  });
});

describe("scenes without labels, terms or one of the code blocks still pass every check", () => {
  const withSlide = (slide: ScriptSlide): Script => {
    const s = stressScript("flow");
    return { ...s, slides: [s.slides[0], slide, s.slides[2]] };
  };
  const failures = (s: Script, style: (typeof STYLES)[number]) =>
    checkSlide(DEFAULT_CHECKS, renderSlide({ script: s, index: 1, style, topic: "Python", postId: 3 }), s).filter((c) => !c.passed);

  it.each(STYLES)("%s: a checklist with no labels draws three bars; code with only the 'before' block and a blank line", (style) => {
    const checklist = withSlide({ kind: "lesson", caption: "Três passos", scene_id: "checklist", terms: [] });
    expect(failures(checklist, style)).toEqual([]);
    const before = withSlide({ kind: "before_after", caption: "Antes", scene_id: "code", terms: [], code: { before: "x = 1\n\ny = 2" } });
    expect(failures(before, style)).toEqual([]);
  });
});
