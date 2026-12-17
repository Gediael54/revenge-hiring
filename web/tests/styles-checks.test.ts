// @vitest-environment node
// The image re-check (docs/carousel-engine.md, "Image re-check") on hand-made layouts: each rule passes a drawing that
// meets it and names what is wrong with one that does not. The real renderers' slides are checked in
// tests/styles-render.test.ts.
import { describe, expect, it } from "vitest";
import type { TextItem } from "@/lib/posts/styles/canvas";
import { accentProblems, checkSet, checkSlide, checksOf, DEFAULT_CHECKS, failShare, hexLum, ratio, type CheckKind, type ImageCheck } from "@/lib/posts/styles/checks";
import type { Layout, Rendered } from "@/lib/posts/styles/render";
import type { Script, ScriptSlide } from "@/lib/posts/styles/script";

const SIDE = 40;

/** The 24 bytes of a PNG header that pngSize reads. */
function pngHeader(width: number, height: number): Uint8Array {
  const b = new Uint8Array(24);
  b.set([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);
  const v = new DataView(b.buffer);
  v.setUint32(16, width);
  v.setUint32(20, height);
  return b;
}

const text = (o: Partial<TextItem> = {}): TextItem => {
  const t = o.text ?? "Legenda";
  return {
    role: "caption",
    text: t,
    lines: [t],
    widths: [10],
    font: "sans",
    size: 40,
    floor: 40,
    color: "#000000",
    box: { x: 10, y: 10, w: 10, h: 10 },
    maxWidth: 20,
    maxLines: 1,
    missing: [],
    ...o,
  };
};

const SLIDE: ScriptSlide = { kind: "why", caption: "Legenda", scene_id: "flow", terms: [{ term: "retry", label: "tenta de novo" }], labels: ["etapa"] };
const COVER: ScriptSlide = { kind: "cover", caption: "Capa", scene_id: "cover", terms: [] };
const TIP = { id: "t", technology: "python", feature: "f", feature_code: "c", doc_url: "https://docs.dev/a", doc_section: "Retrying", problem_ref: "p" };
const SCRIPT: Script = { version: 1, publication_title: "Título", slides: [COVER, SLIDE], tip: TIP };

const LAYOUT: Layout = {
  style: "sistema",
  paletteVersion: "sistema-1",
  width: SIDE,
  height: SIDE,
  index: 1,
  kind: "why",
  sceneId: "flow",
  source: "code",
  texts: [],
  key: { x: 30, y: 30, w: 5, h: 5 },
  scene: { x: 0, y: 0, w: SIDE, h: SIDE },
};

const rendered = (layout: Partial<Layout> = {}, extra: Partial<Rendered> = {}): Rendered => ({
  png: pngHeader(SIDE, SIDE),
  layout: { ...LAYOUT, ...layout },
  under: new Uint8Array(SIDE * SIDE * 4),
  mask: new Uint8Array(SIDE * SIDE * 4),
  ...extra,
});

const rule = (kind: CheckKind, params: Record<string, unknown> = {}): ImageCheck => ({ id: kind, kind, params, label: `rule ${kind}` });
const one = (r: ImageCheck, x: Rendered, script = SCRIPT) => checkSlide([r], x, script)[0];

describe("checksOf reads the image_checks rows", () => {
  it("anything that is not a list of rows gives the defaults", () => {
    expect(checksOf(null)).toBe(DEFAULT_CHECKS);
    expect(checksOf({ rows: 1 })).toBe(DEFAULT_CHECKS);
    expect(checksOf([])).toBe(DEFAULT_CHECKS);
  });

  it("keeps the active rows of known kinds, ordered by position (no position first)", () => {
    const rows = [
      { id: "b", kind: "size", position: 20 },
      { id: "off", kind: "palette", position: 1, active: false },
      { id: "x", kind: "weird", position: 2 },
      { id: "a", kind: "accents" },
      { id: "c", kind: "legibility", position: 5, active: true },
    ];
    expect(checksOf(rows).map((r) => r.id)).toEqual(["a", "c", "b"]);
  });
});

describe("contrast", () => {
  it("black on white is 21:1; a dark channel uses the linear part of the sRGB curve", () => {
    expect(ratio(hexLum("#ffffff"), hexLum("#000000"))).toBeCloseTo(21);
    expect(hexLum("#000000")).toBe(0);
    expect(hexLum("#0a0a0a")).toBeCloseTo(0.003, 3);
  });

  it("failShare counts only glyph pixels; a box with no glyph fails nothing", () => {
    const t = text({ box: { x: 0, y: 0, w: 2, h: 1 } });
    const mask = new Uint8Array(SIDE * SIDE * 4);
    const under = new Uint8Array(SIDE * SIDE * 4);
    expect(failShare(t, under, mask, SIDE, SIDE, 4.5)).toBe(0);
    mask[3] = 255; // one glyph pixel, black text on black
    expect(failShare(t, under, mask, SIDE, SIDE, 4.5)).toBe(1);
    under.set([255, 255, 255, 255], 0); // now on white
    expect(failShare(t, under, mask, SIDE, SIDE, 4.5)).toBe(0);
  });
});

describe("checkSlide", () => {
  it("each result names the rule and the slide (1-based); consistency is left to the set", () => {
    const results = checkSlide([rule("size", { width: SIDE, height: SIDE }), rule("consistency")], rendered(), SCRIPT);
    expect(results).toEqual([{ id: "size", label: "rule size", passed: true, slide: 2, detail: "" }]);
  });

  it("size: the PNG and the layout must have the size of the rule (1080 x 1350 by default)", () => {
    expect(one(rule("size"), rendered()).detail).toBe("imagem fora de 1080 x 1350");
    expect(one(rule("size", { width: SIDE, height: SIDE }), rendered({}, { png: Uint8Array.of(1, 2, 3) })).passed).toBe(false);
    expect(one(rule("size", { width: SIDE, height: SIDE }), rendered({ width: 41 })).passed).toBe(false);
  });

  it("text_fits: inside the safe margin, inside its box, never under the floor", () => {
    const fits = rule("text_fits", { safe_margin: 2, floors: { caption: 40 } });
    expect(one(fits, rendered({ texts: [text()] })).passed).toBe(true);
    expect(one(fits, rendered({ texts: [text({ box: { x: 0, y: 10, w: 10, h: 10 } })] })).detail).toBe('"Legenda" fora da margem');
    expect(one(fits, rendered({ texts: [text({ widths: [21] })] })).detail).toBe('"Legenda" não cabe na caixa');
    expect(one(fits, rendered({ texts: [text({ lines: ["Leg", "enda"] })] })).detail).toBe('"Legenda" não cabe na caixa');
    expect(one(fits, rendered({ texts: [text({ size: 30, floor: 20 })] })).detail).toBe('"Legenda" menor que 40 px');
    // a role without a floor in the rule keeps the text's own floor
    expect(one(fits, rendered({ texts: [text({ role: "chrome", size: 18, floor: 20 })] })).detail).toBe('"Legenda" menor que 20 px');
    // no parameters: the 60 px margin and no floors from the rule
    expect(one(rule("text_fits"), rendered({ texts: [text()] })).detail).toBe('"Legenda" fora da margem');
  });

  it("no_overlap: no text over the key element (unless it belongs to an object) nor over another text", () => {
    const over = rule("no_overlap");
    const onKey = { x: 30, y: 30, w: 5, h: 5 };
    expect(one(over, rendered({ texts: [text(), text({ text: "Outro", box: { x: 0, y: 25, w: 5, h: 5 } })] })).passed).toBe(true);
    expect(one(over, rendered({ texts: [text({ box: onKey })] })).detail).toBe('"Legenda" sobre o elemento principal');
    expect(one(over, rendered({ texts: [text({ role: "node", text: "etapa", box: onKey })] })).passed).toBe(true);
    expect(one(over, rendered({ texts: [text(), text({ text: "Outro", box: { x: 12, y: 12, w: 10, h: 10 } })] })).detail).toBe('"Legenda" sobre "Outro"');
  });

  it("legibility: large text needs 3:1, body text 4.5:1, within the share of failing pixels allowed", () => {
    const mask = new Uint8Array(SIDE * SIDE * 4);
    const under = new Uint8Array(SIDE * SIDE * 4);
    for (let i = 0; i < SIDE * SIDE; i++) {
      mask[i * 4 + 3] = 255;
      under.set([118, 118, 118, 255], i * 4); // #767676 on white is 4.54:1
    }
    const white = (size: number) => text({ color: "#ffffff", size, box: { x: 0, y: 0, w: SIDE, h: SIDE } });
    const legible = rule("legibility", { body: 4.5, large: 3, large_px: 24, max_fail_share: 0.05 });
    expect(one(legible, rendered({ texts: [white(30), white(16)] }, { under, mask })).passed).toBe(true);
    const strict = rule("legibility", { body: 7, large: 5, large_px: 24 });
    expect(one(strict, rendered({ texts: [white(30)] }, { under, mask })).detail).toBe('"Legenda" com pouco contraste (100% abaixo de 5:1)');
    expect(one(strict, rendered({ texts: [white(16)] }, { under, mask })).detail).toBe('"Legenda" com pouco contraste (100% abaixo de 7:1)');
    // the defaults: black text on black
    expect(one(rule("legibility"), rendered({ texts: [text({ box: { x: 0, y: 0, w: 4, h: 4 } })] }, { mask })).passed).toBe(false);
  });

  it("palette: an AI scene must be mostly in the style's colours; a code drawing always is", () => {
    const palette = rule("palette", { min_share: 0.55 });
    expect(one(palette, rendered({ source: "ai", paletteShare: 0.9 })).passed).toBe(true);
    expect(one(palette, rendered({ source: "ai", paletteShare: 0.2 })).detail).toBe("cena da IA fora da paleta");
    expect(one(rule("palette"), rendered({ source: "ai" })).passed).toBe(false);
    expect(one(palette, rendered({ source: "code" })).passed).toBe(true);
  });

  it("only the first three problems go in the detail", () => {
    const texts = ["a", "b", "c", "d"].map((t) => text({ text: t, box: { x: 0, y: 0, w: 5, h: 5 } }));
    expect(one(rule("text_fits", { safe_margin: 2 }), rendered({ texts })).detail).toBe('"a" fora da margem; "b" fora da margem; "c" fora da margem');
  });
});

describe("accents: the text drawn is the script's, exactly", () => {
  const good = () => [
    text(),
    text({ role: "chip", text: "retry" }),
    text({ role: "note", text: "tenta de novo" }),
    text({ role: "node", text: "etapa" }),
    text({ role: "url", text: "https://docs.dev/a" }),
    text({ role: "section", text: "Retrying" }),
  ];
  const problems = (texts: TextItem[], slide = SLIDE, script = SCRIPT, layout: Partial<Layout> = {}) => accentProblems({ ...LAYOUT, ...layout, texts }, slide, script);

  it("passes the slide as written, and the accents rule reports through checkSlide", () => {
    expect(problems(good())).toEqual([]);
    expect(one(rule("accents"), rendered({ texts: good() })).passed).toBe(true);
    expect(one(rule("accents"), rendered({ texts: [] })).detail).toBe("legenda diferente do roteiro; termos diferentes do roteiro; explicações diferentes do roteiro");
  });

  it("a character with no glyph and a line break that loses text", () => {
    expect(problems([...good().slice(1), text({ missing: ["中"] })])).toEqual(['sem glifo para "中"']);
    expect(problems([...good().slice(1), text({ lines: ["Leg"] })])).toEqual(['"Legenda" quebrado com perda']);
  });

  it("caption, terms, explanations and object names", () => {
    const [caption, chip, note, node, url, section] = good();
    expect(problems([text({ text: "Legend" }), chip, note, node, url, section])).toEqual(["legenda diferente do roteiro"]);
    expect(problems([caption, text({ role: "title", text: "Legenda" }), chip, note, node, url, section])).toEqual(["legenda diferente do roteiro"]);
    expect(problems([caption, text({ role: "chip", text: "retri" }), note, node, url, section])).toEqual(["termos diferentes do roteiro"]);
    expect(problems([caption, chip, text({ role: "note", text: "tenta" }), node, url, section])).toEqual(["explicações diferentes do roteiro"]);
    expect(problems([caption, chip, note, text({ role: "node", text: "outra" }), url, section])).toEqual(["nome de objeto fora do roteiro"]);
    expect(problems([caption, chip, note, node, url, section], { ...SLIDE, labels: undefined })).toEqual(["nome de objeto fora do roteiro"]);
  });

  it("the doc address and section must be the tip's", () => {
    const [caption, chip, note, node] = good();
    expect(problems([caption, chip, note, node, text({ role: "url", text: "https://docs.dev/" }), text({ role: "url", text: "a" })])).toEqual([]);
    expect(problems([caption, chip, note, node, text({ role: "url", text: "https://other.dev" })])).toEqual(["endereço da documentação diferente"]);
    expect(problems([caption, chip, note, node, text({ role: "section", text: "Waiting" })])).toEqual(["seção da documentação diferente"]);
    const noTip = { ...SCRIPT, tip: undefined };
    expect(problems([caption, chip, note, node, text({ role: "url", text: "https://docs.dev/a" })], SLIDE, noTip)).toEqual(["endereço da documentação diferente"]);
  });

  it("a code drawing shows the script's code, line by line, without indentation or blank lines", () => {
    const slide: ScriptSlide = { kind: "before_after", caption: "Legenda", scene_id: "code", terms: [], code: { before: "a()\n\n  b()", after: "c()" } };
    const lines = (xs: string[]) => [text(), ...xs.map((t) => text({ role: "code", text: t }))];
    const at = { sceneId: "code" as const, kind: "before_after" as const };
    expect(problems(lines(["a()", "b()", "c()"]), slide, SCRIPT, at)).toEqual([]);
    expect(problems(lines(["a()", "c()"]), slide, SCRIPT, at)).toEqual(["código diferente do roteiro"]);
    expect(problems(lines(["c()"]), { ...slide, code: { after: "c()" } }, SCRIPT, at)).toEqual([]);
    expect(problems(lines([]), { ...slide, code: undefined }, SCRIPT, at)).toEqual([]);
    // an AI scene never draws the code, so it is not compared
    expect(problems(lines([]), slide, SCRIPT, { ...at, source: "ai" })).toEqual([]);
  });
});

describe("checkSet", () => {
  const summary = (sceneId: Layout["sceneId"], kind: Layout["kind"] = "why", style: Layout["style"] = "sistema", paletteVersion = "sistema-1") => ({ style, paletteVersion, sceneId, kind });
  const rules = [rule("size", { pdf_max_bytes: 100 }), rule("consistency"), rule("accents")];
  const set = (slides: ReturnType<typeof summary>[], pdf = { pages: 2, bytes: 10 }, script = SCRIPT) => checkSet(rules, slides, script, pdf);

  it("passes a set with one slide per script slide, one style, and a PDF that fits; per-slide rules are left out", () => {
    const out = set([summary("cover", "cover"), summary("flow")]);
    expect(out.map((r) => [r.id, r.passed, r.slide])).toEqual([
      ["size_set", true, null],
      ["consistency_set", true, null],
    ]);
  });

  it("the PDF: one page per slide, within the byte limit (100 MB by default)", () => {
    expect(set([summary("cover", "cover"), summary("flow")], { pages: 3, bytes: 101 })[0].detail).toBe("PDF com páginas a mais ou a menos; PDF grande demais");
    expect(checkSet([rule("size")], [], SCRIPT, { pages: 2, bytes: 100 * 1024 * 1024 + 1 })[0].detail).toBe("PDF grande demais");
  });

  it("consistency: one style and palette version, the script's count, each slide the scene its kind allows", () => {
    expect(set([summary("cover", "cover"), summary("flow", "why", "rabisco", "rabisco-1")])[1].detail).toBe("quadros de estilos diferentes");
    expect(set([summary("cover", "cover"), summary("flow", "why", "sistema", "sistema-2")])[1].passed).toBe(false);
    expect(set([summary("cover", "cover")])[1].detail).toBe("número de quadros diferente do roteiro");
    expect(set([summary("cover", "cover"), summary("manual")])[1].detail).toBe("quadro 2 com a cena errada");
    expect(set([summary("cover", "cover"), summary("flow"), summary("flow")])[1].detail).toBe("número de quadros diferente do roteiro; quadro 3 com a cena errada");
    // a script slide whose kind does not allow its scene (only parseScript would refuse it)
    const odd: Script = { ...SCRIPT, slides: [COVER, { ...SLIDE, scene_id: "code" }] };
    expect(set([summary("cover", "cover"), summary("code")], undefined, odd)[1].detail).toBe("quadro 2 com a cena errada");
  });
});
