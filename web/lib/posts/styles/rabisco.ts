/**
 * "rabisco": a notebook zine, off-white ruled paper, wobbly ink and two marker colours, with handwritten notes.
 * Ported from web/scripts/style-study/sketch.mjs; the notes use Caveat (OFL) instead of a slanted Inter.
 */
import { captionBox, highlightWords } from "./common";
import { block as textBlock } from "./scenes";
import { center, edgePoint, f, icon, markerBand, sketchArrow, sketchCircle, sketchRect, wobble, type Pt, type Rect } from "./kit";
import { fitInto } from "./sistema";
import type { Ctx, NodeState, Placed, Style } from "./style";
import { measure } from "./text";

export const C = { paper: "#fbf8f1", ink: "#22201c", rule: "#dfe6ee", orange: "#ff7a3d", blue: "#8ec5ff", red: "#ff8f80", grey: "#8b857a" };
const FILL: Record<NodeState, string | null> = { idle: null, run: C.orange, done: C.blue, bad: C.red };

const stroke = (d: string, w = 4, c = C.ink, extra = "") => `<path d="${d}" fill="none" stroke="${c}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round"${extra}/>`;

/** The arrow from `a` to `b`, leaving and arriving at the boxes' edges. */
function link(a: Rect, b: Rect, seed: number, bend: number): string {
  const p = edgePoint(a, center(b), 12);
  const q = edgePoint(b, center(a), 14);
  return sketchArrow(p[0], p[1], q[0], q[1], bend, seed, 1.3, 22);
}

export const rabisco: Style = {
  id: "rabisco",
  paletteVersion: "rabisco-1",
  palette: [C.paper, C.ink, C.rule, C.orange, C.blue, C.red, C.grey, "#ffffff"],
  prompt:
    "Hand-drawn notebook doodle on off-white ruled paper: wobbly black ink lines, boxes and arrows, filled with two " +
    "marker colours, orange #ff7a3d and light blue #8ec5ff, slightly offset like a quick sketch. Scene: {scene}. No " +
    "text, no letters, no numbers, no logos, no people.",
  dark: () => false,
  fg: () => C.ink,
  ink: () => C.ink,

  background(c) {
    let lines = "";
    for (let y = 30; y < 1350; y += 54) lines += `<rect x="0" y="${y}" width="1080" height="2" fill="${C.rule}"/>`;
    c.cv.add(`<rect width="1080" height="1350" fill="${C.paper}"/>${lines}`);
  },

  chrome(c) {
    const tw = measure("sans", c.topic, 32);
    c.cv.add(stroke(sketchRect(60, 60, tw + 72, 68, c.seed % 13, 1.4), 4));
    c.cv.text({ text: c.topic, font: "sans", size: 32, x: 96, y: 74, color: C.ink, role: "chrome" });
    const counter = `${c.index + 1}/${c.total}`;
    const cw = measure("mono", counter, 36);
    c.cv.add(stroke(sketchCircle(968, 94, Math.max(62, cw / 2 + 22), 46, (c.seed % 17) + 4, 2.2), 4));
    c.cv.text({ text: counter, font: "mono", size: 36, x: 966, y: 72, align: "center", color: C.ink, role: "chrome" });
    return 140;
  },

  caption(c, at) {
    const cover = at.bottom !== undefined;
    const spec = cover ? { size: 96, floor: 54, lines: 5, lh: 1.04, tr: -0.02 } : { size: 64, floor: 42, lines: 3, lh: 1.1, tr: -0.015 };
    const { y } = captionBox("serif", c.slide.caption, spec.size, spec.floor, 946, spec.lines, spec.lh, spec.tr, at);
    return c.cv.text({
      text: c.slide.caption,
      font: "serif",
      size: spec.size,
      floor: spec.floor,
      x: 64,
      y,
      maxWidth: 946,
      maxLines: spec.lines,
      lineHeight: spec.lh,
      tracking: spec.tr,
      color: C.ink,
      role: cover ? "title" : "caption",
      highlight: { words: highlightWords(c.slide, c.tip), marker: { color: C.orange, kind: cover ? "under" : "hi", seed: c.seed % 71, opacity: 0.85 } },
    });
  },

  hint(c) {
    const t = c.cv.text({ text: "Deslize para ver a história", font: "sans", size: 34, x: 64, y: 1232, color: C.ink, role: "chrome" });
    const x = t.box.x + t.box.w + 18;
    c.cv.add(stroke(sketchArrow(x, 1254, x + 100, 1248, 0.15, 12, 1.5, 20), 4.5, C.orange));
    return { x: 64, y: 1226, w: t.box.w + 130, h: 56 };
  },

  cover(c, r) {
    let s = "";
    for (let i = 0; i < 5; i++) s += stroke(wobble([[60, 330 + i * 34], [1020, 330 + i * 34]], 40 + i, 1.6, 60), 2.5, C.grey);
    const notes: Pt[] = [[150, 345], [330, 300], [330, 430], [520, 365], [700, 300], [700, 430], [880, 365]];
    const palette = [C.blue, C.orange, null, C.blue, null, C.orange, C.blue];
    const shift = c.seed % 3;
    notes.forEach(([x, y], i) => {
      const fill = palette[(i + shift) % palette.length];
      if (fill) s += `<path d="${sketchRect(x - 44, y - 30, 88, 60, 60 + i, 1.2)}" fill="${fill}" opacity=".9"/>`;
      s += stroke(sketchRect(x - 44, y - 30, 88, 60, 70 + i, 1.4), 4);
      s += stroke(wobble([[x + 44, y], [x + 44, y - 130 + (i % 2) * 20]], 90 + i, 1, 30), 4);
    });
    const edges = [[0, 1], [0, 2], [1, 3], [2, 3], [3, 4], [3, 5], [4, 6], [5, 6]];
    for (const [a, b] of edges) {
      const [x1, y1] = notes[a];
      const [x2, y2] = notes[b];
      s += stroke(sketchArrow(x1 + 50, y1 + (y2 - y1) * 0.15, x2 - 54, y2 - (y2 - y1) * 0.15, 0.08, 100 + a * 9 + b, 1, 16), 3.5);
    }
    const box = { x: 50, y: 160, w: 980, h: 320 };
    const to = fitInto(c, s, box, r);
    const a = to([box.x, box.y]);
    const b = to([box.x + box.w, box.y + box.h]);
    return { key: { x: a[0], y: a[1], w: b[0] - a[0], h: b[1] - a[1] }, anchors: [to([700, 462]), to([330, 462])] };
  },

  stage() {},

  node(c, n): Placed {
    const k = n.size / 104;
    const lsize = Math.round(34 * Math.max(k, 0.8));
    const lw = n.label ? measure("mono", n.label, lsize) : 0;
    const w = Math.min(Math.max(n.maxW, 120 * k), Math.max(150 * k, lw + 60 * k));
    const h = 112 * k;
    const box = { x: n.c[0] - w / 2, y: n.c[1] - h / 2, w, h };
    const seed = Math.round(n.c[0] + n.c[1]) + c.seed;
    const fill = FILL[n.state];
    if (fill) c.cv.add(`<path d="${sketchRect(box.x + 8, box.y + 8, w, h, seed, 1)}" fill="${fill}" opacity=".9"/>`);
    c.cv.add(stroke(sketchRect(box.x, box.y, w, h, seed + 1, 1.6), 4.5));
    if (n.label) c.cv.text({ text: n.label, font: "mono", size: lsize, floor: 22, x: n.c[0], y: n.c[1] - lsize * 0.62, maxWidth: w - 30 * k, align: "center", color: C.ink, role: "node" });
    else c.cv.add(icon(n.icon, n.c[0] - 26 * k, n.c[1] - 26 * k, 52 * k, C.ink, 2.6));
    if (n.n) {
      const [bx, by] = [box.x - 4, box.y - 2];
      c.cv.add(`<circle cx="${f(bx)}" cy="${f(by)}" r="26" fill="${C.paper}"/>` + stroke(sketchCircle(bx, by, 26, 26, seed + 2, 1.2), 4));
      c.cv.text({ text: n.n, font: "sans", size: 32, x: bx, y: by - 20, align: "center", color: C.ink, role: "badge" });
    }
    return { ...n, box, anchor: [box.x + w * 0.5, box.y + h] };
  },

  edge(c, a, b, tone) {
    const seed = Math.round(a.c[0] + b.c[1]) + c.seed;
    if (tone === "back") {
      const p: Pt = [a.box.x + a.box.w * 0.3, a.box.y - 16];
      const q: Pt = [b.box.x + b.box.w * 0.7, b.box.y - 16];
      return stroke(sketchArrow(p[0], p[1], q[0], q[1], 0.4, seed, 1.6, 22), 4, C.ink, ` stroke-dasharray="2 12"`);
    }
    const bend = b.c[1] > a.c[1] ? -0.12 : b.c[1] < a.c[1] ? 0.12 : 0.04;
    return stroke(link(a.box, b.box, seed, bend), 4.5, C.ink, tone === "dashed" ? ` stroke-dasharray="3 12"` : "");
  },

  frame(c, r) {
    c.cv.add(stroke(sketchCircle(r.x + r.w / 2, r.y + r.h / 2, r.w / 2, r.h / 2, (c.seed % 23) + 77, 5, 1.06), 3.5, C.ink, ` stroke-dasharray="2 12"`));
  },

  glyph(c, g, [x, y], size) {
    const r = size / 2;
    const seed = Math.round(x * 3 + y) + c.seed;
    if (g === "check") c.cv.add(`<circle cx="${f(x + 5)}" cy="${f(y + 5)}" r="${f(r)}" fill="${C.blue}"/>` + stroke(sketchCircle(x, y, r, r, seed, 1.4), 4) + stroke(`M${f(x - r * 0.45)},${f(y)} L${f(x - r * 0.1)},${f(y + r * 0.38)} L${f(x + r * 0.5)},${f(y - r * 0.4)}`, 5));
    else if (g === "cross") c.cv.add(`<circle cx="${f(x + 5)}" cy="${f(y + 5)}" r="${f(r)}" fill="${C.red}"/>` + stroke(sketchCircle(x, y, r, r, seed, 1.4), 4) + stroke(`M${f(x - r * 0.4)},${f(y - r * 0.4)} L${f(x + r * 0.4)},${f(y + r * 0.4)} M${f(x + r * 0.4)},${f(y - r * 0.4)} L${f(x - r * 0.4)},${f(y + r * 0.4)}`, 5));
    else if (g === "clock") c.cv.add(`<circle cx="${f(x + 6)}" cy="${f(y + 6)}" r="${f(r)}" fill="${C.orange}" opacity=".8"/><circle cx="${f(x)}" cy="${f(y)}" r="${f(r)}" fill="${C.paper}"/>` + stroke(sketchCircle(x, y, r, r, seed, 2), 4.5) + stroke(`M${f(x)},${f(y - r * 0.55)} L${f(x)},${f(y)} L${f(x + r * 0.4)},${f(y + r * 0.25)}`, 5));
    else {
      const q = size / 100;
      const p: Pt[] = [[0, 0], [0, 74], [18, 58], [32, 90], [46, 84], [32, 53], [56, 53], [0, 0]].map(([px, py]) => [x - 20 * q + px * q, y - 45 * q + py * q]);
      c.cv.add(`<path d="${wobble(p, seed, 1.2, 20)}Z" fill="${C.paper}"/>` + stroke(wobble(p, seed, 1.2, 20), 4));
    }
    return { x: x - r, y: y - r, w: size + 6, h: size + 6 };
  },

  panel(c, r, tone, title) {
    const seed = Math.round(r.x + r.y) + c.seed;
    c.cv.add(`<path d="${sketchRect(r.x + 8, r.y + 8, r.w, r.h, seed, 1)}" fill="${tone === "bad" ? C.red : tone === "good" ? C.blue : "#efe9dc"}" opacity=".7"/>`);
    c.cv.add(`<rect x="${f(r.x)}" y="${f(r.y)}" width="${f(r.w)}" height="${f(r.h)}" fill="${C.paper}"/>` + stroke(sketchRect(r.x, r.y, r.w, r.h, seed + 1, 1.6), 4));
    let top = r.y + 24;
    if (title) {
      const w = measure("sans", title, 28);
      c.cv.add(`<path d="${markerBand(r.x + 26, r.x + 26 + w, r.y + 34, 34, seed)}" fill="${tone === "bad" ? C.red : C.blue}"/>`);
      c.cv.text({ text: title, font: "sans", size: 28, x: r.x + 26, y: r.y + 16, color: C.ink, role: "heading" });
      top = r.y + 64;
    }
    return { x: r.x + 28, y: top, w: r.w - 56, h: r.y + r.h - top - 22 };
  },

  bar(c, x, y, w, h) {
    c.cv.add(stroke(wobble([[x, y + h / 2], [x + w, y + h / 2]], Math.round(x + y), 1.2, 50), Math.max(3, h * 0.35), C.grey, ` opacity=".7"`));
  },

  mark(c, r) {
    c.cv.add(`<path d="${markerBand(r.x + 6, r.x + r.w - 8, r.y + r.h / 2, r.h * 0.86, Math.round(r.x + r.y))}" fill="${C.orange}" opacity=".45"/>`);
  },

  termSize(t, maxWidth) {
    const note = textBlock("hand", t.label, 40, 30, maxWidth, 2, 1.05);
    return { w: Math.max(note.w, measure("mono", t.term, 30)), h: note.h + 6 + 38 };
  },

  term(c, t, box, anchor) {
    const note = c.cv.text({ text: t.label, font: "hand", size: 40, floor: 30, x: box.x, y: box.y, maxWidth: box.w, maxLines: 2, lineHeight: 1.05, color: C.ink, role: "note", halo: C.paper });
    const term = c.cv.text({ text: t.term, font: "mono", size: 30, x: box.x, y: note.box.y + note.box.h + 6, color: C.ink, role: "chip", halo: C.paper });
    c.cv.add(`<path d="${markerBand(term.box.x, term.box.x + term.box.w, term.box.y + term.box.h * 0.62, 18, Math.round(box.x))}" fill="${C.blue}" opacity=".8"/>`);
    const from = edgePoint(box, anchor, 8);
    const to = edgePoint({ x: anchor[0] - 6, y: anchor[1] - 6, w: 12, h: 12 }, from, 4);
    return stroke(sketchArrow(from[0], from[1], to[0], to[1], from[0] < to[0] ? 0.2 : -0.2, Math.round(box.x + box.y), 1.4, 20), 4);
  },

  bubble(c, r) {
    const seed = c.seed % 101;
    const tail: Pt[] = [[r.x + r.w * 0.3, r.y + r.h - 6], [r.x + r.w * 0.22, r.y + r.h + 70], [r.x + r.w * 0.46, r.y + r.h - 6]];
    c.cv.add(`<path d="${sketchRect(r.x + 10, r.y + 10, r.w, r.h, seed, 1)}" fill="${C.blue}" opacity=".7"/>`);
    c.cv.add(`<rect x="${f(r.x)}" y="${f(r.y)}" width="${f(r.w)}" height="${f(r.h)}" fill="${C.paper}"/>` + stroke(sketchRect(r.x, r.y, r.w, r.h, seed + 1, 1.8), 4.5));
    c.cv.add(`<path d="M${f(tail[0][0])},${f(tail[0][1])} L${f(tail[1][0])},${f(tail[1][1])} L${f(tail[2][0])},${f(tail[2][1])}" fill="${C.paper}"/>` + stroke(wobble(tail, seed + 2, 1.2, 30), 4.5));
    const [x, y] = [r.x + r.w / 2, r.y + r.h / 2];
    const k = (r.h * 0.62) / 100;
    c.cv.add(`<path d="${markerBand(x - 50 * k, x + 50 * k, y + 2 * k, 46 * k, seed)}" fill="${C.orange}" opacity=".8"/>`);
    c.cv.add(stroke(wobble([[x - 26 * k, y - 30 * k], [x - 18 * k, y - 52 * k], [x + 10 * k, y - 58 * k], [x + 28 * k, y - 36 * k], [x + 18 * k, y - 12 * k], [x, y - 2 * k], [x, y + 18 * k]], seed + 3, 1.4, 20), 13 * k));
    c.cv.add(`<circle cx="${f(x)}" cy="${f(y + 42 * k)}" r="${f(9 * k)}" fill="${C.ink}"/>`);
  },
};
