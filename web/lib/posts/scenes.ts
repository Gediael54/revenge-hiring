/**
 * Carousel scenes drawn by code, no AI: one flat cartoon per story beat (cover, problem, turn, how, lesson,
 * question) with the same recurring character, in the site's palette. Used when image_settings.source is 'code' and
 * as the fallback when the image model fails, so every slide is usable without AI. The same topic and slide always
 * give the same picture. Drawn on a 1080x1350 board; the lower part stays calm because the caption card covers it.
 */
import { PALETTE, random, seedOf } from "./background";
import type { SlideKind } from "./types";

const W = 1080;
const H = 1350;
const SKIN = "#c68b59";
const HAIR = "#2a1d14";
const DEEP = "#123d27";
const LINE = 6;

const n = (v: number) => Math.round(v * 10) / 10;

type Pose = "baton" | "head" | "up" | "point" | "wave";
type Face = "smile" | "worried" | "wow";
type Pt = [number, number];

function arm(points: Pt[]): string {
  const d = points.map(([x, y], i) => `${i ? "L" : "M"}${x} ${y}`).join(" ");
  const [hx, hy] = points[points.length - 1];
  return (
    `<path d="${d}" fill="none" stroke="${PALETTE.ink}" stroke-width="42" stroke-linecap="round" stroke-linejoin="round"/>` +
    `<path d="${d}" fill="none" stroke="${PALETTE.river}" stroke-width="30" stroke-linecap="round" stroke-linejoin="round"/>` +
    `<circle cx="${hx}" cy="${hy}" r="18" fill="${SKIN}" stroke="${PALETTE.ink}" stroke-width="5"/>`
  );
}

const ARMS: Record<Pose, [Pt[], Pt[]]> = {
  baton: [
    [[-58, -280], [-104, -222], [-66, -186]],
    [[58, -280], [122, -330], [150, -410]],
  ],
  head: [
    [[-58, -280], [-124, -338], [-70, -420]],
    [[58, -280], [124, -338], [70, -420]],
  ],
  up: [
    [[-58, -280], [-112, -362], [-124, -452]],
    [[58, -280], [112, -362], [124, -452]],
  ],
  point: [
    [[-58, -280], [-82, -212], [-80, -150]],
    [[58, -280], [128, -298], [204, -318]],
  ],
  wave: [
    [[-58, -280], [-122, -342], [-132, -432]],
    [[58, -280], [82, -212], [80, -150]],
  ],
};

function mouth(face: Face): string {
  if (face === "wow") return `<ellipse cx="0" cy="-330" rx="11" ry="14" fill="${PALETTE.ink}"/>`;
  const d = face === "smile" ? "M-22 -336 Q0 -314 22 -336" : "M-18 -326 Q0 -342 18 -326";
  return `<path d="${d}" fill="none" stroke="${PALETTE.ink}" stroke-width="5" stroke-linecap="round"/>`;
}

/**
 * The recurring character: a young data engineer with curly hair, round glasses, a yellow scarf and a teal jacket.
 * (x, y) is where the feet touch the ground; the figure is about 450 units tall at scale 1.
 */
export function character(x: number, y: number, pose: Pose, face: Face, scale = 1): string {
  const [left, right] = ARMS[pose];
  const hair = [
    [-52, -418, 28],
    [-22, -440, 31],
    [14, -442, 31],
    [48, -420, 28],
    [-66, -390, 19],
    [66, -390, 19],
  ]
    .map(([cx, cy, r]) => `<circle cx="${cx}" cy="${cy}" r="${r}" fill="${HAIR}"/>`)
    .join("");
  const baton =
    pose === "baton" ? `<path d="M150 -410 L214 -476" stroke="${PALETTE.paper}" stroke-width="9" stroke-linecap="round"/>` : "";
  const sweat =
    face === "worried"
      ? `<path d="M58 -352 Q46 -328 58 -318 Q70 -328 58 -352 Z" fill="${PALETTE.moss}" stroke="${PALETTE.ink}" stroke-width="4"/>`
      : "";
  return (
    `<g transform="translate(${n(x)} ${n(y)}) scale(${scale})">` +
    `<ellipse cx="0" cy="4" rx="96" ry="16" fill="${DEEP}" opacity="0.55"/>` +
    `<rect x="-40" y="-150" width="32" height="146" rx="12" fill="${PALETTE.ink}"/>` +
    `<rect x="8" y="-150" width="32" height="146" rx="12" fill="${PALETTE.ink}"/>` +
    `<ellipse cx="-30" cy="-4" rx="30" ry="13" fill="${PALETTE.ink}"/><ellipse cx="30" cy="-4" rx="30" ry="13" fill="${PALETTE.ink}"/>` +
    arm(left) +
    `<rect x="-62" y="-300" width="124" height="166" rx="40" fill="${PALETTE.river}" stroke="${PALETTE.ink}" stroke-width="${LINE}"/>` +
    `<path d="M0 -296 L0 -150" stroke="${PALETTE.ink}" stroke-width="4" opacity="0.5"/>` +
    arm(right) +
    `<rect x="-52" y="-314" width="104" height="34" rx="16" fill="${PALETTE.sun}" stroke="${PALETTE.ink}" stroke-width="5"/>` +
    `<rect x="14" y="-292" width="28" height="74" rx="10" fill="${PALETTE.sun}" stroke="${PALETTE.ink}" stroke-width="5"/>` +
    `<circle cx="0" cy="-376" r="70" fill="${SKIN}" stroke="${PALETTE.ink}" stroke-width="${LINE}"/>` +
    hair +
    `<circle cx="-27" cy="-372" r="19" fill="${PALETTE.paper}" fill-opacity="0.35" stroke="${PALETTE.ink}" stroke-width="5"/>` +
    `<circle cx="27" cy="-372" r="19" fill="${PALETTE.paper}" fill-opacity="0.35" stroke="${PALETTE.ink}" stroke-width="5"/>` +
    `<path d="M-8 -374 L8 -374" stroke="${PALETTE.ink}" stroke-width="5"/>` +
    `<circle cx="-27" cy="-371" r="5" fill="${PALETTE.ink}"/><circle cx="27" cy="-371" r="5" fill="${PALETTE.ink}"/>` +
    mouth(face) +
    sweat +
    baton +
    `</g>`
  );
}

/** A data block: a rounded square with three row marks (shapes only, no letters). */
export function block(x: number, y: number, size: number, fill: string, rotate = 0): string {
  const r = n(size * 0.18);
  const bar = (i: number, w: number) =>
    `<rect x="${n(x - size * 0.3)}" y="${n(y - size * 0.22 + i * size * 0.2)}" width="${n(size * w)}" height="${n(size * 0.08)}" rx="${n(size * 0.04)}" fill="${PALETTE.ink}" opacity="0.55"/>`;
  return (
    `<g transform="rotate(${n(rotate)} ${n(x)} ${n(y)})">` +
    `<rect x="${n(x - size / 2)}" y="${n(y - size / 2)}" width="${n(size)}" height="${n(size)}" rx="${r}" fill="${fill}" stroke="${PALETTE.ink}" stroke-width="${LINE}"/>` +
    bar(0, 0.6) +
    bar(1, 0.42) +
    bar(2, 0.52) +
    `</g>`
  );
}

/** An arrow from a to b, optionally bent through c, with a drawn head (no SVG markers). */
export function arrow(a: Pt, b: Pt, color: string, width = 8, c?: Pt): string {
  const d = c ? `M${n(a[0])} ${n(a[1])} Q${n(c[0])} ${n(c[1])} ${n(b[0])} ${n(b[1])}` : `M${n(a[0])} ${n(a[1])} L${n(b[0])} ${n(b[1])}`;
  const from = c ?? a;
  const angle = Math.atan2(b[1] - from[1], b[0] - from[0]);
  const len = width * 3.2;
  const p = (da: number): string => `${n(b[0] - len * Math.cos(angle + da))},${n(b[1] - len * Math.sin(angle + da))}`;
  return (
    `<path d="${d}" fill="none" stroke="${color}" stroke-width="${width}" stroke-linecap="round"/>` +
    `<polygon points="${n(b[0])},${n(b[1])} ${p(0.45)} ${p(-0.45)}" fill="${color}"/>`
  );
}

function check(x: number, y: number, size: number, color: string): string {
  return `<path d="M${n(x - size * 0.4)} ${n(y)} L${n(x - size * 0.1)} ${n(y + size * 0.3)} L${n(x + size * 0.45)} ${n(y - size * 0.35)}" fill="none" stroke="${color}" stroke-width="${n(size * 0.16)}" stroke-linecap="round" stroke-linejoin="round"/>`;
}

function sparkle(x: number, y: number, r: number, color: string, opacity: number): string {
  const k = r * 0.28;
  return `<path d="M${n(x)} ${n(y - r)} Q${n(x + k)} ${n(y - k)} ${n(x + r)} ${n(y)} Q${n(x + k)} ${n(y + k)} ${n(x)} ${n(y + r)} Q${n(x - k)} ${n(y + k)} ${n(x - r)} ${n(y)} Q${n(x - k)} ${n(y - k)} ${n(x)} ${n(y - r)} Z" fill="${color}" opacity="${opacity}"/>`;
}

/** Seeded sparkles and dots in the upper part: the only thing that changes between topics. */
function decor(seed: string, count = 9): string {
  const rnd = random(seedOf(seed));
  const out: string[] = [];
  for (let i = 0; i < count; i++) {
    const x = 40 + rnd() * (W - 80);
    const y = 40 + rnd() * 620;
    out.push(
      i % 3 === 0
        ? `<circle cx="${n(x)}" cy="${n(y)}" r="${n(5 + rnd() * 6)}" fill="${PALETTE.paper}" opacity="0.35"/>`
        : sparkle(x, y, 12 + rnd() * 16, i % 2 ? PALETTE.sun : PALETTE.moss, n(0.35 + rnd() * 0.4)),
    );
  }
  return out.join("");
}

const FLOOR = `<ellipse cx="540" cy="860" rx="600" ry="80" fill="${DEEP}" opacity="0.6"/>`;

function cover(seed: string): string {
  const fills = [PALETTE.moss, PALETTE.flower, PALETTE.paper, PALETTE.sun, PALETTE.moss, PALETTE.flower];
  const spots: Pt[] = [
    [170, 470],
    [230, 270],
    [400, 140],
    [680, 140],
    [850, 270],
    [910, 470],
  ];
  const tip: Pt = [540 + 214, 830 - 476];
  return (
    FLOOR +
    `<path d="M470 0 L610 0 L880 840 A340 46 0 0 1 200 840 Z" fill="${PALETTE.sun}" opacity="0.13"/>` +
    decor(seed) +
    spots
      .map(([x, y]) => `<path d="M${tip[0]} ${tip[1]} Q${n((tip[0] + x) / 2)} ${n(Math.min(tip[1], y) - 60)} ${x} ${y}" fill="none" stroke="${PALETTE.paper}" stroke-width="4" stroke-dasharray="4 14" stroke-linecap="round" opacity="0.7"/>`)
      .join("") +
    spots.map(([x, y], i) => block(x, y, 112, fills[i], (i - 2.5) * 6)).join("") +
    character(540, 830, "baton", "smile")
  );
}

function problem(seed: string): string {
  const rnd = random(seedOf(`${seed}:chaos`));
  const fills = [PALETTE.moss, PALETTE.flower, PALETTE.paper, PALETTE.sun];
  const spots: Pt[] = [
    [130, 300],
    [250, 560],
    [170, 720],
    [880, 330],
    [950, 600],
    [800, 740],
    [700, 180],
  ];
  const cloud = [
    [300, 170, 62],
    [370, 140, 74],
    [450, 168, 60],
    [240, 196, 44],
    [500, 200, 40],
  ]
    .map(([x, y, r]) => `<circle cx="${x}" cy="${y}" r="${r}" fill="#5f7d6e"/>`)
    .join("");
  return (
    FLOOR +
    decor(seed, 5) +
    cloud +
    `<rect x="230" y="168" width="300" height="70" rx="35" fill="#5f7d6e"/>` +
    `<polygon points="372,236 330,330 372,322 346,410 424,296 382,304 410,236" fill="${PALETTE.sun}" stroke="${PALETTE.ink}" stroke-width="5" stroke-linejoin="round"/>` +
    arrow([120, 420], [960, 470], PALETTE.flower, 8, [520, 120]) +
    arrow([980, 230], [140, 610], PALETTE.sun, 8, [560, 700]) +
    arrow([620, 90], [990, 760], PALETTE.flower, 7, [420, 520]) +
    arrow([90, 640], [760, 260], PALETTE.moss, 7, [300, 160]) +
    spots.map(([x, y], i) => block(x, y, 96 + rnd() * 30, fills[i % fills.length], rnd() * 70 - 35)).join("") +
    character(540, 850, "head", "worried")
  );
}

function turn(seed: string): string {
  const rays = [0, 1, 2, 4, 5, 6, 7, 8, 9, 10, 11].map((i) => {
    const a = (i / 12) * Math.PI * 2;
    const p = (r: number) => `${n(540 + r * Math.cos(a))} ${n(250 + r * Math.sin(a))}`;
    return `<path d="M${p(125)} L${p(185)}" stroke="${PALETTE.sun}" stroke-width="12" stroke-linecap="round"/>`;
  }).join("");
  const grid = (x0: number, fills: string[]) =>
    [0, 1, 2, 3].map((i) => block(x0 + (i % 2) * 130, 520 + Math.floor(i / 2) * 130, 104, fills[i])).join("");
  return (
    FLOOR +
    decor(seed, 6) +
    `<circle cx="540" cy="250" r="200" fill="${PALETTE.sun}" opacity="0.16"/>` +
    rays +
    `<circle cx="540" cy="240" r="96" fill="${PALETTE.sun}" stroke="${PALETTE.ink}" stroke-width="${LINE}"/>` +
    `<path d="M510 270 L525 246 L540 270 L555 246 L570 270" fill="none" stroke="${PALETTE.ink}" stroke-width="5" stroke-linejoin="round" opacity="0.6"/>` +
    `<rect x="498" y="326" width="84" height="24" rx="8" fill="${PALETTE.paper}" stroke="${PALETTE.ink}" stroke-width="5"/>` +
    `<rect x="508" y="348" width="64" height="22" rx="8" fill="${PALETTE.paper}" stroke="${PALETTE.ink}" stroke-width="5"/>` +
    grid(120, [PALETTE.moss, PALETTE.paper, PALETTE.flower, PALETTE.moss]) +
    grid(830, [PALETTE.flower, PALETTE.moss, PALETTE.paper, PALETTE.sun]) +
    character(540, 860, "up", "wow", 0.9)
  );
}

function howFlow(seed: string): string {
  const nodes: Record<string, Pt> = { a: [430, 450], b: [610, 270], c: [610, 630], d: [770, 450], e: [970, 450] };
  const edges: [string, string][] = [
    ["a", "b"],
    ["a", "c"],
    ["b", "d"],
    ["c", "d"],
    ["d", "e"],
  ];
  const fills = [PALETTE.moss, PALETTE.paper, PALETTE.flower, PALETTE.sun, PALETTE.moss];
  const gap = 66;
  const edge = ([from, to]: [string, string]) => {
    const [a, b] = [nodes[from], nodes[to]];
    const len = Math.hypot(b[0] - a[0], b[1] - a[1]);
    const ux = (b[0] - a[0]) / len;
    const uy = (b[1] - a[1]) / len;
    return arrow([a[0] + ux * gap, a[1] + uy * gap], [b[0] - ux * gap, b[1] - uy * gap], PALETTE.paper, 7);
  };
  return (
    FLOOR +
    decor(seed, 5) +
    `<rect x="340" y="150" width="700" height="600" rx="40" fill="${DEEP}" opacity="0.55"/>` +
    edges.map(edge).join("") +
    Object.values(nodes)
      .map(([x, y], i) => block(x, y, 104, fills[i]))
      .join("") +
    character(190, 850, "point", "smile", 0.9)
  );
}

function howSchedule(seed: string): string {
  const ticks = Array.from({ length: 12 }, (_, i) => {
    const a = (i / 12) * Math.PI * 2;
    const p = (r: number) => `${n(730 + r * Math.cos(a))} ${n(300 + r * Math.sin(a))}`;
    return `<path d="M${p(118)} L${p(136)}" stroke="${PALETTE.ink}" stroke-width="6" stroke-linecap="round"/>`;
  }).join("");
  const days = [0, 1, 2, 3, 4]
    .map((i) => {
      const x = 450 + i * 128;
      const today = i === 4;
      return (
        `<rect x="${x - 52}" y="560" width="104" height="104" rx="18" fill="${today ? PALETTE.sun : PALETTE.moss}" stroke="${PALETTE.ink}" stroke-width="${LINE}"/>` +
        (today ? `<circle cx="${x}" cy="612" r="16" fill="${PALETTE.ink}"/>` : check(x, 612, 56, PALETTE.leaf))
      );
    })
    .join("");
  return (
    FLOOR +
    decor(seed, 5) +
    `<path d="M560 160 A190 190 0 0 1 920 250" fill="none" stroke="${PALETTE.sun}" stroke-width="10" stroke-linecap="round" opacity="0.8"/>` +
    arrow([905, 205], [930, 290], PALETTE.sun, 10) +
    `<circle cx="730" cy="300" r="150" fill="${PALETTE.paper}" stroke="${PALETTE.ink}" stroke-width="8"/>` +
    ticks +
    `<path d="M730 300 L730 200" stroke="${PALETTE.ink}" stroke-width="12" stroke-linecap="round"/>` +
    `<path d="M730 300 L800 340" stroke="${PALETTE.leaf}" stroke-width="12" stroke-linecap="round"/>` +
    `<circle cx="730" cy="300" r="14" fill="${PALETTE.ink}"/>` +
    days +
    character(190, 850, "point", "smile", 0.9)
  );
}

function howWatch(seed: string): string {
  const rows = [0, 1, 2, 3]
    .map((i) => {
      const y = 290 + i * 115;
      const retry = i === 1;
      const icon = retry
        ? `<circle cx="470" cy="${y}" r="34" fill="${PALETTE.sun}" stroke="${PALETTE.ink}" stroke-width="5"/>` +
          `<path d="M452 ${y - 8} A20 20 0 1 1 456 ${y + 14}" fill="none" stroke="${PALETTE.ink}" stroke-width="6" stroke-linecap="round"/>` +
          `<polygon points="440,${y - 18} 462,${y - 18} 450,${y}" fill="${PALETTE.ink}"/>`
        : `<circle cx="470" cy="${y}" r="34" fill="${PALETTE.moss}" stroke="${PALETTE.ink}" stroke-width="5"/>` + check(470, y, 36, PALETTE.leaf);
      const width = [360, 300, 400, 260][i];
      return icon + `<rect x="530" y="${y - 16}" width="${width}" height="32" rx="16" fill="${retry ? PALETTE.flower : PALETTE.moss}"/>`;
    })
    .join("");
  return (
    FLOOR +
    decor(seed, 5) +
    `<rect x="380" y="150" width="620" height="560" rx="36" fill="${PALETTE.paper}" stroke="${PALETTE.ink}" stroke-width="8"/>` +
    `<rect x="380" y="150" width="620" height="60" rx="30" fill="${PALETTE.leaf}" stroke="${PALETTE.ink}" stroke-width="8"/>` +
    [0, 1, 2].map((i) => `<circle cx="${420 + i * 34}" cy="180" r="10" fill="${[PALETTE.flower, PALETTE.sun, PALETTE.moss][i]}"/>`).join("") +
    rows +
    `<rect x="660" y="710" width="60" height="70" fill="${PALETTE.ink}"/><rect x="580" y="770" width="220" height="24" rx="12" fill="${PALETTE.ink}"/>` +
    character(190, 850, "point", "smile", 0.9)
  );
}

function lesson(seed: string): string {
  const fills = [PALETTE.moss, PALETTE.flower, PALETTE.paper, PALETTE.sun];
  const steps = [0, 1, 2, 3]
    .map((i) => {
      const h = 110 * (i + 1);
      return (
        `<rect x="${170 + i * 180}" y="${860 - h}" width="180" height="${h}" rx="16" fill="${fills[i]}" stroke="${PALETTE.ink}" stroke-width="${LINE}"/>` +
        `<rect x="${200 + i * 180}" y="${884 - h}" width="120" height="14" rx="7" fill="${PALETTE.ink}" opacity="0.35"/>`
      );
    })
    .join("");
  return (
    FLOOR +
    decor(seed, 10) +
    steps +
    `<path d="M630 530 L630 360" stroke="${PALETTE.ink}" stroke-width="10" stroke-linecap="round"/>` +
    `<polygon points="630,362 630,450 540,406" fill="${PALETTE.sun}" stroke="${PALETTE.ink}" stroke-width="5" stroke-linejoin="round"/>` +
    sparkle(960, 200, 34, PALETTE.sun, 0.9) +
    sparkle(1010, 330, 20, PALETTE.paper, 0.8) +
    character(800, 420, "up", "smile", 0.72)
  );
}

function question(seed: string): string {
  return (
    FLOOR +
    decor(seed, 6) +
    // the bubble and its tail are one outline, so no seam where they meet
    `<path d="M488 140 H952 A48 48 0 0 1 1000 188 V432 A48 48 0 0 1 952 480 H560 L392 560 L500 480 H488 A48 48 0 0 1 440 432 V188 A48 48 0 0 1 488 140 Z" fill="${PALETTE.paper}" stroke="${PALETTE.ink}" stroke-width="8" stroke-linejoin="round"/>` +
    [0, 1, 2].map((i) => `<circle cx="${620 + i * 100}" cy="310" r="26" fill="${i === 1 ? PALETTE.sun : PALETTE.leaf}" stroke="${PALETTE.ink}" stroke-width="5"/>`).join("") +
    block(860, 690, 96, PALETTE.moss, 10) +
    block(980, 610, 76, PALETTE.flower, -12) +
    block(720, 760, 70, PALETTE.sun, 6) +
    character(290, 850, "wave", "smile", 0.95)
  );
}

const SCENES: Record<Exclude<SlideKind, "how">, (seed: string) => string> = { cover, problem, turn, lesson, question };
const HOW = [howFlow, howSchedule, howWatch];

/**
 * The scene of one slide as an SVG of the given size (cropped from the 1080x1350 board when the size differs).
 * `step` tells the "how" slides apart: the 1st is a flow, the 2nd a schedule, the 3rd monitoring.
 */
export function sceneSvg(kind: SlideKind, step: number, topicKey: string, width: number, height: number): string {
  const seed = `${topicKey}:${kind}:${step}`;
  const body = kind === "how" ? HOW[step % HOW.length](seed) : SCENES[kind](seed);
  return (
    `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid slice">` +
    `<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">` +
    `<stop offset="0" stop-color="${PALETTE.canopy}"/><stop offset="1" stop-color="${PALETTE.leaf}"/></linearGradient></defs>` +
    `<rect width="${W}" height="${H}" fill="url(#g)"/>${body}</svg>`
  );
}

/** For each slide, its position among the "how" slides (0 for the first "how", 1 for the next...), else 0. */
export function howSteps(kinds: SlideKind[]): number[] {
  let seen = 0;
  return kinds.map((k) => (k === "how" ? seen++ : 0));
}
