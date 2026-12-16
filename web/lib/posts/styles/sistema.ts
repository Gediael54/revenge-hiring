/**
 * "sistema": the Revenge Hiring site identity (forest green and cream, hard shadows) with isometric data blocks,
 * diagram precision and ink annotations. Ported from web/scripts/style-study/sistema.mjs.
 */
import { block as textBlock } from "./scenes";
import { f, iso, isoBox, leader, markerBand, pts, sketchArrow, wobble, type Faces, type Projection, type Pt, type Rect } from "./kit";
import { measure } from "./text";
import type { Ctx, Glyph, NodeSpec, NodeState, Placed, Style } from "./style";
import { highlightWords, captionBox } from "./common";

export const K = {
  forest: "#163b2b",
  leaf: "#1f5e3b",
  deep: "#0e271c",
  paper: "#f2f0e4",
  panel: "#fbfaf3",
  ink: "#1b2a1e",
  sun: "#e9c46a",
  rust: "#b4472f",
  soft: "#4f6152",
};

const STATE: Record<NodeState, Faces> = {
  idle: { top: K.panel, left: "#dcd8c3", right: "#bfba9f" },
  run: { top: K.sun, left: "#d0a645", right: "#ad8630" },
  done: { top: "#4f9a6c", left: K.leaf, right: "#174a30" },
  bad: { top: "#d9765f", left: K.rust, right: "#8e3523" },
};

/** A paper data block with table rows on its front face; the state colours it. */
function dataBlock(P: Projection, x: number, y: number, z: number, s: number, col: Faces, line = K.ink, sw = 3): string {
  let g = isoBox(P, x, y, z, s, s, s, col, `stroke="${line}" stroke-width="${sw}" stroke-linejoin="round"`);
  for (let i = 1; i <= 3; i++) {
    const zz = z + s - i * (s / 4.2);
    const a = P(x + s * 0.18, y + s, zz);
    const b = P(x + s * 0.82, y + s, zz);
    g += `<line x1="${f(a[0])}" y1="${f(a[1])}" x2="${f(b[0])}" y2="${f(b[1])}" stroke="${line}" stroke-opacity=".45" stroke-width="${sw}" stroke-linecap="round"/>`;
  }
  return g;
}

function baton(hand: Pt, tip: Pt): string {
  const g = [hand[0] + (tip[0] - hand[0]) * 0.2, hand[1] + (tip[1] - hand[1]) * 0.2];
  const ln = (a: number[], b: number[], c: string, w: number) => `<line x1="${a[0]}" y1="${a[1]}" x2="${f(b[0])}" y2="${f(b[1])}" stroke="${c}" stroke-width="${w}" stroke-linecap="round"/>`;
  return ln(hand, tip, K.ink, 15) + ln(hand, tip, K.panel, 8) + ln(hand, g, K.ink, 30) + ln(hand, g, K.sun, 22) + `<circle cx="${hand[0]}" cy="${hand[1]}" r="15" fill="${K.sun}" stroke="${K.ink}" stroke-width="3.5"/>`;
}

/** The study's cover art on its own 1080-wide board: tiers of blocks, a baton, motion arcs. */
function coverArt(dark: boolean): { svg: string; box: Rect; tip: Pt; runs: Pt[] } {
  const P = iso(598, 262);
  const slab: Faces = dark ? { top: "#2b6b47", left: "#1f5e3b", right: "#184c31" } : { top: "#e4e0cc", left: "#cfcab0", right: "#b8b295" };
  const sst = `stroke="${K.ink}" stroke-width="3.5" stroke-linejoin="round"`;
  const s = 74;
  const gap = 40;
  const depth = 116;
  const tiers: { y: number; h: number; states: NodeState[] }[] = [
    { y: 0, h: 110, states: ["idle", "done", "idle", "idle"] },
    { y: depth, h: 66, states: ["done", "run", "idle", "done"] },
    { y: 2 * depth, h: 22, states: ["idle", "idle", "run", "idle"] },
  ];
  const len = 4 * s + 5 * gap;
  const runs: Pt[] = [];
  let art = "";
  for (const t of tiers) {
    art += isoBox(P, 0, t.y, 0, len, depth, t.h, slab, sst);
    t.states.forEach((st, i) => {
      const bx = gap + i * (s + gap);
      const by = t.y + (depth - s) / 2;
      art += dataBlock(P, bx, by, t.h, s, STATE[st]);
      if (st === "run") runs.push(P(bx + s / 2, by + s / 2, t.h + s));
    });
  }
  const hand: Pt = [128, 735];
  const tip: Pt = [350, 478];
  for (const r of runs) art += `<line x1="${tip[0]}" y1="${tip[1]}" x2="${f(r[0])}" y2="${f(r[1] - 6)}" stroke="${dark ? K.sun : K.ink}" stroke-width="4" stroke-dasharray="1 12" stroke-linecap="round"/>`;
  for (const r of runs) art += `<circle cx="${f(r[0])}" cy="${f(r[1] - 6)}" r="7" fill="${K.sun}" stroke="${K.ink}" stroke-width="3"/>`;
  art += baton(hand, tip);
  const ink = dark ? K.sun : K.ink;
  const arc = (r0: number, seed: number) => {
    const a0 = Math.atan2(tip[1] - hand[1], tip[0] - hand[0]);
    const p: Pt[] = [];
    for (let i = 0; i <= 6; i++) {
      const a = a0 - 0.62 + i * 0.08;
      p.push([hand[0] + Math.cos(a) * r0, hand[1] + Math.sin(a) * r0]);
    }
    return wobble(p, seed, 1.4, 26);
  };
  art += `<path d="${arc(250, 11)}" fill="none" stroke="${ink}" stroke-width="5" stroke-linecap="round"/>`;
  art += `<path d="${arc(300, 12)}" fill="none" stroke="${ink}" stroke-width="5" stroke-linecap="round" stroke-dasharray="40 14"/>`;
  return { svg: art, box: { x: 112, y: 100, w: 920, h: 650 }, tip, runs };
}

/** Puts a drawing made on its own board into `r`, centred and scaled to fit; returns how points move. */
export function fitInto(c: Ctx, svg: string, box: Rect, r: Rect, max = 1): (p: Pt) => Pt {
  const k = Math.min(max, r.w / box.w, r.h / box.h);
  const tx = r.x + (r.w - box.w * k) / 2 - box.x * k;
  const ty = r.y + (r.h - box.h * k) / 2 - box.y * k;
  c.cv.add(`<g transform="translate(${f(tx)} ${f(ty)}) scale(${f(k * 1000) / 1000})">${svg}</g>`);
  return ([x, y]) => [tx + x * k, ty + y * k];
}

const ln = (a: Pt, b: Pt, color: string, w: number, extra = "") =>
  `<line x1="${f(a[0])}" y1="${f(a[1])}" x2="${f(b[0])}" y2="${f(b[1])}" stroke="${color}" stroke-width="${w}" stroke-linecap="round"${extra}/>`;

/** A straight arrow with a filled head, from box to box. */
export function arrow(a: Rect, b: Rect, color: string, w: number, head: number, extra = ""): string {
  const ca: Pt = [a.x + a.w / 2, a.y + a.h / 2];
  const cb: Pt = [b.x + b.w / 2, b.y + b.h / 2];
  const dx = cb[0] - ca[0];
  const dy = cb[1] - ca[1];
  const L = Math.hypot(dx, dy) || 1;
  const ux = dx / L;
  const uy = dy / L;
  // leave each box along the line, with a small gap
  const out = (r: Rect, sgn: number): Pt => {
    const t = Math.min(r.w / 2 / Math.max(Math.abs(ux), 1e-6), r.h / 2 / Math.max(Math.abs(uy), 1e-6));
    const [cx, cy] = [r.x + r.w / 2, r.y + r.h / 2];
    return [cx + sgn * ux * (t + 10), cy + sgn * uy * (t + 10)];
  };
  const p = out(a, 1);
  const h = out(b, -1);
  const l: Pt = [h[0] - ux * head - uy * head * 0.55, h[1] - uy * head + ux * head * 0.55];
  const r: Pt = [h[0] - ux * head + uy * head * 0.55, h[1] - uy * head - ux * head * 0.55];
  return ln(p, [h[0] - ux * head * 0.5, h[1] - uy * head * 0.5], color, w, extra) + `<polygon points="${pts([h, l, r])}" fill="${color}" stroke="${color}" stroke-width="3" stroke-linejoin="round"/>`;
}

export const sistema: Style = {
  id: "sistema",
  paletteVersion: "sistema-1",
  palette: [K.forest, K.leaf, K.deep, K.paper, K.panel, K.ink, K.sun, K.rust, "#4f9a6c", "#dcd8c3", "#bfba9f", "#d0a645"],
  prompt:
    "Isometric illustration of clean paper-white data blocks with thin dark outlines on stepped green platforms, " +
    "flat colours only: forest green #163b2b, leaf green #1f5e3b, cream #f2f0e4, sun yellow #e9c46a, ink #1b2a1e. " +
    "Hard offset shadows, no gradients. Scene: {scene}. No text, no letters, no numbers, no logos, no people.",
  dark: (kind) => kind === "cover" || kind === "question",
  fg: (c) => (c.dark ? K.paper : K.ink),
  ink: () => K.ink,

  background(c) {
    c.cv.add(`<rect width="1080" height="1350" fill="${c.dark ? K.forest : K.paper}"/>`);
  },

  chrome(c) {
    const shadow = c.dark ? K.deep : K.ink;
    const tw = measure("sans", c.topic, 30);
    const chip = { x: 64, y: 64, w: tw + 24 + 14 + 12 + 24, h: 64 };
    c.cv.add(`<rect x="${chip.x + 5}" y="${chip.y + 5}" width="${f(chip.w)}" height="64" rx="6" fill="${shadow}"/>`);
    c.cv.add(`<rect x="${chip.x}" y="${chip.y}" width="${f(chip.w)}" height="64" rx="6" fill="${K.panel}" stroke="${K.ink}" stroke-width="3"/>`);
    c.cv.add(`<circle cx="${chip.x + 31}" cy="${chip.y + 32}" r="7" fill="${K.leaf}"/>`);
    c.cv.text({ text: c.topic, font: "sans", size: 30, x: chip.x + 50, y: chip.y + 14, color: K.ink, role: "chrome" });
    const n = String(c.index + 1);
    const rest = `/${c.total}`;
    const w = measure("sans", n, 34) + 3 + measure("sansMedium", rest, 30) + 48;
    const x = 1080 - 70 - w;
    c.cv.add(`<rect x="${f(x + 5)}" y="69" width="${f(w)}" height="64" rx="6" fill="${shadow}"/>`);
    c.cv.add(`<rect x="${f(x)}" y="64" width="${f(w)}" height="64" rx="6" fill="${K.sun}" stroke="${K.ink}" stroke-width="3"/>`);
    const a = c.cv.text({ text: n, font: "sans", size: 34, x: x + 24, y: 75, color: K.ink, role: "chrome" });
    c.cv.text({ text: rest, font: "sansMedium", size: 30, x: a.box.x + a.box.w + 3, y: 78, color: K.soft, role: "chrome" });
    return 128;
  },

  caption(c, at) {
    const cover = at.bottom !== undefined;
    const spec = cover ? { size: 100, floor: 56, lines: 5, lh: 1.02, tr: -0.025 } : { size: 66, floor: 44, lines: 3, lh: 1.1, tr: -0.02 };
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
      color: c.dark ? K.paper : K.ink,
      role: cover ? "title" : "caption",
      highlight: { words: highlightWords(c.slide, c.tip), marker: { color: K.sun, kind: c.dark ? "under" : "hi", seed: c.seed % 97 } },
    });
  },

  hint(c) {
    const t = c.cv.text({ text: "Deslize para ver a história", font: "sans", size: 32, x: 64, y: 1238, color: c.dark ? K.paper : K.ink, role: "chrome" });
    const x = t.box.x + t.box.w + 18;
    c.cv.add(`<path d="${sketchArrow(x, 1256, x + 86, 1252, 0.12, 9, 1.2, 18)}" fill="none" stroke="${c.dark ? K.sun : K.ink}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>`);
    return { x: 64, y: 1230, w: t.box.w + 120, h: 56 };
  },

  cover(c, r) {
    const art = coverArt(c.dark);
    const to = fitInto(c, art.svg, art.box, r);
    const a = to([art.box.x, art.box.y]);
    const b = to([art.box.x + art.box.w, art.box.y + art.box.h]);
    const key = { x: a[0], y: a[1], w: b[0] - a[0], h: b[1] - a[1] };
    return { key, anchors: [to(art.tip), ...art.runs.map(to)] };
  },

  stage() {},

  node(c, n: NodeSpec): Placed {
    const s = n.size;
    const k = s / 104;
    const [cx, cy] = n.c;
    const P = iso(cx, cy);
    c.cv.add(`<ellipse cx="${f(cx + 14 * k)}" cy="${f(cy + s / 2 + 10 * k)}" rx="${f(s * 0.95)}" ry="${f(s * 0.32)}" fill="${K.ink}" opacity=".12"/>`);
    c.cv.add(dataBlock(P, -s / 2, -s / 2, -s / 2, s, STATE[n.state], K.ink, Math.max(2, 3 * k)));
    const box = { x: cx - s * 0.866, y: cy - s, w: s * 1.732, h: s * 2 };
    if (n.n) {
      const bx = cx - s * 0.866 - 4;
      const by = cy - s + 4;
      const r = 27 * Math.max(k, 0.8);
      c.cv.add(`<circle cx="${f(bx + 4)}" cy="${f(by + 4)}" r="${f(r)}" fill="${K.ink}"/><circle cx="${f(bx)}" cy="${f(by)}" r="${f(r)}" fill="${n.state === "idle" ? K.panel : K.sun}" stroke="${K.ink}" stroke-width="3"/>`);
      c.cv.text({ text: n.n, font: "sans", size: Math.round(r * 1.1), x: bx, y: by - r * 0.66, align: "center", color: K.ink, role: "badge" });
    }
    if (n.label) c.cv.text({ text: n.label, font: "mono", size: Math.round(34 * Math.max(k, 0.75)), floor: 22, x: cx, y: cy + s + 8, maxWidth: Math.max(80, n.maxW), align: "center", color: c.dark ? K.paper : K.ink, role: "node", halo: c.dark ? K.forest : K.paper });
    return { ...n, box, anchor: [cx + 0.43 * s, cy + 0.2 * s] };
  },

  edge(c, a, b, tone) {
    const fg = c.dark ? K.paper : K.ink;
    if (tone === "back") {
      const p: Pt = [a.box.x + a.box.w * 0.3, a.box.y - 14];
      const q: Pt = [b.box.x + b.box.w * 0.7, b.box.y - 14];
      return `<path d="${sketchArrow(p[0], p[1], q[0], q[1], 0.35, c.seed % 89, 1.2, 22)}" fill="none" stroke="${fg}" stroke-width="4.5" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="16 10"/>`;
    }
    return arrow(a.box, b.box, fg, 5, 24, tone === "dashed" ? ` stroke-dasharray="14 12"` : "");
  },

  frame(c, r) {
    c.cv.add(`<rect x="${f(r.x)}" y="${f(r.y)}" width="${f(r.w)}" height="${f(r.h)}" rx="18" fill="${c.dark ? "#1a4532" : "#e9e6d6"}" stroke="${c.dark ? K.paper : K.ink}" stroke-opacity=".6" stroke-width="3" stroke-dasharray="16 11"/>`);
  },

  glyph(c, g: Glyph, [x, y], size) {
    const r = size / 2;
    const sh = `<circle cx="${f(x + 4)}" cy="${f(y + 4)}" r="${f(r)}" fill="${K.ink}"/>`;
    const disc = (fill: string) => sh + `<circle cx="${f(x)}" cy="${f(y)}" r="${f(r)}" fill="${fill}" stroke="${K.ink}" stroke-width="3"/>`;
    const k = r / 30;
    if (g === "check") c.cv.add(disc(K.leaf) + `<path d="M${f(x - 13 * k)},${f(y + 1 * k)} L${f(x - 3 * k)},${f(y + 11 * k)} L${f(x + 15 * k)},${f(y - 10 * k)}" fill="none" stroke="${K.panel}" stroke-width="${f(6 * k)}" stroke-linecap="round" stroke-linejoin="round"/>`);
    else if (g === "cross") c.cv.add(disc(K.rust) + `<path d="M${f(x - 11 * k)},${f(y - 11 * k)} L${f(x + 11 * k)},${f(y + 11 * k)} M${f(x + 11 * k)},${f(y - 11 * k)} L${f(x - 11 * k)},${f(y + 11 * k)}" stroke="${K.panel}" stroke-width="${f(6 * k)}" stroke-linecap="round"/>`);
    else if (g === "clock") {
      const ticks = Array.from({ length: 12 }, (_, i) => {
        const a = (i / 12) * Math.PI * 2;
        return ln([x + Math.cos(a) * r * 0.78, y + Math.sin(a) * r * 0.78], [x + Math.cos(a) * r * 0.88, y + Math.sin(a) * r * 0.88], K.ink, Math.max(2, 3 * k));
      }).join("");
      c.cv.add(disc(K.panel) + ticks + ln([x, y], [x, y - r * 0.6], K.ink, 6 * k) + ln([x, y], [x + r * 0.42, y + r * 0.2], K.ink, 6 * k) + `<circle cx="${f(x)}" cy="${f(y)}" r="${f(6 * k)}" fill="${K.sun}" stroke="${K.ink}" stroke-width="2"/>`);
    } else {
      // the pointer of a mouse: work done by hand, click by click
      const q = size / 100;
      const p: Pt[] = [[0, 0], [0, 74], [18, 58], [32, 90], [46, 84], [32, 53], [56, 53]].map(([px, py]) => [x - 20 * q + px * q, y - 45 * q + py * q]);
      c.cv.add(`<polygon points="${pts(p.map(([px, py]) => [px + 4, py + 4]))}" fill="${K.ink}"/><polygon points="${pts(p)}" fill="${K.panel}" stroke="${K.ink}" stroke-width="4" stroke-linejoin="round"/>`);
    }
    return { x: x - r, y: y - r, w: size + 4, h: size + 4 };
  },

  panel(c, r, tone, title) {
    c.cv.add(`<rect x="${f(r.x + 6)}" y="${f(r.y + 6)}" width="${f(r.w)}" height="${f(r.h)}" rx="8" fill="${K.ink}"/>`);
    c.cv.add(`<rect x="${f(r.x)}" y="${f(r.y)}" width="${f(r.w)}" height="${f(r.h)}" rx="8" fill="${K.panel}" stroke="${K.ink}" stroke-width="3"/>`);
    let top = r.y + 22;
    if (title) {
      const fill = tone === "bad" ? K.rust : tone === "good" ? K.leaf : K.ink;
      const w = measure("sans", title, 26) + 36;
      c.cv.add(`<rect x="${f(r.x + 20)}" y="${f(r.y - 18)}" width="${f(w)}" height="44" rx="5" fill="${fill}" stroke="${K.ink}" stroke-width="2.5"/>`);
      c.cv.text({ text: title, font: "sans", size: 26, x: r.x + 38, y: r.y - 14, color: K.panel, role: "heading" });
      top = r.y + 38;
    }
    return { x: r.x + 28, y: top, w: r.w - 56, h: r.y + r.h - top - 22 };
  },

  bar(c, x, y, w, h) {
    c.cv.add(`<rect x="${f(x)}" y="${f(y)}" width="${f(w)}" height="${f(h)}" rx="${f(h / 2)}" fill="${K.ink}" opacity=".16"/>`);
  },

  mark(c, r) {
    c.cv.add(`<path d="${markerBand(r.x + 6, r.x + r.w - 8, r.y + r.h / 2, r.h * 0.9, c.seed % 53)}" fill="${K.sun}" opacity=".75"/>`);
  },

  termSize(t, maxWidth) {
    const chip = measure("mono", t.term, 28) + 28;
    const label = textBlock("sansMedium", t.label, 26, 22, maxWidth, 2, 1.2);
    return { w: Math.max(chip, label.w), h: 46 + 10 + label.h };
  },

  term(c, t, box, anchor) {
    const fg = c.dark ? K.paper : K.ink;
    const cw = measure("mono", t.term, 28) + 28;
    const chip = { x: box.x, y: box.y, w: cw, h: 46 };
    c.cv.add(`<rect x="${f(chip.x + 4)}" y="${f(chip.y + 4)}" width="${f(cw)}" height="46" rx="5" fill="${K.ink}"/>`);
    c.cv.add(`<rect x="${f(chip.x)}" y="${f(chip.y)}" width="${f(cw)}" height="46" rx="5" fill="${K.panel}" stroke="${K.ink}" stroke-width="2.5"/>`);
    c.cv.text({ text: t.term, font: "mono", size: 28, x: chip.x + 14, y: chip.y + 6, color: K.ink, role: "chip" });
    c.cv.text({ text: t.label, font: "sansMedium", size: 26, floor: 22, x: box.x, y: box.y + 56, maxWidth: box.w, maxLines: 2, color: fg, role: "note", skew: 0.2, halo: c.dark ? K.forest : K.paper });
    return `<polyline points="${pts(leader(anchor, chip))}" fill="none" stroke="${fg}" stroke-width="3"/><circle cx="${f(anchor[0])}" cy="${f(anchor[1])}" r="7" fill="${fg}" stroke="${K.ink}" stroke-width="2"/>`;
  },

  bubble(c, r) {
    const tail: Pt[] = [[r.x + r.w * 0.3, r.y + r.h - 4], [r.x + r.w * 0.24, r.y + r.h + 70], [r.x + r.w * 0.44, r.y + r.h - 4]];
    c.cv.add(`<rect x="${f(r.x + 8)}" y="${f(r.y + 8)}" width="${f(r.w)}" height="${f(r.h)}" rx="28" fill="${K.deep}"/>`);
    c.cv.add(`<polygon points="${pts(tail)}" fill="${K.panel}" stroke="${K.ink}" stroke-width="4" stroke-linejoin="round"/>`);
    c.cv.add(`<rect x="${f(r.x)}" y="${f(r.y)}" width="${f(r.w)}" height="${f(r.h)}" rx="28" fill="${K.panel}" stroke="${K.ink}" stroke-width="4"/>`);
    c.cv.add(`<polygon points="${pts(tail.map(([x, y]) => [x, y - 8]))}" fill="${K.panel}"/>`);
    questionMark(c, [r.x + r.w / 2, r.y + r.h / 2], r.h * 0.62, K.ink, K.sun);
  },
};

/** A big question mark drawn as strokes (art, not text): a hook and a dot, with a marker swash behind. */
export function questionMark(c: Ctx, [x, y]: Pt, h: number, ink: string, swash: string): void {
  const k = h / 100;
  c.cv.add(`<circle cx="${f(x)}" cy="${f(y)}" r="${f(56 * k)}" fill="${swash}"/>`);
  c.cv.add(
    `<path d="M${f(x - 26 * k)},${f(y - 26 * k)} C${f(x - 26 * k)},${f(y - 56 * k)} ${f(x + 28 * k)},${f(y - 58 * k)} ${f(x + 28 * k)},${f(y - 28 * k)} C${f(x + 28 * k)},${f(y - 6 * k)} ${f(x)},${f(y - 4 * k)} ${f(x)},${f(y + 16 * k)}" fill="none" stroke="${ink}" stroke-width="${f(14 * k)}" stroke-linecap="round"/>` +
      `<circle cx="${f(x)}" cy="${f(y + 40 * k)}" r="${f(9 * k)}" fill="${ink}"/>`,
  );
}
