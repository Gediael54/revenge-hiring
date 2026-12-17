/**
 * One slide of a carousel in one style: the SVG built as a string (shared skeleton: background, header, caption,
 * scene, term chips), rasterised by resvg with no system font (all text is already paths), plus the layout the
 * re-check reads (every text box, the key element, the scene area). Same input, same bytes: the only randomness is
 * seeded by hash(post_id, slide_index, style).
 */
import { Resvg } from "@resvg/resvg-js";
import { Canvas, H, SAFE, W, type TextItem } from "./canvas";
import { rng, slideSeed, type Pt, type Rect } from "./kit";
import { diagrama } from "./diagrama";
import { isometrico } from "./isometrico";
import { rabisco } from "./rabisco";
import { drawScene, placeTerms } from "./scenes";
import { KIND_LABELS, type Kind, type SceneId, type Script, type StyleId } from "./script";
import { sistema } from "./sistema";
import type { Ctx, Style } from "./style";

export const STYLE_IMPL: Record<StyleId, Style> = { sistema, isometrico, rabisco, diagrama };

/** Scenes the image model may draw; text-heavy scenes (code, doc, checklist) are always drawn by code. */
export const AI_SCENES: readonly SceneId[] = ["cover", "manual", "repeat", "flow", "fix", "retry", "schedule", "question"];

export type Layout = {
  style: StyleId;
  paletteVersion: string;
  width: number;
  height: number;
  index: number;
  kind: Kind;
  sceneId: SceneId;
  source: "code" | "ai";
  texts: TextItem[];
  key: Rect;
  scene: Rect;
  /** AI scene only: share of its pixels already within the style's palette before quantisation */
  paletteShare?: number;
};

export type Rendered = {
  png: Uint8Array;
  layout: Layout;
  /** RGBA of the slide without its text: what is under each text box */
  under: Uint8Array;
  /** RGBA of the text alone: where the glyphs are */
  mask: Uint8Array;
};

export type SlideInput = {
  script: Script;
  index: number;
  style: StyleId;
  topic: string;
  postId: number | string;
  /** a redo of the slide ("Refazer este quadro") changes the seed */
  variant?: number;
  /** the image model's scene, already quantised to the style's palette (PNG) */
  ai?: Uint8Array | null;
  /** what quantise() measured on the AI scene */
  aiShare?: number;
};

const rasterise = (svg: string) => new Resvg(svg, { font: { loadSystemFonts: false } }).render();

/** A chip row of the legend band reserved when the chips find no room next to the scene. */
export const LEGEND_ROW = 150;

/**
 * The SVG of the slide and its layout (no raster yet). When a term chip finds no free spot, the slide is drawn
 * again with the scene shortened by one legend row at the bottom, up to one row per term.
 */
export function buildSlide(input: SlideInput): { cv: Canvas; layout: Layout } {
  const terms = input.script.slides[input.index].terms.length;
  for (let rows = 0; ; rows++) {
    const out = buildOnce(input, rows);
    if (!out.lost || rows >= terms) return out;
  }
}

function buildOnce(input: SlideInput, rows: number): { cv: Canvas; layout: Layout; lost: number } {
  const st = STYLE_IMPL[input.style];
  const slide = input.script.slides[input.index];
  const seed = slideSeed(input.postId, input.index, input.style, input.variant ?? 0);
  const cv = new Canvas();
  const c: Ctx = {
    cv,
    seed,
    rnd: rng(seed),
    dark: st.dark(slide.kind, slide.scene_id),
    slide,
    index: input.index,
    total: input.script.slides.length,
    topic: input.topic,
    kindLabel: KIND_LABELS[slide.kind],
    area: { x: SAFE, y: SAFE, w: W - 2 * SAFE, h: H - 2 * SAFE },
    tip: input.script.tip,
  };
  st.background(c);
  const head = st.chrome(c);
  let scene: Rect;
  if (slide.kind === "cover") {
    const hint = st.hint(c);
    const title = st.caption(c, { bottom: hint.y - 44 });
    scene = { x: 64, y: head + 28, w: W - 128, h: title.box.y - 44 - (head + 28) };
  } else {
    const cap = st.caption(c, { top: head + 56 });
    const top = cap.box.y + cap.box.h + 48;
    scene = { x: 64, y: top, w: W - 128, h: H - SAFE - 10 - top };
  }
  const drawn = { ...scene, h: scene.h - rows * LEGEND_ROW };
  c.area = drawn;
  const ai = input.ai && AI_SCENES.includes(slide.scene_id) ? input.ai : null;
  let anchors: Pt[];
  if (ai) {
    // the chips go in a legend band under the image (one row, more when they do not fit)
    const img = { x: scene.x, y: scene.y, w: scene.w, h: drawn.h - (slide.terms.length ? LEGEND_ROW : 0) };
    cv.defs += `<clipPath id="ai"><rect x="${img.x}" y="${img.y}" width="${img.w}" height="${Math.round(img.h)}" rx="24"/></clipPath>`;
    cv.add(
      `<image x="${img.x}" y="${img.y}" width="${img.w}" height="${Math.round(img.h)}" preserveAspectRatio="xMidYMid slice" clip-path="url(#ai)" href="data:image/png;base64,${Buffer.from(ai).toString("base64")}"/>`,
    );
    cv.key = img;
    anchors = [[img.x + img.w / 2, img.y + img.h]];
  } else {
    const out = drawScene(st, c, slide.scene_id, drawn);
    cv.key = out.key;
    anchors = out.anchors;
  }
  const lost = placeTerms(st, c, slide.terms, ai ? slide.terms.map(() => anchors[0]) : anchors, scene);
  const layout: Layout = {
    style: input.style,
    paletteVersion: st.paletteVersion,
    width: W,
    height: H,
    index: input.index,
    kind: slide.kind,
    sceneId: slide.scene_id,
    source: ai ? "ai" : "code",
    texts: cv.texts,
    key: cv.key,
    scene,
    ...(ai ? { paletteShare: input.aiShare ?? 0 } : {}),
  };
  return { cv, layout, lost };
}

/** The slide as PNG, with its layout and the two pixel layers the legibility check reads. */
export function renderSlide(input: SlideInput): Rendered {
  const { cv, layout } = buildSlide(input);
  const full = rasterise(cv.svg("all"));
  return {
    png: new Uint8Array(full.asPng()),
    layout,
    under: new Uint8Array(rasterise(cv.svg("under")).pixels),
    mask: new Uint8Array(rasterise(cv.svg("text")).pixels),
  };
}
