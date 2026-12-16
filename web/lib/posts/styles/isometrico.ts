/**
 * "isometrico": a data factory in true 30° isometric, light from the top left, restrained slate with one blue and
 * one orange. Ported from web/scripts/style-study/isometric.mjs.
 */
import { captionBox, highlightWords } from "./common";
import { block as textBlock, placeNear, avoidOf } from "./scenes";
import { COS30, center, f, iso, isoBox, leader, poly, pts, type Faces, type Projection, type Pt, type Rect } from "./kit";
import { fitInto, questionMark } from "./sistema";
import type { Ctx, NodeSpec, NodeState, Placed, Style } from "./style";
import { measure } from "./text";

export const C = { bg1: "#eef1f6", bg2: "#d9e0ea", ink: "#1c2436", sub: "#4d5873", blue: "#3b6cf6", orange: "#ff8a3d", green: "#2fa36b", red: "#e5484d", white: "#ffffff" };
const SLATE: Faces = { top: "#ffffff", left: "#d3dbe7", right: "#b3bfd1" };
const FLOOR: Faces = { top: "#d3dbe7", left: "#c5cedc", right: "#aab5c7" };
const BLUE: Faces = { top: "#7aa0ff", left: "#3b6cf6", right: "#2b52c4" };
const ORANGE: Faces = { top: "#ffb27d", left: "#ff8a3d", right: "#d9682a" };
const BELT: Faces = { top: "#3a4560", left: "#2a3248", right: "#1f2638" };
const TOPS: Record<NodeState, string> = { idle: SLATE.top, run: BLUE.top, done: "#7fdcae", bad: "#ff9b8f" };

/** A station: a box with a screen on its front face and LEDs on its side. */
function station(P: Projection, x: number, y: number, w: number, d: number, h: number, top: string): string {
  let g = isoBox(P, x, y, 0, w, d, h, { ...SLATE, top });
  const a = P(x + w * 0.15, y + d, h * 0.82);
  const b = P(x + w * 0.85, y + d, h * 0.82);
  const c = P(x + w * 0.85, y + d, h * 0.4);
  const e = P(x + w * 0.15, y + d, h * 0.4);
  g += poly([a, b, c, e], "#2a3248");
  const ln = (t: number, col: string, dy: number) => {
    const p = P(x + w * (0.22 + t), y + d, h * 0.72);
    const q = P(x + w * (0.52 + t), y + d, h * 0.72);
    return `<line x1="${f(p[0])}" y1="${f(p[1] + dy)}" x2="${f(q[0])}" y2="${f(q[1] + dy)}" stroke="${col}" stroke-width="${f(w / 18)}" stroke-linecap="round"/>`;
  };
  g += ln(0, "#7aa0ff", 0) + ln(0.1, "#56607a", w / 6.4);
  for (let i = 0; i < 3; i++) {
    const p = P(x + w, y + d * (0.25 + i * 0.18), h * 0.75);
    g += `<circle cx="${f(p[0])}" cy="${f(p[1])}" r="${f(w / 18)}" fill="${i === 0 ? "#3ddc97" : "#7e8aa3"}"/>`;
  }
  return g;
}

function cylinder(P: Projection, cx: number, cy: number, r: number, h: number, col: Faces): string {
  const c0 = P(cx, cy, 0);
  const c1 = P(cx, cy, h);
  const rx = r * 1.2247;
  const ry = r * 0.7071;
  let g = `<path d="M${f(c0[0] - rx)},${f(c1[1])} V${f(c0[1])} A${f(rx)},${f(ry)} 0 0 0 ${f(c0[0] + rx)},${f(c0[1])} V${f(c1[1])} Z" fill="${col.left}"/>`;
  g += `<path d="M${f(c0[0])},${f(c0[1] + ry)} A${f(rx)},${f(ry)} 0 0 0 ${f(c0[0] + rx)},${f(c0[1])} V${f(c1[1])} H${f(c0[0])} Z" fill="${col.right}" opacity=".55"/>`;
  for (const t of [0.35, 0.68]) {
    const yy = c0[1] - h * t;
    g += `<path d="M${f(c0[0] - rx)},${f(yy)} A${f(rx)},${f(ry)} 0 0 0 ${f(c0[0] + rx)},${f(yy)}" fill="none" stroke="${col.right}" stroke-width="${f(r / 12)}"/>`;
  }
  return g + `<ellipse cx="${f(c1[0])}" cy="${f(c1[1])}" rx="${f(rx)}" ry="${f(ry)}" fill="${col.top}"/>`;
}

/** A belt along one world axis, ground level, with its slats. */
function belt(P: Projection, x1: number, y1: number, x2: number, y2: number, wd: number): string {
  const xa = Math.min(x1, x2);
  const ya = Math.min(y1, y2);
  const along = x1 === x2 ? "y" : "x";
  const w = along === "x" ? Math.abs(x2 - x1) : wd;
  const d = along === "y" ? Math.abs(y2 - y1) : wd;
  let g = isoBox(P, along === "y" ? x1 - wd / 2 : xa, along === "x" ? y1 - wd / 2 : ya, 0, w, d, wd * 0.3, BELT);
  const n = Math.floor(Math.max(w, d) / (wd * 0.65));
  for (let i = 1; i < n; i++) {
    const t = i / n;
    const [p, q] = along === "y" ? [P(x1 - wd / 2 + 4, ya + d * t, wd * 0.3), P(x1 + wd / 2 - 4, ya + d * t, wd * 0.3)] : [P(xa + w * t, y1 - wd / 2 + 4, wd * 0.3), P(xa + w * t, y1 + wd / 2 - 4, wd * 0.3)];
    g += `<line x1="${f(p[0])}" y1="${f(p[1])}" x2="${f(q[0])}" y2="${f(q[1])}" stroke="#56607a" stroke-width="2"/>`;
  }
  return g;
}

/** The scene's projection: the world origin at the centre of the scene area. */
const projection = (c: Ctx): Projection => iso(...center(c.area));
/** Screen point (on the ground) to world (x, y), for the projection of the scene. */
function world(c: Ctx, [sx, sy]: Pt): Pt {
  const [ox, oy] = center(c.area);
  const u = (sx - ox) / COS30;
  const v = (sy - oy) / 0.5;
  return [(u + v) / 2, (v - u) / 2];
}
/** A node's footprint side, its height and where its ground centre is. */
function dims(n: NodeSpec): { w: number; h: number; ground: Pt } {
  const w = n.size * 0.86;
  const h = n.icon === "load" ? n.size * 1.05 : n.size * 0.86;
  return { w, h, ground: [n.c[0], n.c[1] + h / 2] };
}

const soft = `filter="url(#soft)"`;
/** about the background behind a note */
const HALO = "#e4e9f0";
const SOFT_DEF = `<filter id="soft" x="-20%" y="-30%" width="140%" height="190%"><feDropShadow dx="0" dy="6" stdDeviation="8" flood-color="#1c2436" flood-opacity=".28"/></filter>`;

function pill(c: Ctx, x: number, y: number, w: number, h: number, fill: string): void {
  c.cv.add(`<rect x="${f(x)}" y="${f(y)}" width="${f(w)}" height="${f(h)}" rx="${f(h / 2)}" fill="${fill}" ${soft}/>`);
}

export const isometrico: Style = {
  id: "isometrico",
  paletteVersion: "isometrico-1",
  palette: [C.bg1, C.bg2, C.ink, C.blue, C.orange, C.white, "#d3dbe7", "#b3bfd1", "#7aa0ff", "#2a3248", "#ffb27d", "#55607a"],
  prompt:
    "True 30 degree isometric illustration of a small data factory: white server stations, dark conveyor belts, " +
    "small cubes as data packets, light from the top left, soft shadows, flat colours: slate #d3dbe7, white, ink " +
    "#1c2436, blue #3b6cf6, one orange #ff8a3d, pale blue-grey background. Scene: {scene}. No text, no letters, no " +
    "numbers, no logos, no people.",
  dark: () => false,
  fg: () => C.ink,
  ink: () => C.ink,

  background(c) {
    c.cv.defs += `<linearGradient id="bg" x1="0.4" y1="0" x2="0.6" y2="1"><stop offset="0" stop-color="${C.bg1}"/><stop offset="1" stop-color="${C.bg2}"/></linearGradient>${SOFT_DEF}`;
    c.cv.add(`<rect width="1080" height="1350" fill="url(#bg)"/>`);
  },

  chrome(c) {
    const tw = measure("sans", c.topic, 28);
    pill(c, 64, 64, tw + 48, 58, C.white);
    c.cv.text({ text: c.topic, font: "sans", size: 28, x: 88, y: 76, color: C.ink, role: "chrome" });
    const counter = `${c.index + 1}/${c.total}`;
    const cw = measure("mono", counter, 28) + 48;
    pill(c, 1016 - cw, 64, cw, 58, C.white);
    c.cv.text({ text: counter, font: "mono", size: 28, x: 1016 - cw + 24, y: 76, color: C.ink, role: "chrome" });
    return 122;
  },

  caption(c, at) {
    const cover = at.bottom !== undefined;
    const spec = cover ? { size: 88, floor: 52, lines: 5, lh: 1.05, tr: -0.035 } : { size: 60, floor: 40, lines: 3, lh: 1.12, tr: -0.03 };
    const { y } = captionBox("sans", c.slide.caption, spec.size, spec.floor, 952, spec.lines, spec.lh, spec.tr, at);
    return c.cv.text({
      text: c.slide.caption,
      font: "sans",
      size: spec.size,
      floor: spec.floor,
      x: 64,
      y,
      maxWidth: 952,
      maxLines: spec.lines,
      lineHeight: spec.lh,
      tracking: spec.tr,
      color: C.ink,
      role: cover ? "title" : "caption",
      highlight: { words: highlightWords(c.slide, c.tip), color: C.blue },
    });
  },

  hint(c) {
    const t = c.cv.text({ text: "Deslize para ver a história →", font: "sans", size: 30, x: 64, y: 1240, color: C.sub, role: "chrome" });
    return t.box;
  },

  cover(c, r) {
    const P = iso(540, 480);
    let g = isoBox(P, -210, -210, -26, 420, 420, 26, FLOOR);
    const racks: [number, number, number][] = [
      [-170, 100, 120],
      [-55, 100, 150],
      [100, 100, 170],
      [100, -55, 150],
      [100, -170, 120],
    ];
    const [tx, ty, tw] = [-120, -120, 110];
    g += belt(P, -135, 100, -135, -10, 34) + belt(P, -20, 100, -20, -10, 34) + belt(P, 100, -20, -10, -20, 34) + belt(P, 100, -135, -10, -135, 34);
    const items: { k: number; s: string }[] = racks.map(([x, y, h], i) => ({ k: x + y, s: station(P, x, y, 70, 70, h, i === (c.seed % 5) ? ORANGE.top : SLATE.top) }));
    items.push({ k: tx + ty, s: isoBox(P, tx, ty, 0, tw, tw, 200, SLATE) + isoBox(P, tx + 10, ty + 10, 200, tw - 20, tw - 20, 22, BLUE) });
    const packets: [number, number, Faces][] = [
      [-135, 40, BLUE],
      [-20, 20, ORANGE],
      [40, -20, BLUE],
      [30, -135, BLUE],
    ];
    for (const [x, y, col] of packets) items.push({ k: x + y + 1, s: isoBox(P, x - 11, y - 11, 10, 22, 22, 22, col) });
    items.sort((a, b) => a.k - b.k).forEach((it) => (g += it.s));
    const a0 = P(tx + tw / 2, ty + tw / 2, 222);
    const tip = P(tx + tw / 2, ty + tw / 2, 300);
    g += `<line x1="${f(a0[0])}" y1="${f(a0[1])}" x2="${f(tip[0])}" y2="${f(tip[1])}" stroke="${C.ink}" stroke-width="6" stroke-linecap="round"/><circle cx="${f(tip[0])}" cy="${f(tip[1])}" r="12" fill="${C.orange}"/>`;
    const tops: Pt[] = racks.map(([x, y, h]) => P(x + 35, y + 35, h));
    for (const p of tops) g += `<line x1="${f(tip[0])}" y1="${f(tip[1])}" x2="${f(p[0])}" y2="${f(p[1])}" stroke="${C.blue}" stroke-width="3" stroke-dasharray="3 10" stroke-linecap="round"/><circle cx="${f(p[0])}" cy="${f(p[1])}" r="6" fill="${C.blue}"/>`;
    const box = { x: 170, y: 100, w: 740, h: 620 };
    const to = fitInto(c, g, box, r, 1.15);
    const a = to([box.x, box.y]);
    const b = to([box.x + box.w, box.y + box.h]);
    return { key: { x: a[0], y: a[1], w: b[0] - a[0], h: b[1] - a[1] }, anchors: [to(tip), ...tops.map(to)] };
  },

  stage(c, nodes) {
    const P = projection(c);
    const ws = nodes.map((n) => world(c, dims(n).ground));
    const m = Math.max(...nodes.map((n) => n.size)) * 0.85;
    const x0 = Math.min(...ws.map((p) => p[0])) - m;
    const y0 = Math.min(...ws.map((p) => p[1])) - m;
    const x1 = Math.max(...ws.map((p) => p[0])) + m;
    const y1 = Math.max(...ws.map((p) => p[1])) + m;
    c.cv.add(isoBox(P, x0, y0, -24, x1 - x0, y1 - y0, 24, FLOOR));
  },

  node(c, n): Placed {
    const P = projection(c);
    const { w, h, ground } = dims(n);
    const [gx, gy] = world(c, ground);
    c.cv.add(n.icon === "load" ? cylinder(P, gx, gy, w / 2, h, ORANGE) : station(P, gx - w / 2, gy - w / 2, w, w, h, TOPS[n.state]));
    const box = { x: n.c[0] - w * COS30, y: n.c[1] - (w + h) / 2, w: 2 * w * COS30, h: w + h };
    const top = P(gx, gy, h);
    if (n.label || n.n) {
      const k = n.size / 104;
      const label = n.label ?? "";
      const fitted = textBlock("mono", label || "0", Math.round(30 * Math.max(k, 0.8)), 22, 300, 1, 1.2);
      const size = fitted.size;
      const bw = n.n ? size * 1.4 : 0;
      const lw = label ? fitted.w : 0;
      const chip = { w: bw + lw + (label ? (n.n ? 30 : 32) : 10), h: size * 1.6 };
      const spot = placeNear(chip, [top[0], top[1] - 40], c.area, [...avoidOf(c.cv), box], c.cv.lines) ?? { x: top[0] - chip.w / 2, y: box.y - chip.h - 30, ...chip };
      const way = leader(top, spot);
      c.cv.add(`<polyline points="${pts(way)}" fill="none" stroke="${C.ink}" stroke-width="3"/><circle cx="${f(top[0])}" cy="${f(top[1])}" r="6" fill="${C.ink}"/>`);
      c.cv.lines.push(way);
      c.cv.add(`<rect x="${f(spot.x)}" y="${f(spot.y)}" width="${f(chip.w)}" height="${f(chip.h)}" rx="10" fill="${C.white}" ${soft}/>`);
      if (n.n) {
        const cx = spot.x + 6 + bw / 2;
        c.cv.add(`<circle cx="${f(cx)}" cy="${f(spot.y + chip.h / 2)}" r="${f(bw / 2)}" fill="${n.state === "run" ? C.blue : C.ink}"/>`);
        c.cv.text({ text: n.n, font: "sans", size: Math.round(size * 0.8), x: cx, y: spot.y + chip.h / 2 - size * 0.48, align: "center", color: C.white, role: "badge" });
      }
      if (label) c.cv.text({ text: label, font: "mono", size, floor: 22, x: spot.x + (n.n ? bw + 18 : 16), y: spot.y + chip.h / 2 - size * 0.6, color: C.ink, role: "node" });
      c.cv.obstacles.push(spot);
    }
    const front = P(gx, gy + w / 2, h * 0.5);
    return { ...n, box, anchor: front };
  },

  edge(c, a, b, tone) {
    if (tone === "back") {
      const p: Pt = [a.box.x + a.box.w / 2, a.box.y - 10];
      const q: Pt = [b.box.x + b.box.w / 2, b.box.y - 10];
      const mx = (p[0] + q[0]) / 2;
      const my = Math.min(p[1], q[1]) - 90;
      return `<path d="M${f(p[0])},${f(p[1])} Q${f(mx)},${f(my)} ${f(q[0])},${f(q[1])}" fill="none" stroke="${C.blue}" stroke-width="5" stroke-dasharray="4 12" stroke-linecap="round"/><circle cx="${f(q[0])}" cy="${f(q[1])}" r="8" fill="${C.blue}"/>`;
    }
    const P = projection(c);
    const [x1, y1] = world(c, dims(a).ground);
    const [x2, y2] = world(c, dims(b).ground);
    const wd = Math.max(22, a.size * 0.3);
    let g = belt(P, x1, y1, x2, y1, wd) + belt(P, x2, y1, x2, y2, wd);
    const [px, py] = Math.abs(x2 - x1) > Math.abs(y2 - y1) ? [(x1 + x2) / 2, y1] : [x2, (y1 + y2) / 2];
    const s = wd * 0.7;
    g += isoBox(P, px - s / 2, py - s / 2, wd * 0.3, s, s, s, tone === "dashed" ? ORANGE : BLUE);
    return g;
  },

  frame() {},

  glyph(c, g, [x, y], size) {
    const r = size / 2;
    const k = r / 30;
    const disc = (fill: string) => `<circle cx="${f(x)}" cy="${f(y)}" r="${f(r)}" fill="${fill}" ${soft}/>`;
    if (g === "check") c.cv.add(disc(C.green) + `<path d="M${f(x - 13 * k)},${f(y + 1 * k)} L${f(x - 3 * k)},${f(y + 11 * k)} L${f(x + 15 * k)},${f(y - 10 * k)}" fill="none" stroke="${C.white}" stroke-width="${f(6 * k)}" stroke-linecap="round" stroke-linejoin="round"/>`);
    else if (g === "cross") c.cv.add(disc(C.red) + `<path d="M${f(x - 11 * k)},${f(y - 11 * k)} L${f(x + 11 * k)},${f(y + 11 * k)} M${f(x + 11 * k)},${f(y - 11 * k)} L${f(x - 11 * k)},${f(y + 11 * k)}" stroke="${C.white}" stroke-width="${f(6 * k)}" stroke-linecap="round"/>`);
    else if (g === "clock") c.cv.add(disc(C.white) + `<circle cx="${f(x)}" cy="${f(y)}" r="${f(r * 0.82)}" fill="none" stroke="${C.ink}" stroke-width="${f(4 * k)}"/><path d="M${f(x)},${f(y - r * 0.55)} V${f(y)} L${f(x + r * 0.38)},${f(y + r * 0.22)}" fill="none" stroke="${C.blue}" stroke-width="${f(6 * k)}" stroke-linecap="round" stroke-linejoin="round"/>`);
    else {
      const q = size / 100;
      const p: Pt[] = [[0, 0], [0, 74], [18, 58], [32, 90], [46, 84], [32, 53], [56, 53]].map(([px, py]) => [x - 20 * q + px * q, y - 45 * q + py * q]);
      c.cv.add(`<polygon points="${pts(p)}" fill="${C.white}" stroke="${C.ink}" stroke-width="4" stroke-linejoin="round" ${soft}/>`);
    }
    return { x: x - r, y: y - r, w: size, h: size };
  },

  panel(c, r, tone, title) {
    c.cv.add(`<rect x="${f(r.x)}" y="${f(r.y)}" width="${f(r.w)}" height="${f(r.h)}" rx="18" fill="${C.white}" ${soft}/>`);
    let top = r.y + 24;
    if (title) {
      const fill = tone === "bad" ? C.red : tone === "good" ? C.green : C.ink;
      const w = measure("sans", title, 24) + 36;
      c.cv.add(`<rect x="${f(r.x + 22)}" y="${f(r.y + 16)}" width="${f(w)}" height="40" rx="20" fill="${fill}"/>`);
      c.cv.text({ text: title, font: "sans", size: 24, x: r.x + 40, y: r.y + 22, color: C.white, role: "heading" });
      top = r.y + 60;
    }
    return { x: r.x + 30, y: top, w: r.w - 60, h: r.y + r.h - top - 22 };
  },

  bar(c, x, y, w, h) {
    c.cv.add(`<rect x="${f(x)}" y="${f(y)}" width="${f(w)}" height="${f(h)}" rx="${f(h / 2)}" fill="#d3dbe7"/>`);
  },

  mark(c, r) {
    c.cv.add(`<rect x="${f(r.x)}" y="${f(r.y)}" width="${f(r.w)}" height="${f(r.h)}" rx="8" fill="${C.blue}" opacity=".16"/>`);
  },

  termSize(t, maxWidth) {
    const chip = measure("mono", t.term, 26) + 28;
    const label = textBlock("sansMedium", t.label, 26, 22, maxWidth, 2, 1.2);
    return { w: Math.max(chip, label.w), h: 44 + 10 + label.h };
  },

  term(c, t, box, anchor) {
    const cw = measure("mono", t.term, 26) + 28;
    const chip = { x: box.x, y: box.y, w: cw, h: 44 };
    c.cv.add(`<rect x="${f(chip.x)}" y="${f(chip.y)}" width="${f(cw)}" height="44" rx="8" fill="${C.blue}"/>`);
    c.cv.text({ text: t.term, font: "mono", size: 26, x: chip.x + 14, y: chip.y + 6, color: C.white, role: "chip" });
    c.cv.text({ text: t.label, font: "sansMedium", size: 26, floor: 22, x: box.x, y: box.y + 54, maxWidth: box.w, maxLines: 2, color: C.sub, role: "note", halo: HALO });
    return `<polyline points="${pts(leader(anchor, chip))}" fill="none" stroke="${C.blue}" stroke-width="3"/><circle cx="${f(anchor[0])}" cy="${f(anchor[1])}" r="6" fill="${C.blue}"/>`;
  },

  bubble(c, r) {
    const tail: Pt[] = [[r.x + r.w * 0.3, r.y + r.h - 2], [r.x + r.w * 0.22, r.y + r.h + 70], [r.x + r.w * 0.46, r.y + r.h - 2]];
    c.cv.add(`<g ${soft}><rect x="${f(r.x)}" y="${f(r.y)}" width="${f(r.w)}" height="${f(r.h)}" rx="32" fill="${C.white}"/>${poly(tail, C.white)}</g>`);
    questionMark(c, [r.x + r.w / 2, r.y + r.h / 2], r.h * 0.62, C.blue, "#ffe2cc");
  },
};
