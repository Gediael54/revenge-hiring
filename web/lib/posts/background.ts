/**
 * Backgrounds drawn by code, no AI: the same topic always gives the same picture. "shapes" scatters seeded shapes
 * over a gradient in the site's palette; "chart" draws the bars of the most asked skills (the labels are written by
 * the composer, which has the fonts). Used as an option per setting and as the fallback when the AI call fails.
 */
import type { Stat } from "./types";

export const PALETTE = {
  canopy: "#163b2b",
  leaf: "#1f5e3b",
  river: "#2c7a74",
  sun: "#e9c46a",
  paper: "#f2f0e4",
  moss: "#d9ecd3",
  flower: "#fde2c4",
  ink: "#1b2a1e",
};

/** FNV-1a: a stable 32-bit seed from a text. */
export function seedOf(text: string): number {
  let h = 0x811c9dc5;
  for (const c of text) {
    h ^= c.codePointAt(0)!;
    h = Math.imul(h, 0x01000193) >>> 0;
  }
  return h;
}

/** mulberry32: small deterministic random numbers in [0, 1). */
export function random(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const n = (v: number) => Math.round(v * 10) / 10;

function frame(width: number, height: number, body: string): string {
  return (
    `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}">` +
    `<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">` +
    `<stop offset="0" stop-color="${PALETTE.canopy}"/><stop offset="1" stop-color="${PALETTE.leaf}"/></linearGradient></defs>` +
    `<rect width="${width}" height="${height}" fill="url(#g)"/>${body}</svg>`
  );
}

/** Seeded circles, rings, rounded squares and a dot grid, mostly in the upper part (the title box sits below). */
export function shapesSvg(topicKey: string, width: number, height: number): string {
  const rnd = random(seedOf(topicKey));
  const colors = [PALETTE.sun, PALETTE.river, PALETTE.moss, PALETTE.flower, PALETTE.paper];
  const unit = Math.min(width, height);
  const parts: string[] = [];
  const pick = () => colors[Math.floor(rnd() * colors.length)];
  for (let i = 0; i < 14; i++) {
    const x = rnd() * width;
    const y = rnd() * height * 0.62;
    const size = unit * (0.05 + rnd() * 0.18);
    const kind = Math.floor(rnd() * 3);
    const opacity = n(0.35 + rnd() * 0.55);
    if (kind === 0) parts.push(`<circle cx="${n(x)}" cy="${n(y)}" r="${n(size / 2)}" fill="${pick()}" opacity="${opacity}"/>`);
    else if (kind === 1)
      parts.push(
        `<circle cx="${n(x)}" cy="${n(y)}" r="${n(size / 2)}" fill="none" stroke="${pick()}" stroke-width="${n(unit * 0.012)}" opacity="${opacity}"/>`,
      );
    else
      parts.push(
        `<rect x="${n(x - size / 2)}" y="${n(y - size / 2)}" width="${n(size)}" height="${n(size)}" rx="${n(size * 0.22)}" ` +
          `fill="${pick()}" opacity="${opacity}" transform="rotate(${n(rnd() * 40 - 20)} ${n(x)} ${n(y)})"/>`,
      );
  }
  const gap = unit * 0.045;
  const gx = rnd() * width * 0.5;
  const gy = rnd() * height * 0.3;
  for (let r = 0; r < 5; r++)
    for (let c = 0; c < 7; c++)
      parts.push(`<circle cx="${n(gx + c * gap)}" cy="${n(gy + r * gap)}" r="${n(unit * 0.005)}" fill="${PALETTE.paper}" opacity="0.5"/>`);
  return frame(width, height, parts.join(""));
}

export type Bar = { x: number; y: number; width: number; height: number; label: string; share: number; highlight: boolean };

/** Where each bar of the chart goes: one row per skill, in the upper 55% of the picture. */
export function chartLayout(stats: Stat[], highlight: string, width: number, height: number): Bar[] {
  const rows = stats.slice(0, 5);
  const left = width * 0.08;
  const full = width * 0.84;
  const top = height * 0.1;
  const step = (height * 0.45) / Math.max(rows.length, 1);
  return rows.map((s, i) => ({
    x: n(left),
    y: n(top + i * step + step * 0.42),
    width: n(Math.max(full * Math.min(Math.max(s.share, 0), 1), width * 0.02)),
    height: n(step * 0.38),
    label: s.label,
    share: s.share,
    highlight: s.label === highlight,
  }));
}

export function chartSvg(stats: Stat[], highlight: string, width: number, height: number): string {
  const bars = chartLayout(stats, highlight, width, height);
  const track = width * 0.84;
  const body = bars
    .map(
      (b) =>
        `<rect x="${b.x}" y="${b.y}" width="${n(track)}" height="${b.height}" rx="${n(b.height / 2)}" fill="${PALETTE.paper}" opacity="0.14"/>` +
        `<rect x="${b.x}" y="${b.y}" width="${b.width}" height="${b.height}" rx="${n(b.height / 2)}" fill="${b.highlight ? PALETTE.sun : PALETTE.moss}"/>`,
    )
    .join("");
  return frame(width, height, body);
}

/** The code-drawn background for a post, as an SVG picture. */
export function codeBackground(
  style: "shapes" | "chart",
  post: { topic_key: string; topic_label: string; stats: Stat[] },
  width: number,
  height: number,
): string {
  return style === "chart" && post.stats.length
    ? chartSvg(post.stats, post.topic_label, width, height)
    : shapesSvg(post.topic_key, width, height);
}
