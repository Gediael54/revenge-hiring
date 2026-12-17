/**
 * Drawing helpers shared by the four carousel styles, ported from the approved study (web/scripts/style-study/lib.mjs):
 * seeded randomness, smooth curves, hand-drawn strokes, marker bands and the isometric projection. Everything here
 * is a pure function of its arguments: no Math.random, no clock.
 */
export type Pt = [number, number];
export type Rect = { x: number; y: number; w: number; h: number };

/** One decimal: keeps the SVG small and the output stable. */
export const f = (v: number) => Math.round(v * 10) / 10;

/** FNV-1a over the text: a stable 32-bit number. */
export function hash(text: string): number {
  let h = 0x811c9dc5;
  for (const c of text) {
    h ^= c.codePointAt(0)!;
    h = Math.imul(h, 0x01000193) >>> 0;
  }
  return h;
}

/** The seed of one slide: hash(post_id, slide_index, style); a redo of the slide adds its number. */
export function slideSeed(postId: number | string, index: number, style: string, variant = 0): number {
  return hash(variant ? `${postId}:${index}:${style}:${variant}` : `${postId}:${index}:${style}`);
}

/** mulberry32, as in the study: small deterministic numbers in [0, 1). */
export function rng(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Catmull-Rom through the points, as cubic Bézier segments. */
export function smooth(pts: Pt[], closed = false): string {
  const p = closed ? [pts[pts.length - 1], ...pts, pts[0], pts[1]] : [pts[0], ...pts, pts[pts.length - 1]];
  let d = `M${f(p[1][0])},${f(p[1][1])}`;
  for (let i = 1; i < p.length - 2; i++) {
    const [p0, p1, p2, p3] = [p[i - 1], p[i], p[i + 1], p[i + 2]];
    const c1 = [p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6];
    const c2 = [p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6];
    d += `C${f(c1[0])},${f(c1[1])} ${f(c2[0])},${f(c2[1])} ${f(p2[0])},${f(p2[1])}`;
  }
  return closed ? d + "Z" : d;
}

/** A wobbly polyline: each segment subdivided and jittered across itself. */
export function wobble(points: Pt[], seed = 1, amp = 2.2, step = 38): string {
  const r = rng(seed);
  const out: Pt[] = [];
  for (let i = 0; i < points.length - 1; i++) {
    const [x1, y1] = points[i];
    const [x2, y2] = points[i + 1];
    const len = Math.hypot(x2 - x1, y2 - y1) || 1;
    const n = Math.max(2, Math.round(len / step));
    const nx = -(y2 - y1) / len;
    const ny = (x2 - x1) / len;
    for (let k = 0; k < n; k++) {
      const t = k / n;
      const j = i === 0 && k === 0 ? 0 : (r() - 0.5) * 2 * amp;
      out.push([x1 + (x2 - x1) * t + nx * j, y1 + (y2 - y1) * t + ny * j]);
    }
  }
  const last = points[points.length - 1];
  out.push([last[0] + (r() - 0.5) * amp, last[1] + (r() - 0.5) * amp]);
  return smooth(out);
}

/** Hand-drawn rectangle: one stroke around, corners overshoot. */
export function sketchRect(x: number, y: number, w: number, h: number, seed = 1, amp = 2): string {
  const r = rng(seed);
  const o = () => (r() - 0.5) * 6;
  return wobble(
    [
      [x + o(), y + o()],
      [x + w + o(), y + o()],
      [x + w + o(), y + h + o()],
      [x + o(), y + h + o()],
      [x + o() + 4, y + o() - 2],
    ],
    seed + 7,
    amp,
  );
}

/** Hand-drawn ellipse that overshoots its start a little. */
export function sketchCircle(cx: number, cy: number, rx: number, ry: number, seed = 1, amp = 3, turns = 1.12): string {
  const r = rng(seed);
  const pts: Pt[] = [];
  const n = Math.round(22 * turns);
  const start = r() * Math.PI * 2;
  for (let i = 0; i <= n; i++) {
    const t = start + (i / 22) * Math.PI * 2;
    const k = 1 + (r() - 0.5) * 0.06 + (i / n) * 0.05;
    pts.push([cx + Math.cos(t) * rx * k + (r() - 0.5) * amp, cy + Math.sin(t) * ry * k + (r() - 0.5) * amp]);
  }
  return smooth(pts);
}

/** Hand-drawn arrow: a wobbly quadratic curve and a two-stroke head. */
export function sketchArrow(x1: number, y1: number, x2: number, y2: number, bend = 0.2, seed = 3, amp = 1.6, head = 22): string {
  const mx = (x1 + x2) / 2;
  const my = (y1 + y2) / 2;
  const cx = mx - (y2 - y1) * bend;
  const cy = my + (x2 - x1) * bend;
  const pts: Pt[] = [];
  for (let i = 0; i <= 12; i++) {
    const t = i / 12;
    pts.push([(1 - t) ** 2 * x1 + 2 * (1 - t) * t * cx + t * t * x2, (1 - t) ** 2 * y1 + 2 * (1 - t) * t * cy + t * t * y2]);
  }
  const r = rng(seed);
  const body = smooth(pts.map(([x, y], i) => (i === 0 || i === 12 ? [x, y] : [x + (r() - 0.5) * amp * 2, y + (r() - 0.5) * amp * 2])));
  const ang = Math.atan2(y2 - pts[10][1], x2 - pts[10][0]);
  const h1 = [x2 - head * Math.cos(ang - 0.45), y2 - head * Math.sin(ang - 0.45)];
  const h2 = [x2 - head * Math.cos(ang + 0.45), y2 - head * Math.sin(ang + 0.45)];
  const j = () => (r() - 0.5) * 3;
  return `${body} M${f(h1[0])},${f(h1[1])} Q${f(x2 + j())},${f(y2 + j())} ${f(x2)},${f(y2)} Q${f(x2 + j())},${f(y2 + j())} ${f(h2[0])},${f(h2[1])}`;
}

/** Marker stroke as a ragged filled band from x1 to x2 around the line y. */
export function markerBand(x1: number, x2: number, y: number, h = 26, seed = 5): string {
  const r = rng(seed);
  const top: Pt[] = [];
  const bot: Pt[] = [];
  const n = Math.max(4, Math.round((x2 - x1) / 40));
  for (let i = 0; i <= n; i++) {
    const x = x1 + ((x2 - x1) * i) / n;
    const tilt = (i / n) * -5;
    top.push([x + (r() - 0.5) * 4, y - h / 2 + tilt + (r() - 0.5) * 5]);
    bot.push([x + (r() - 0.5) * 4, y + h / 2 + tilt + (r() - 0.5) * 5]);
  }
  const capL: Pt = [x1 - 8, y + (r() - 0.5) * 4];
  const capR: Pt = [x2 + 10, y - 4 + (r() - 0.5) * 4];
  return smooth([capL, ...top, capR, ...bot.reverse()], true);
}

// ---------------------------------------------------------------- isometric

export const COS30 = Math.cos(Math.PI / 6);
/** World (x right-down, y left-down, z up) to the screen, from an origin. */
export type Projection = (x: number, y: number, z?: number) => Pt;
export const iso =
  (ox: number, oy: number): Projection =>
  (x, y, z = 0) => [ox + (x - y) * COS30, oy + (x + y) * 0.5 - z];

export const pts = (p: Pt[]) => p.map(([x, y]) => `${f(x)},${f(y)}`).join(" ");
export const poly = (p: Pt[], fill: string, extra = "") => `<polygon points="${pts(p)}" fill="${fill}"${extra ? ` ${extra}` : ""}/>`;

export type Faces = { top: string; left: string; right: string };

/** A box at world (x, y, z) of size (w, d, h): the two visible sides, then the top. */
export function isoBox(P: Projection, x: number, y: number, z: number, w: number, d: number, h: number, col: Faces, extra = ""): string {
  const top = [P(x, y, z + h), P(x + w, y, z + h), P(x + w, y + d, z + h), P(x, y + d, z + h)];
  const left = [P(x, y + d, z), P(x + w, y + d, z), P(x + w, y + d, z + h), P(x, y + d, z + h)];
  const right = [P(x + w, y, z), P(x + w, y + d, z), P(x + w, y + d, z + h), P(x + w, y, z + h)];
  return poly(left, col.left, extra) + poly(right, col.right, extra) + poly(top, col.top, extra);
}

// ---------------------------------------------------------------- geometry

export const center = (r: Rect): Pt => [r.x + r.w / 2, r.y + r.h / 2];
export const grow = (r: Rect, d: number): Rect => ({ x: r.x - d, y: r.y - d, w: r.w + 2 * d, h: r.h + 2 * d });

export function union(rs: Rect[]): Rect {
  const x = Math.min(...rs.map((r) => r.x));
  const y = Math.min(...rs.map((r) => r.y));
  return { x, y, w: Math.max(...rs.map((r) => r.x + r.w)) - x, h: Math.max(...rs.map((r) => r.y + r.h)) - y };
}

/** True when the two rectangles share area (touching edges do not count). */
export const intersects = (a: Rect, b: Rect) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;

/** True when `a` lies inside `outer` (edges included). */
export const inside = (a: Rect, outer: Rect) => a.x >= outer.x && a.y >= outer.y && a.x + a.w <= outer.x + outer.w && a.y + a.h <= outer.y + outer.h;

/** Where the segment from the centre of `r` towards `to` leaves `r`, pushed out by `gap`. */
export function edgePoint(r: Rect, to: Pt, gap = 0): Pt {
  const [cx, cy] = center(r);
  const dx = to[0] - cx;
  const dy = to[1] - cy;
  const tx = dx ? (r.w / 2 + gap) / Math.abs(dx) : Infinity;
  const ty = dy ? (r.h / 2 + gap) / Math.abs(dy) : Infinity;
  const t = Math.min(tx, ty, 1);
  return [cx + dx * t, cy + dy * t];
}

/**
 * The leader from a scene object to its chip: straight down or up when the anchor is over the chip, otherwise
 * vertical to the chip's middle line, then across to its nearest side.
 */
export function leader(anchor: Pt, box: Rect): Pt[] {
  const [ax, ay] = anchor;
  if (ax >= box.x && ax <= box.x + box.w) return [anchor, [ax, ay < box.y ? box.y : box.y + box.h]];
  const cy = box.y + box.h / 2;
  const ex = ax < box.x ? box.x : box.x + box.w;
  return [anchor, [ax, cy], [ex, cy]];
}

/** 24 x 24 stroke icons (lucide-like), as in the study, drawn at (x, y) with `size` and `color`. */
export const ICONS: Record<string, string> = {
  extract: `<path d="M12 3v12M7 10l5 5 5-5M4 19h16"/>`,
  clean: `<path d="M3 5h18l-7 8v6l-4 2v-8z"/>`,
  validate: `<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/><path d="M8.5 12l2.5 2.5 4.5-5"/>`,
  load: `<ellipse cx="12" cy="5.5" rx="8" ry="3"/><path d="M4 5.5v13c0 1.7 3.6 3 8 3s8-1.3 8-3v-13M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>`,
  clock: `<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>`,
  baton: `<path d="M5 19L19 5"/><circle cx="5" cy="19" r="2"/>`,
  copy: `<rect x="8" y="8" width="13" height="13" rx="2"/><path d="M16 8V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h3"/>`,
  gear: `<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M4.9 4.9l2.1 2.1M17 17l2.1 2.1M2 12h3M19 12h3M4.9 19.1L7 17M17 7l2.1-2.1"/>`,
  doc: `<path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z"/><path d="M14 3v6h6M8 13h8M8 17h6"/>`,
  code: `<path d="M8 7l-5 5 5 5M16 7l5 5-5 5"/>`,
};

export function icon(name: string, x: number, y: number, size: number, color: string, sw = 2): string {
  const k = size / 24;
  return `<g transform="translate(${f(x)} ${f(y)}) scale(${f(k * 100) / 100})" fill="none" stroke="${color}" stroke-width="${f((sw / k) * 10) / 10}" stroke-linecap="round" stroke-linejoin="round">${ICONS[name]}</g>`;
}
