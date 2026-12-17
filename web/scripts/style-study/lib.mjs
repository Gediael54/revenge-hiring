// Shared helpers for the art-direction study: fonts, seeded jitter, isometric solids, page wrapper.
import { fileURLToPath } from "node:url";
import { existsSync } from "node:fs";
const WEB = fileURLToPath(new URL("../../", import.meta.url));
// JetBrains Mono is not vendored yet: point STYLE_MONO_DIR at a folder with JetBrainsMonoNerdFont-{Medium,Bold}.ttf
const MONO = process.env.STYLE_MONO_DIR ?? "";

export const W = 1080, H = 1350;

import { readFileSync } from "node:fs";
const b64 = (f) => `url(data:font/ttf;base64,${readFileSync(f).toString("base64")})`;
export const fontsCss = `
@font-face{font-family:Fraunces;font-weight:700;src:${b64(`${WEB}/lib/posts/fonts/Fraunces-Bold.ttf`)}}
@font-face{font-family:Inter;font-weight:500;src:${b64(`${WEB}/lib/posts/fonts/Inter-Medium.ttf`)}}
@font-face{font-family:Inter;font-weight:700;src:${b64(`${WEB}/lib/posts/fonts/Inter-Bold.ttf`)}}
${monoFace(500, "Medium")}${monoFace(700, "Bold")}`;
function monoFace(weight, name) {
  const file = `${MONO}/JetBrainsMonoNerdFont-${name}.ttf`;
  return MONO && existsSync(file) ? `@font-face{font-family:Mono;font-weight:${weight};src:${b64(file)}}\n` : "";
}

export function page(body, css = "") {
  return `<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><style>${fontsCss}
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:${W}px;height:${H}px;overflow:hidden}
.slide{position:relative;width:${W}px;height:${H}px;overflow:hidden}
.abs{position:absolute}
svg.layer{position:absolute;left:0;top:0;width:${W}px;height:${H}px}
${css}</style></head><body>${body}</body></html>`;
}

// ---------- seeded randomness ----------
export function rng(seed) {
  let a = seed >>> 0;
  return () => {
    a |= 0; a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// Catmull-Rom through points -> cubic bezier path
export function smooth(pts, closed = false) {
  const p = closed ? [pts[pts.length - 1], ...pts, pts[0], pts[1]] : [pts[0], ...pts, pts[pts.length - 1]];
  let d = `M${p[1][0].toFixed(1)},${p[1][1].toFixed(1)}`;
  for (let i = 1; i < p.length - 2; i++) {
    const [p0, p1, p2, p3] = [p[i - 1], p[i], p[i + 1], p[i + 2]];
    const c1 = [p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6];
    const c2 = [p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6];
    d += `C${c1[0].toFixed(1)},${c1[1].toFixed(1)} ${c2[0].toFixed(1)},${c2[1].toFixed(1)} ${p2[0].toFixed(1)},${p2[1].toFixed(1)}`;
  }
  return closed ? d + "Z" : d;
}

// A wobbly polyline: subdivides each segment and jitters perpendicular to it.
export function wobble(points, seed = 1, amp = 2.2, step = 38) {
  const r = rng(seed);
  const out = [];
  for (let i = 0; i < points.length - 1; i++) {
    const [x1, y1] = points[i], [x2, y2] = points[i + 1];
    const len = Math.hypot(x2 - x1, y2 - y1);
    const n = Math.max(2, Math.round(len / step));
    const nx = -(y2 - y1) / len, ny = (x2 - x1) / len;
    for (let k = 0; k < n; k++) {
      const t = k / n;
      const j = (i === 0 && k === 0) ? 0 : (r() - 0.5) * 2 * amp;
      out.push([x1 + (x2 - x1) * t + nx * j, y1 + (y2 - y1) * t + ny * j]);
    }
  }
  const last = points[points.length - 1];
  out.push([last[0] + (r() - 0.5) * amp, last[1] + (r() - 0.5) * amp]);
  return smooth(out);
}

// Hand-drawn rectangle: two overlapping slightly-offset strokes, corners overshoot.
export function sketchRect(x, y, w, h, seed = 1, amp = 2) {
  const r = rng(seed);
  const o = () => (r() - 0.5) * 6;
  const a = wobble([[x + o(), y + o()], [x + w + o(), y + o()], [x + w + o(), y + h + o()], [x + o(), y + h + o()], [x + o() + 4, y + o() - 2]], seed + 7, amp);
  return a;
}

export function sketchCircle(cx, cy, rx, ry, seed = 1, amp = 3, turns = 1.12) {
  const r = rng(seed);
  const pts = [];
  const n = Math.round(22 * turns);
  const start = r() * Math.PI * 2;
  for (let i = 0; i <= n; i++) {
    const t = start + (i / 22) * Math.PI * 2;
    const k = 1 + (r() - 0.5) * 0.06 + (i / n) * 0.05;
    pts.push([cx + Math.cos(t) * rx * k + (r() - 0.5) * amp, cy + Math.sin(t) * ry * k + (r() - 0.5) * amp]);
  }
  return smooth(pts);
}

// Hand-drawn arrow: wobbly curve via control point + two-stroke head.
export function sketchArrow(x1, y1, x2, y2, bend = 0.2, seed = 3, amp = 1.6, head = 22) {
  const mx = (x1 + x2) / 2, my = (y1 + y2) / 2;
  const dx = x2 - x1, dy = y2 - y1;
  const cx = mx - dy * bend, cy = my + dx * bend;
  const pts = [];
  for (let i = 0; i <= 12; i++) {
    const t = i / 12;
    pts.push([(1 - t) ** 2 * x1 + 2 * (1 - t) * t * cx + t * t * x2, (1 - t) ** 2 * y1 + 2 * (1 - t) * t * cy + t * t * y2]);
  }
  const r = rng(seed);
  const body = smooth(pts.map(([x, y], i) => (i === 0 || i === 12 ? [x, y] : [x + (r() - 0.5) * amp * 2, y + (r() - 0.5) * amp * 2])));
  const ang = Math.atan2(y2 - pts[10][1], x2 - pts[10][0]);
  const h1 = [x2 - head * Math.cos(ang - 0.45), y2 - head * Math.sin(ang - 0.45)];
  const h2 = [x2 - head * Math.cos(ang + 0.45), y2 - head * Math.sin(ang + 0.45)];
  const hd = `M${h1[0].toFixed(1)},${h1[1].toFixed(1)} Q${(x2 + (r() - .5) * 3).toFixed(1)},${(y2 + (r() - .5) * 3).toFixed(1)} ${x2},${y2} Q${(x2 + (r() - .5) * 3).toFixed(1)},${(y2 + (r() - .5) * 3).toFixed(1)} ${h2[0].toFixed(1)},${h2[1].toFixed(1)}`;
  return body + " " + hd;
}

// Marker stroke (highlighter) as a filled ragged band from x1 to x2 at baseline y.
export function markerBand(x1, x2, y, h = 26, seed = 5) {
  const r = rng(seed);
  const top = [], bot = [];
  const n = Math.max(4, Math.round((x2 - x1) / 40));
  for (let i = 0; i <= n; i++) {
    const x = x1 + ((x2 - x1) * i) / n;
    const tilt = (i / n) * -5;
    top.push([x + (r() - .5) * 4, y - h / 2 + tilt + (r() - .5) * 5]);
    bot.push([x + (r() - .5) * 4, y + h / 2 + tilt + (r() - .5) * 5]);
  }
  const capL = [x1 - 8, y + (r() - .5) * 4], capR = [x2 + 10, y - 4 + (r() - .5) * 4];
  return smooth([capL, ...top, capR, ...bot.reverse()], true);
}

// ---------- isometric ----------
const C = Math.cos(Math.PI / 6), S = 0.5;
// iso projection: world (x right-down, y left-down, z up) -> screen offset from origin
export const iso = (ox, oy) => (x, y, z = 0) => [ox + (x - y) * C, oy + (x + y) * S - z];
const pt = (p) => `${p[0].toFixed(1)},${p[1].toFixed(1)}`;
export function poly(pts, fill, extra = "") {
  return `<polygon points="${pts.map(pt).join(" ")}" fill="${fill}" ${extra}/>`;
}
// box at world (x,y,z) size (w,d,h) with colours {top,left,right}
export function isoBox(P, x, y, z, w, d, h, col, extra = "") {
  const top = [P(x, y, z + h), P(x + w, y, z + h), P(x + w, y + d, z + h), P(x, y + d, z + h)];
  const left = [P(x, y + d, z), P(x + w, y + d, z), P(x + w, y + d, z + h), P(x, y + d, z + h)];
  const right = [P(x + w, y, z), P(x + w, y + d, z), P(x + w, y + d, z + h), P(x + w, y, z + h)];
  return poly(left, col.left, extra) + poly(right, col.right, extra) + poly(top, col.top, extra);
}
export const isoPt = pt;

// 24x24 stroke icons (lucide-like), drawn at (x,y) with size and colour
export function icon(name, x, y, size, color, sw = 2) {
  const k = size / 24;
  const paths = {
    extract: `<path d="M12 3v12M7 10l5 5 5-5M4 19h16"/>`,
    clean: `<path d="M3 5h18l-7 8v6l-4 2v-8z"/>`,
    validate: `<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/><path d="M8.5 12l2.5 2.5 4.5-5"/>`,
    load: `<ellipse cx="12" cy="5.5" rx="8" ry="3"/><path d="M4 5.5v13c0 1.7 3.6 3 8 3s8-1.3 8-3v-13M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>`,
    clock: `<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>`,
    baton: `<path d="M5 19L19 5"/><circle cx="5" cy="19" r="2"/>`,
  };
  return `<g transform="translate(${x},${y}) scale(${k})" fill="none" stroke="${color}" stroke-width="${sw / k * k}" stroke-linecap="round" stroke-linejoin="round">${paths[name]}</g>`;
}

// HTML span with a marker stroke behind the word ("under" = underline band, "hi" = highlighter)
export function markSpan(word, color, kind = "hi", seed = 4, opacity = 1) {
  const d = kind === "under" ? markerBand(0, 400, 0, 34, seed) : markerBand(0, 400, 0, 70, seed);
  const style = kind === "under"
    ? "left:-10px;bottom:-14px;width:calc(100% + 20px);height:34px"
    : "left:-10px;bottom:4px;width:calc(100% + 16px);height:60%";
  const vb = kind === "under" ? "-12 -22 424 44" : "-12 -40 424 80";
  return `<span style="position:relative;white-space:nowrap;z-index:0">${word}<svg style="position:absolute;z-index:-1;overflow:visible;${style}" viewBox="${vb}" preserveAspectRatio="none"><path d="${d}" fill="${color}" opacity="${opacity}"/></svg></span>`;
}
