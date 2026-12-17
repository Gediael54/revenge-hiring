/**
 * The drawing surface of one slide: the art (SVG strings, in paint order) and the text on top of it, kept apart so
 * the re-check can see the pixels under each text box. Every text drawn goes through `text()`, which shapes it with
 * the vendored fonts, wraps and shrinks it within its box and records it in the layout (role, string, lines, size,
 * floor, colour, box). Text is always drawn by code, from our strings.
 */
import { markerBand, type Pt, type Rect } from "./kit";
import { fit, measure, metrics, shape, type FontId } from "./text";

export const W = 1080;
export const H = 1350;
/** LinkedIn's document viewer crops nothing inside this margin. */
export const SAFE = 60;
export const SAFE_RECT: Rect = { x: SAFE, y: SAFE, w: W - 2 * SAFE, h: H - 2 * SAFE };

/**
 * title / caption: the slide's caption; chip: a term; note: a term's explanation; node: the name of a scene object;
 * code: a line of code; url: a line of the doc address; section: the doc section's name; heading: a panel's title ("Antes"); badge: a step number; chrome: topic, counter, beat name, hint, panel
 * headings (our fixed strings).
 */
export type Role = "title" | "caption" | "chip" | "note" | "node" | "code" | "url" | "section" | "heading" | "badge" | "chrome";

export type TextItem = {
  role: Role;
  text: string;
  lines: string[];
  widths: number[];
  font: FontId;
  size: number;
  floor: number;
  color: string;
  box: Rect;
  maxWidth: number;
  maxLines: number;
  missing: string[];
};

export type Marker = { color: string; kind: "under" | "hi"; seed: number; opacity?: number };

export type TextSpec = {
  text: string;
  font: FontId;
  size: number;
  /** the smallest size the text may shrink to; equal to size for fixed text */
  floor?: number;
  x: number;
  y: number;
  maxWidth?: number;
  maxLines?: number;
  lineHeight?: number;
  color: string;
  role: Role;
  align?: "left" | "center" | "right";
  tracking?: number;
  skew?: number;
  /** a stroke of this colour around the glyphs, under them: keeps text clear of lines that pass behind it */
  halo?: string;
  /** words drawn in another colour and / or over a marker stroke */
  highlight?: { words: string[]; color?: string; marker?: Marker };
};

const norm = (w: string) => w.toLowerCase().replace(/[^\p{L}\p{N}_@.]/gu, "").replace(/^\.+|\.+$/g, "");

export class Canvas {
  readonly art: string[] = [];
  readonly glyphs: string[] = [];
  readonly texts: TextItem[] = [];
  /** scene objects text should keep away from */
  readonly obstacles: Rect[] = [];
  /** the scene's edges and leaders: chips keep off them when they can */
  readonly lines: Pt[][] = [];
  key: Rect | null = null;
  defs = "";

  add(svg: string): void {
    this.art.push(svg);
  }

  text(o: TextSpec): TextItem {
    const floor = o.floor ?? o.size;
    const maxWidth = o.maxWidth ?? measure(o.font, o.text, o.size, o.tracking) + 1;
    const { size, lines } = fit(o.font, o.text, o.size, floor, maxWidth, o.maxLines ?? 1, o.tracking);
    const lh = size * (o.lineHeight ?? 1.2);
    const m = metrics(o.font, size);
    const widths = lines.map((l) => measure(o.font, l, size, o.tracking));
    const boxW = Math.max(...widths, 0);
    const left = o.align === "center" ? o.x - boxW / 2 : o.align === "right" ? o.x - boxW : o.x;
    const marks = new Set((o.highlight?.words ?? []).map(norm));
    const missing: string[] = [];
    lines.forEach((line, i) => {
      const lx = o.align === "center" ? o.x - widths[i] / 2 : o.align === "right" ? o.x - widths[i] : o.x;
      const baseline = o.y + i * lh + (lh - (m.ascent + m.descent)) / 2 + m.ascent;
      const words = line.split(" ");
      let plain = "";
      let hot = "";
      words.forEach((w, j) => {
        const x = lx + (j ? measure(o.font, words.slice(0, j).join(" ") + " ", size, o.tracking) : 0);
        const run = shape(o.font, w, size, x, baseline, o.tracking, o.skew);
        missing.push(...run.missing);
        if (marks.has(norm(w))) {
          hot += run.d;
          const mk = o.highlight!.marker;
          if (mk) {
            const bare = w.replace(/[^\p{L}\p{N}_@)]+$/u, "");
            const x2 = x + measure(o.font, bare, size, o.tracking);
            const band = mk.kind === "under" ? markerBand(x, x2, baseline + size * 0.16, size * 0.24, mk.seed) : markerBand(x, x2, baseline - size * 0.28, size * 0.56, mk.seed);
            this.add(`<path d="${band}" fill="${mk.color}"${mk.opacity ? ` opacity="${mk.opacity}"` : ""}/>`);
          }
        } else plain += run.d;
      });
      if (o.halo) this.add(`<path d="${plain}${hot}" fill="${o.halo}" stroke="${o.halo}" stroke-width="${Math.max(6, size * 0.28)}" stroke-linejoin="round"/>`);
      if (plain) this.glyphs.push(`<path d="${plain}" fill="${o.color}"/>`);
      if (hot) this.glyphs.push(`<path d="${hot}" fill="${o.highlight?.color ?? o.color}"/>`);
    });
    const item: TextItem = {
      role: o.role,
      text: o.text,
      lines,
      widths,
      font: o.font,
      size,
      floor,
      color: o.color,
      box: { x: left, y: o.y, w: boxW, h: lines.length * lh },
      maxWidth,
      maxLines: o.maxLines ?? 1,
      missing,
    };
    this.texts.push(item);
    return item;
  }

  /** The whole slide; without the text (the pixels under it); or the text alone (where the glyphs are). */
  svg(layer: "all" | "under" | "text" = "all"): string {
    const head = `<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">`;
    const defs = this.defs ? `<defs>${this.defs}</defs>` : "";
    if (layer === "text") return `${head}${this.glyphs.join("").replace(/fill="[^"]*"/g, 'fill="#000"')}</svg>`;
    return `${head}${defs}${this.art.join("")}${layer === "all" ? this.glyphs.join("") : ""}</svg>`;
  }
}
