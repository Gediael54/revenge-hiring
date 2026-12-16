/**
 * "diagrama": a clean technical diagram, light dotted canvas, rounded nodes with icon tiles, numbered steps and crisp
 * orthogonal arrows. Ported from web/scripts/style-study/diagram.mjs.
 */
import { captionBox, highlightWords } from "./common";
import { block as textBlock } from "./scenes";
import { center, f, icon, leader, pts, type Pt, type Rect } from "./kit";
import type { Ctx, NodeState, Placed, Style } from "./style";
import { measure } from "./text";

export const C = {
  bg: "#f7f8fb",
  ink: "#0f172a",
  sub: "#475569",
  line: "#94a3b8",
  grid: "#e6e9f0",
  blue: "#2563eb",
  violet: "#7c3aed",
  teal: "#0d9488",
  amber: "#b45309",
  red: "#dc2626",
  white: "#ffffff",
  tint: "#e8efff",
};
const TONE: Record<NodeState, string> = { idle: C.blue, run: C.violet, done: C.teal, bad: C.red };

const ARROW = `<marker id="a" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="${C.ink}"/></marker>`;
const DEFS = `<pattern id="dots" width="36" height="36" patternUnits="userSpaceOnUse" x="18" y="18"><circle cx="2" cy="2" r="2" fill="${C.grid}"/></pattern>${ARROW}`;

/** A rounded white node with an icon tile and, when given, its name. */
function nodeBox(c: Ctx, r: Rect, col: string, ic: string, label: string | undefined, size: number, dark = false): void {
  const rad = Math.min(22, r.h * 0.22);
  c.cv.add(`<rect x="${f(r.x)}" y="${f(r.y + 10)}" width="${f(r.w)}" height="${f(r.h)}" rx="${f(rad)}" fill="${C.grid}"/>`);
  c.cv.add(`<rect x="${f(r.x)}" y="${f(r.y)}" width="${f(r.w)}" height="${f(r.h)}" rx="${f(rad)}" fill="${dark ? C.ink : C.white}" stroke="${C.ink}" stroke-width="2.5"/>`);
  const t = r.h - 2 * Math.max(12, r.h * 0.16);
  const tx = label ? r.x + (r.h - t) / 2 : r.x + (r.w - t) / 2;
  const ty = r.y + (r.h - t) / 2;
  // a name that does not fit next to the icon takes the whole node
  const tile = !label || measure("mono", label, 22) <= r.x + r.w - (tx + t + 18) - 12;
  if (tile) {
    c.cv.add(`<rect x="${f(tx)}" y="${f(ty)}" width="${f(t)}" height="${f(t)}" rx="${f(t * 0.22)}" fill="${dark ? "#ffffff" : col}" opacity="0.12"/>`);
    c.cv.add(icon(ic, tx + t * 0.17, ty + t * 0.17, t * 0.66, dark ? "#fbbf24" : col, 2.3));
  }
  const lx = tile ? tx + t + 18 : r.x + 16;
  if (label) c.cv.text({ text: label, font: "mono", size, floor: 22, x: lx, y: r.y + r.h / 2 - size * 0.62, maxWidth: r.x + r.w - lx - 12, color: dark ? C.white : C.ink, role: "node" });
}

/** The step number on a node's top-left corner. */
function step(c: Ctx, x: number, y: number, n: string): void {
  c.cv.add(`<circle cx="${f(x + 26)}" cy="${f(y + 26)}" r="28" fill="${C.ink}" stroke="${C.bg}" stroke-width="4"/>`);
  c.cv.text({ text: n, font: "sans", size: 28, x: x + 26, y: y + 9, align: "center", color: C.white, role: "badge" });
}

export const diagrama: Style = {
  id: "diagrama",
  paletteVersion: "diagrama-1",
  palette: [C.bg, C.ink, C.sub, C.line, C.grid, C.blue, C.violet, C.teal, C.amber, C.white, C.tint],
  prompt:
    "Clean technical diagram illustration on a very light grey dotted canvas: rounded white cards with thin dark " +
    "outlines, simple line icons, crisp orthogonal arrows, accents in blue #2563eb, violet #7c3aed, teal #0d9488 and " +
    "amber #d97706. Scene: {scene}. No text, no letters, no numbers, no logos, no people.",
  dark: () => false,
  fg: () => C.ink,
  ink: () => C.ink,

  background(c) {
    c.cv.defs += DEFS;
    c.cv.add(`<rect width="1080" height="1350" fill="${C.bg}"/><rect width="1080" height="1350" fill="url(#dots)"/>`);
  },

  chrome(c) {
    c.cv.add(`<rect x="72" y="86" width="40" height="4" rx="2" fill="${C.blue}"/>`);
    const eyebrow = (c.kindLabel ? `${c.topic} · ${c.kindLabel}` : c.topic).toLocaleUpperCase("pt-BR");
    c.cv.text({ text: eyebrow, font: "sans", size: 28, x: 128, y: 71, tracking: 0.08, maxWidth: 680, color: C.blue, role: "chrome" });
    const counter = `${c.index + 1}/${c.total}`;
    const cw = measure("mono", counter, 30) + 44;
    c.cv.add(`<rect x="${f(1008 - cw)}" y="64" width="${f(cw)}" height="56" rx="28" fill="${C.white}" stroke="${C.grid}" stroke-width="2"/>`);
    c.cv.text({ text: counter, font: "mono", size: 30, x: 1008 - cw + 22, y: 74, color: C.sub, role: "chrome" });
    return 120;
  },

  caption(c, at) {
    const cover = at.bottom !== undefined;
    const spec = cover ? { size: 92, floor: 52, lines: 5, lh: 1.04, tr: -0.035 } : { size: 62, floor: 40, lines: 3, lh: 1.12, tr: -0.03 };
    const { y } = captionBox("sans", c.slide.caption, spec.size, spec.floor, 936, spec.lines, spec.lh, spec.tr, at);
    return c.cv.text({
      text: c.slide.caption,
      font: "sans",
      size: spec.size,
      floor: spec.floor,
      x: 72,
      y,
      maxWidth: 936,
      maxLines: spec.lines,
      lineHeight: spec.lh,
      tracking: spec.tr,
      color: C.ink,
      role: cover ? "title" : "caption",
      highlight: { words: highlightWords(c.slide, c.tip), color: C.blue },
    });
  },

  hint(c) {
    const t = c.cv.text({ text: "Deslize para ver a história", font: "sansMedium", size: 32, x: 72, y: 1238, color: C.sub, role: "chrome" });
    const x = t.box.x + t.box.w + 22;
    c.cv.add(`<path d="M${f(x)},1258 H${f(x + 26)} M${f(x + 16)},1247 L${f(x + 28)},1258 L${f(x + 16)},1269" fill="none" stroke="${C.ink}" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>`);
    return { x: 72, y: 1230, w: t.box.w + 60, h: 56 };
  },

  cover(c, r) {
    // the conductor as a diagram: a scheduler node fanning out to four tasks
    const k = Math.min(1, r.w / 952, r.h / 470);
    const hub: Pt = [r.x + r.w / 2, r.y + r.h / 2];
    const labels = c.slide.labels ?? [];
    const hubLabel = labels[0];
    const hw = hubLabel ? Math.max(300, measure("mono", hubLabel, 36 * k) + 140) * k : 124 * k;
    const hubBox = { x: hub[0] - hw / 2, y: hub[1] - 56 * k, w: hw, h: 112 * k };
    const tones = [C.blue, C.violet, C.teal, C.amber];
    const icons = ["extract", "clean", "validate", "load"];
    const outs: Rect[] = [0, 1, 2, 3].map((i) => {
      const label = labels[i + 1];
      const w = (label ? Math.max(220, measure("mono", label, 30 * k) + 120) : 96) * k;
      const left = i % 2 === 0;
      const y = i < 2 ? r.y + 12 * k : r.y + r.h - 100 * k;
      return { x: left ? r.x + 8 : r.x + r.w - w - 8, y, w, h: 88 * k };
    });
    outs.forEach((o, i) => {
      const left = o.x < hub[0];
      const end: Pt = [left ? o.x + o.w + 10 : o.x - 10, o.y + o.h / 2];
      const start: Pt = [hub[0] + (left ? -hw * 0.25 : hw * 0.25), o.y < hub[1] ? hubBox.y : hubBox.y + hubBox.h];
      c.cv.add(`<path d="M${f(start[0])},${f(start[1])} C${f(start[0])},${f((start[1] + end[1]) / 2)} ${f(start[0])},${f(end[1])} ${f(end[0])},${f(end[1])}" fill="none" stroke="${C.ink}" stroke-width="3.5" marker-end="url(#a)"/>`);
      nodeBox(c, o, tones[i], icons[(i + c.seed) % 4], labels[i + 1], Math.round(30 * k));
      c.cv.obstacles.push(o);
    });
    nodeBox(c, hubBox, C.ink, "baton", hubLabel, Math.round(36 * k), true);
    return { key: hubBox, anchors: [[hubBox.x + hubBox.w, hub[1]], ...outs.map((o): Pt => [o.x + o.w / 2, o.y + o.h])] };
  },

  stage() {},

  node(c, n): Placed {
    const k = n.size / 104;
    const size = Math.round(34 * Math.max(k, 0.75));
    const h = 112 * k;
    const w = n.label ? Math.min(Math.max(n.maxW, h * 1.5), h + measure("mono", n.label, size) + 34) : h * 1.5;
    const box = { x: n.c[0] - w / 2, y: n.c[1] - h / 2, w, h };
    nodeBox(c, box, TONE[n.state], n.icon, n.label, size);
    if (n.n) step(c, box.x - 22, box.y - 26, n.n);
    return { ...n, box, anchor: [box.x + box.w / 2, box.y + box.h] };
  },

  edge(c, a, b, tone) {
    const dash = tone === "dashed" ? ` stroke-dasharray="9 9"` : "";
    if (tone === "back") {
      const p: Pt = [a.box.x + a.box.w * 0.3, a.box.y - 8];
      const q: Pt = [b.box.x + b.box.w * 0.7, b.box.y - 8];
      const top = Math.min(p[1], q[1]) - 70;
      return `<path d="M${f(p[0])},${f(p[1])} V${f(top + 20)} Q${f(p[0])},${f(top)} ${f(p[0] - 20)},${f(top)} H${f(q[0] + 20)} Q${f(q[0])},${f(top)} ${f(q[0])},${f(top + 20)} V${f(q[1] - 4)}" fill="none" stroke="${C.violet}" stroke-width="3.5" stroke-dasharray="9 9" marker-end="url(#a)"/>`;
    }
    const [ca, cb] = [center(a.box), center(b.box)];
    if (Math.abs(cb[0] - ca[0]) >= Math.abs(cb[1] - ca[1]) * 0.6) {
      const dir = Math.sign(cb[0] - ca[0]);
      const x1 = dir > 0 ? a.box.x + a.box.w : a.box.x;
      const x2 = dir > 0 ? b.box.x - 10 : b.box.x + b.box.w + 10;
      const [y1, y2] = [ca[1], cb[1]];
      const mx = (x1 + x2) / 2;
      if (Math.abs(y2 - y1) < 2) return `<path d="M${f(x1)},${f(y1)} H${f(x2)}" fill="none" stroke="${C.ink}" stroke-width="3.5"${dash} marker-end="url(#a)"/>`;
      const s = Math.sign(y2 - y1);
      return `<path d="M${f(x1)},${f(y1)} H${f(mx - 20 * dir)} Q${f(mx)},${f(y1)} ${f(mx)},${f(y1 + s * 20)} V${f(y2 - s * 20)} Q${f(mx)},${f(y2)} ${f(mx + 20 * dir)},${f(y2)} H${f(x2)}" fill="none" stroke="${C.ink}" stroke-width="3.5"${dash} marker-end="url(#a)"/>`;
    }
    const s = Math.sign(cb[1] - ca[1]);
    const y1 = s > 0 ? a.box.y + a.box.h : a.box.y;
    const y2 = s > 0 ? b.box.y - 10 : b.box.y + b.box.h + 10;
    return `<path d="M${f(ca[0])},${f(y1)} C${f(ca[0])},${f((y1 + y2) / 2)} ${f(cb[0])},${f((y1 + y2) / 2)} ${f(cb[0])},${f(y2)}" fill="none" stroke="${C.ink}" stroke-width="3.5"${dash} marker-end="url(#a)"/>`;
  },

  frame(c, r) {
    c.cv.add(`<rect x="${f(r.x)}" y="${f(r.y)}" width="${f(r.w)}" height="${f(r.h)}" rx="28" fill="none" stroke="${C.line}" stroke-width="2.5" stroke-dasharray="10 9"/>`);
  },

  glyph(c, g, [x, y], size) {
    const r = size / 2;
    const k = r / 30;
    const disc = (fill: string, stroke = "") => `<circle cx="${f(x)}" cy="${f(y + 6 * k)}" r="${f(r)}" fill="${C.grid}"/><circle cx="${f(x)}" cy="${f(y)}" r="${f(r)}" fill="${fill}"${stroke}/>`;
    if (g === "check") c.cv.add(disc(C.teal) + `<path d="M${f(x - 13 * k)},${f(y + 1 * k)} L${f(x - 3 * k)},${f(y + 11 * k)} L${f(x + 15 * k)},${f(y - 10 * k)}" fill="none" stroke="${C.white}" stroke-width="${f(5 * k)}" stroke-linecap="round" stroke-linejoin="round"/>`);
    else if (g === "cross") c.cv.add(disc(C.red) + `<path d="M${f(x - 10 * k)},${f(y - 10 * k)} L${f(x + 10 * k)},${f(y + 10 * k)} M${f(x + 10 * k)},${f(y - 10 * k)} L${f(x - 10 * k)},${f(y + 10 * k)}" stroke="${C.white}" stroke-width="${f(5 * k)}" stroke-linecap="round"/>`);
    else if (g === "clock") c.cv.add(disc(C.white, ` stroke="${C.ink}" stroke-width="2.5"`) + icon("clock", x - r * 0.62, y - r * 0.62, r * 1.24, C.blue, 2));
    else {
      const q = size / 100;
      const p: Pt[] = [[0, 0], [0, 74], [18, 58], [32, 90], [46, 84], [32, 53], [56, 53]].map(([px, py]) => [x - 20 * q + px * q, y - 45 * q + py * q]);
      c.cv.add(`<polygon points="${pts(p)}" fill="${C.tint}" stroke="${C.blue}" stroke-width="3.5" stroke-linejoin="round"/>`);
    }
    return { x: x - r, y: y - r, w: size, h: size + 6 * k };
  },

  panel(c, r, tone, title) {
    c.cv.add(`<rect x="${f(r.x)}" y="${f(r.y + 10)}" width="${f(r.w)}" height="${f(r.h)}" rx="22" fill="${C.grid}"/>`);
    c.cv.add(`<rect x="${f(r.x)}" y="${f(r.y)}" width="${f(r.w)}" height="${f(r.h)}" rx="22" fill="${C.white}" stroke="${C.ink}" stroke-width="2.5"/>`);
    let top = r.y + 24;
    if (title) {
      const col = tone === "bad" ? C.red : tone === "good" ? C.teal : C.blue;
      c.cv.add(`<circle cx="${f(r.x + 36)}" cy="${f(r.y + 34)}" r="7" fill="${col}"/>`);
      c.cv.text({ text: title.toLocaleUpperCase("pt-BR"), font: "sans", size: 24, x: r.x + 52, y: r.y + 20, tracking: 0.06, color: col, role: "heading" });
      top = r.y + 62;
    }
    return { x: r.x + 30, y: top, w: r.w - 60, h: r.y + r.h - top - 22 };
  },

  bar(c, x, y, w, h) {
    c.cv.add(`<rect x="${f(x)}" y="${f(y)}" width="${f(w)}" height="${f(h)}" rx="${f(h / 2)}" fill="${C.grid}"/>`);
  },

  mark(c, r) {
    c.cv.add(`<rect x="${f(r.x)}" y="${f(r.y)}" width="${f(r.w)}" height="${f(r.h)}" rx="10" fill="${C.blue}" opacity=".12"/>`);
  },

  termSize(t, maxWidth) {
    const chip = measure("mono", t.term, 26) + 28;
    const label = textBlock("sansMedium", t.label, 26, 22, maxWidth, 2, 1.25);
    return { w: Math.max(chip, label.w), h: 46 + 10 + label.h };
  },

  term(c, t, box, anchor) {
    const cw = measure("mono", t.term, 26) + 28;
    const chip = { x: box.x, y: box.y, w: cw, h: 46 };
    c.cv.add(`<rect x="${f(chip.x)}" y="${f(chip.y)}" width="${f(cw)}" height="46" rx="10" fill="${C.tint}"/>`);
    c.cv.text({ text: t.term, font: "mono", size: 26, x: chip.x + 14, y: chip.y + 7, color: C.blue, role: "chip" });
    c.cv.text({ text: t.label, font: "sansMedium", size: 26, floor: 22, x: box.x, y: box.y + 56, maxWidth: box.w, maxLines: 2, lineHeight: 1.25, color: C.sub, role: "note", halo: C.bg });
    return `<polyline points="${pts(leader(anchor, chip))}" fill="none" stroke="${C.blue}" stroke-width="3"/><circle cx="${f(anchor[0])}" cy="${f(anchor[1])}" r="6" fill="${C.blue}"/>`;
  },

  bubble(c, r) {
    const tail = `M${f(r.x + r.w * 0.3)},${f(r.y + r.h - 1)} L${f(r.x + r.w * 0.24)},${f(r.y + r.h + 64)} L${f(r.x + r.w * 0.44)},${f(r.y + r.h - 1)}`;
    c.cv.add(`<rect x="${f(r.x)}" y="${f(r.y + 10)}" width="${f(r.w)}" height="${f(r.h)}" rx="28" fill="${C.grid}"/>`);
    c.cv.add(`<path d="${tail}" fill="${C.white}" stroke="${C.ink}" stroke-width="2.5" stroke-linejoin="round"/>`);
    c.cv.add(`<rect x="${f(r.x)}" y="${f(r.y)}" width="${f(r.w)}" height="${f(r.h)}" rx="28" fill="${C.white}" stroke="${C.ink}" stroke-width="2.5"/>`);
    c.cv.add(`<path d="${tail.replace(/M[^L]+/, (m) => m.replace(/,([\d.]+)$/, (_, y) => `,${f(Number(y) - 4)}`))}" fill="${C.white}"/>`);
    const [x, y] = [r.x + r.w / 2, r.y + r.h / 2];
    const s = r.h * 0.5;
    c.cv.add(`<rect x="${f(x - s / 2)}" y="${f(y - s / 2)}" width="${f(s)}" height="${f(s)}" rx="${f(s * 0.22)}" fill="${C.blue}" opacity=".1"/>`);
    const k = s / 100;
    c.cv.add(
      `<path d="M${f(x - 22 * k)},${f(y - 18 * k)} C${f(x - 22 * k)},${f(y - 44 * k)} ${f(x + 24 * k)},${f(y - 46 * k)} ${f(x + 24 * k)},${f(y - 20 * k)} C${f(x + 24 * k)},${f(y - 2 * k)} ${f(x)},${f(y)} ${f(x)},${f(y + 16 * k)}" fill="none" stroke="${C.blue}" stroke-width="${f(10 * k)}" stroke-linecap="round"/><circle cx="${f(x)}" cy="${f(y + 34 * k)}" r="${f(7 * k)}" fill="${C.blue}"/>`,
    );
  },
};
