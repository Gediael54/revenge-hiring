/**
 * Text for the carousel styles: shaped with fontkit from the font files in lib/posts/fonts and drawn as SVG paths,
 * so the renderer needs no system font and what is measured is exactly what is drawn (accents included). Mono
 * code is drawn without ligatures, so "->" stays two characters.
 */
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { create, type Font } from "fontkit";
import { f } from "./kit";

export const FONT_FILES = {
  serif: "Fraunces-Bold.ttf",
  sans: "Inter-Bold.ttf",
  sansMedium: "Inter-Medium.ttf",
  mono: "JetBrainsMono-Bold.ttf",
  monoMedium: "JetBrainsMono-Medium.ttf",
  hand: "Caveat-Variable.ttf",
} as const;
export type FontId = keyof typeof FONT_FILES;

/** Where the font files are (next.config.ts ships them with the /publicacoes functions). */
export const fontDir = () => join(process.cwd(), "lib/posts/fonts");

const cache = new Map<FontId, Font>();

export function font(id: FontId): Font {
  let fnt = cache.get(id);
  if (!fnt) {
    const base = create(readFileSync(join(fontDir(), FONT_FILES[id]))) as Font;
    // Caveat is a variable font: the handwriting is drawn at a firm weight
    fnt = id === "hand" ? base.getVariation({ wght: 650 }) : base;
    cache.set(id, fnt);
  }
  return fnt;
}

const FEATURES: Partial<Record<FontId, Record<string, boolean>>> = {
  mono: { calt: false, liga: false },
  monoMedium: { calt: false, liga: false },
};

/** A shaped run: its width at `size`, the SVG path of its glyphs at (x, baseline) and the characters with no glyph. */
export type Run = { width: number; d: string; missing: string[] };

/** `tracking` is letter spacing in em (CSS letter-spacing / font-size). `skew` slants the glyphs (a fake italic). */
export function shape(id: FontId, text: string, size: number, x = 0, baseline = 0, tracking = 0, skew = 0): Run {
  const fnt = font(id);
  const run = fnt.layout(text, FEATURES[id]);
  const k = size / fnt.unitsPerEm;
  let cx = 0;
  let d = "";
  const missing: string[] = [];
  run.glyphs.forEach((g, i) => {
    if (g.id === 0) missing.push(String.fromCodePoint(...g.codePoints));
    const pos = run.positions[i];
    const ox = x + cx + pos.xOffset * k;
    const oy = baseline - pos.yOffset * k;
    for (const c of g.path.commands) {
      const a = c.args;
      const xy: string[] = [];
      for (let j = 0; j < a.length; j += 2) xy.push(`${f(ox + a[j] * k + a[j + 1] * k * skew)} ${f(oy - a[j + 1] * k)}`);
      d += CMD[c.command] + xy.join(" ");
    }
    cx += pos.xAdvance * k + tracking * size;
  });
  return { width: Math.max(0, cx - (text ? tracking * size : 0)), d, missing };
}

const CMD: Record<string, string> = { moveTo: "M", lineTo: "L", quadraticCurveTo: "Q", bezierCurveTo: "C", closePath: "Z" };

/** The width of a text at `size`. */
export const measure = (id: FontId, text: string, size: number, tracking = 0) => shape(id, text, size, 0, 0, tracking).width;

/** Ascent and descent of the font at `size`, positive numbers. */
export function metrics(id: FontId, size: number): { ascent: number; descent: number } {
  const fnt = font(id);
  const k = size / fnt.unitsPerEm;
  return { ascent: fnt.ascent * k, descent: Math.abs(fnt.descent) * k };
}

/** Greedy word wrap. A word longer than the line stays alone on its line (the fit check reports it). */
export function wrap(id: FontId, text: string, size: number, maxWidth: number, tracking = 0): string[] {
  const words = text.split(/\s+/).filter(Boolean);
  const lines: string[] = [];
  let line = "";
  for (const w of words) {
    const next = line ? `${line} ${w}` : w;
    if (line && measure(id, next, size, tracking) > maxWidth) {
      lines.push(line);
      line = w;
    } else line = next;
  }
  if (line) lines.push(line);
  return lines;
}

/** The biggest size from `size` down to `floor` (2 px steps) at which the text wraps into `maxLines` within the width. */
export function fit(id: FontId, text: string, size: number, floor: number, maxWidth: number, maxLines: number, tracking = 0): { size: number; lines: string[] } {
  let s = size;
  for (;;) {
    const lines = wrap(id, text, s, maxWidth, tracking);
    const fits = lines.length <= maxLines && lines.every((l) => measure(id, l, s, tracking) <= maxWidth);
    if (fits || s - 2 < floor) return { size: s, lines };
    s -= 2;
  }
}
