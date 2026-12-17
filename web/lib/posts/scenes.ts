/**
 * Carousel scenes drawn by code, no AI: one editorial illustration per story beat (cover, problem, turn, three "how"
 * scenes, lesson, question) with the same recurring character and a second recurring cast, the little data-block
 * creatures that carry the story. The look is the carousel's own (lib/posts/theme.ts): a light, warm sky per slide,
 * a ground plane, soft shadows and dot / hatch textures. Used when image_settings.source is 'code' and as the
 * fallback when the image model fails. The same topic and slide always give the same picture. Drawn on a 1080x1350
 * board; the key elements stay above y = 900 because the caption card covers the lower part.
 */
import { random, seedOf } from "./background";
import { DEFAULT_THEME, sceneName, type CaptionLayout, type CarouselTheme, type SceneName, type Tone } from "./theme";
import type { SlideKind } from "./types";

const W = 1080;
const H = 1350;
const LINE = 6;
/** How far the ground runs past the board's edges. */
const BLEED = 700;

const n = (v: number) => Math.round(v * 10) / 10;

export type Pt = [number, number];
type Pose = "baton" | "head" | "up" | "point" | "wave" | "phone";
type Face = "smile" | "worried" | "wow" | "grin";
/** happy, proud (eyes closed with joy), dizzy (x eyes), wow, up (looking up), plain (no face: a block in a pile). */
export type Mood = "happy" | "proud" | "dizzy" | "wow" | "up" | "plain";

/**
 * What every scene gets: the theme, the slide's tones, a seed for the small random details, the block colors, where
 * the caption goes (the theme's caption_layout) and whether the last slide carries the cheat-sheet board.
 */
type Ctx = { t: CarouselTheme; tone: Tone; seed: string; pal: string[]; mode: CaptionLayout; sheet: boolean };

// ---------------------------------------------------------------- where the text goes (integrated layout)

/** A rectangle on the 1080x1350 board. */
export type Box = { x: number; y: number; w: number; h: number };
/** A real-term label: `at` is the object it names in the drawing, `tag` the center of the label (board units). */
export type Pin = { at: Pt; tag: Pt };
/**
 * Where the composer puts things on a slide, in board units (1080x1350): `text` is the calm area of the caption;
 * `mouth` (speech slides) is where the bubble's tail points and the bubble sits at the bottom of `text`; `pins` are
 * the label slots in order (the main object, the data blocks, the character); `sheet` is the board of the
 * "metáfora → termo real" cheat-sheet; `hint` the center of the cover's swipe cue; `haze` lays a soft light veil
 * behind the caption, for backgrounds whose colors the code does not know (AI).
 */
export type SceneLayout = { text: Box; mouth: Pt | null; pins: Pin[]; sheet: Box | null; hint: Pt | null; haze: boolean };

/** A scene drawn smaller and lower: board point p goes to (dx + p.x * s, dy + p.y * s). */
type Frame = { s: number; dx: number; dy: number };
const stage = (s: number, top: number): Frame => ({ s, dx: n(540 * (1 - s)), dy: top });

/**
 * The integrated frames: each scene shrinks into the lower part of the board, so the sky above it is calm room for
 * the caption. Turn and question are drawn for the integrated layout directly (the character talks), so no frame.
 */
const FRAMES = {
  cover: stage(0.74, 548),
  problem: stage(0.8, 470),
  flow: stage(0.8, 470),
  schedule: stage(0.8, 478),
  watch: stage(0.8, 470),
  lesson: stage(0.8, 520),
} satisfies Partial<Record<SceneName, Frame>>;

const place = (f: Frame, [x, y]: Pt): Pt => [n(f.dx + x * f.s), n(f.dy + y * f.s)];
const framed = (f: Frame, svg: string) => `<g transform="translate(${f.dx} ${f.dy}) scale(${f.s})">${svg}</g>`;

const path = (d: string, stroke: string, width: number, extra = "") =>
  `<path d="${d}" fill="none" stroke="${stroke}" stroke-width="${width}" stroke-linecap="round" stroke-linejoin="round"${extra}/>`;

const poly = (pts: Pt[]) => pts.map(([x, y]) => `${n(x)},${n(y)}`).join(" ");

// ---------------------------------------------------------------- the recurring character

const ARMS: Record<Pose, [Pt[], Pt[]]> = {
  baton: [
    [[-56, -290], [-104, -228], [-66, -186]],
    [[56, -290], [124, -332], [154, -412]],
  ],
  head: [
    [[-56, -290], [-124, -340], [-74, -424]],
    [[56, -290], [124, -340], [74, -424]],
  ],
  up: [
    [[-56, -290], [-112, -366], [-124, -456]],
    [[56, -290], [112, -366], [124, -456]],
  ],
  point: [
    [[-56, -290], [-82, -220], [-80, -160]],
    [[56, -290], [132, -306], [208, -334]],
  ],
  wave: [
    [[-56, -290], [-122, -346], [-132, -436]],
    [[56, -290], [82, -220], [80, -160]],
  ],
  phone: [
    [[-56, -290], [-82, -220], [-80, -160]],
    [[56, -290], [120, -238], [104, -324]],
  ],
};

function brows(face: Face, ink: string): string {
  const d =
    face === "worried"
      ? "M-46 -404 L-16 -416 M46 -404 L16 -416"
      : face === "wow"
        ? "M-44 -420 Q-28 -432 -12 -422 M44 -420 Q28 -432 12 -422"
        : "M-44 -410 Q-28 -420 -12 -412 M44 -410 Q28 -420 12 -412";
  return path(d, ink, 6);
}

function mouth(face: Face, t: CarouselTheme): string {
  if (face === "wow") return `<ellipse cx="0" cy="-336" rx="12" ry="15" fill="${t.ink}"/>`;
  if (face === "grin")
    return `<path d="M-26 -346 Q0 -346 26 -346 Q24 -316 0 -314 Q-24 -316 -26 -346 Z" fill="${t.ink}"/>` + `<path d="M-12 -322 Q0 -330 12 -322 Q6 -315 0 -315 Q-6 -315 -12 -322 Z" fill="${t.bad}"/>`;
  return path(face === "smile" ? "M-24 -344 Q0 -322 24 -344" : "M-20 -334 Q-10 -342 0 -334 Q10 -326 20 -334", t.ink, 6);
}

function limb(t: CarouselTheme, pts: Pt[]): string {
  const d = pts.map(([x, y], i) => `${i ? "L" : "M"}${x} ${y}`).join(" ");
  const [hx, hy] = pts[pts.length - 1];
  return path(d, t.ink, 42) + path(d, t.jacket, 30) + `<circle cx="${hx}" cy="${hy}" r="18" fill="${t.skin}" stroke="${t.ink}" stroke-width="5"/>`;
}

const HAIR: [number, number, number][] = [
  [-58, -424, 26],
  [-32, -450, 30],
  [2, -460, 31],
  [36, -448, 29],
  [62, -422, 25],
  [-74, -394, 17],
  [74, -394, 17],
  [-30, -424, 18],
  [10, -430, 20],
  [44, -420, 15],
];

/**
 * The recurring character: a young data engineer with curly hair, round glasses, a yellow scarf and a teal jacket.
 * (x, y) is where the feet touch the ground; the figure is about 460 units tall at scale 1.
 */
export function character(t: CarouselTheme, x: number, y: number, pose: Pose, face: Face, scale = 1): string {
  const [left, right] = ARMS[pose];
  const arms = limb(t, left) + limb(t, right);
  const hair =
    HAIR.map(([cx, cy, r]) => `<circle cx="${cx}" cy="${cy}" r="${r + 5}" fill="${t.ink}"/>`).join("") +
    HAIR.map(([cx, cy, r]) => `<circle cx="${cx}" cy="${cy}" r="${r}" fill="${t.hair}"/>`).join("");
  const baton = pose === "baton" ? path("M154 -412 L222 -482", t.ink, 13) + path("M154 -412 L222 -482", t.paper, 6) : "";
  const phone =
    pose === "phone"
      ? `<rect x="88" y="-388" width="46" height="78" rx="10" fill="${t.ink}"/><rect x="95" y="-380" width="32" height="56" rx="5" fill="${t.paper}"/>` +
        path("M150 -392 Q162 -372 150 -352 M166 -402 Q184 -372 166 -342", t.ink, 5)
      : "";
  const wave = pose === "wave" ? path("M-176 -452 Q-188 -432 -176 -412 M-196 -466 Q-214 -432 -196 -398", t.ink, 5) : "";
  const sweat =
    face === "worried" ? `<path d="M70 -372 Q56 -346 70 -334 Q84 -346 70 -372 Z" fill="#9fd8ff" stroke="${t.ink}" stroke-width="4"/>` : "";
  const lens = (cx: number) => `<circle cx="${cx}" cy="-380" r="22" fill="${t.paper}" fill-opacity="0.45" stroke="${t.ink}" stroke-width="5"/>`;
  const eye = (cx: number) => `<circle cx="${cx}" cy="-379" r="${face === "wow" ? 7 : 5.5}" fill="${t.ink}"/>`;
  return (
    `<g transform="translate(${n(x)} ${n(y)}) scale(${scale})">` +
    `<ellipse cx="0" cy="4" rx="104" ry="18" fill="${t.ink}" opacity="0.16"/>` +
    `<rect x="-44" y="-166" width="38" height="158" rx="16" fill="${t.pants}" stroke="${t.ink}" stroke-width="5"/>` +
    `<rect x="6" y="-166" width="38" height="158" rx="16" fill="${t.pants}" stroke="${t.ink}" stroke-width="5"/>` +
    `<ellipse cx="-30" cy="-8" rx="36" ry="15" fill="${t.ink}"/><ellipse cx="30" cy="-8" rx="36" ry="15" fill="${t.ink}"/>` +
    `<path d="M-68 -170 L-62 -282 Q-60 -312 -30 -314 L30 -314 Q60 -312 62 -282 L68 -170 Q68 -148 46 -148 L-46 -148 Q-68 -148 -68 -170 Z" fill="${t.jacket}" stroke="${t.ink}" stroke-width="${LINE}"/>` +
    path("M0 -300 L0 -152", t.ink, 4, ` opacity="0.35"`) +
    path("M-40 -200 L-18 -200 M18 -200 L40 -200", t.ink, 4, ` opacity="0.35"`) +
    (pose === "head" ? "" : arms) +
    `<circle cx="-70" cy="-382" r="15" fill="${t.skin}" stroke="${t.ink}" stroke-width="5"/><circle cx="70" cy="-382" r="15" fill="${t.skin}" stroke="${t.ink}" stroke-width="5"/>` +
    `<circle cx="0" cy="-384" r="72" fill="${t.skin}" stroke="${t.ink}" stroke-width="${LINE}"/>` +
    hair +
    `<ellipse cx="-48" cy="-350" rx="12" ry="7" fill="${t.bad}" opacity="0.3"/><ellipse cx="48" cy="-350" rx="12" ry="7" fill="${t.bad}" opacity="0.3"/>` +
    lens(-29) +
    lens(29) +
    path("M-7 -382 Q0 -388 7 -382", t.ink, 5) +
    eye(-29) +
    eye(29) +
    brows(face, t.ink) +
    mouth(face, t) +
    `<rect x="-54" y="-330" width="108" height="36" rx="18" fill="${t.scarf}" stroke="${t.ink}" stroke-width="5"/>` +
    `<path d="M14 -306 L44 -306 L50 -222 L20 -222 Z" fill="${t.scarf}" stroke="${t.ink}" stroke-width="5" stroke-linejoin="round"/>` +
    path("M18 -270 L46 -270 M20 -246 L48 -246", t.ink, 4, ` opacity="0.3"`) +
    (pose === "head" ? arms : "") +
    sweat +
    baton +
    phone +
    wave +
    `</g>`
  );
}

// ---------------------------------------------------------------- the data-block creatures

/**
 * A data block as a small creature: a cube in simple perspective (lit top, shaded side) with a face on the front.
 * (x, y) is the center of the front face; size is its width.
 */
export function bit(t: CarouselTheme, x: number, y: number, size: number, fill: string, mood: Mood = "happy", rotate = 0): string {
  const h = size / 2;
  const d = size * 0.24;
  const w = Math.max(3, n(size * 0.055));
  const top: Pt[] = [
    [x - h, y - h],
    [x - h + d, y - h - d],
    [x + h + d, y - h - d],
    [x + h, y - h],
  ];
  const side: Pt[] = [
    [x + h, y - h],
    [x + h + d, y - h - d],
    [x + h + d, y + h - d],
    [x + h, y + h],
  ];
  const ex = size * 0.19;
  const ey = y - size * 0.06;
  const r = size * 0.075;
  const sw = n(Math.max(2.5, size * 0.045));
  let face = "";
  if (mood === "dizzy") {
    const cross = (cx: number) => `M${n(cx - r)} ${n(ey - r)} L${n(cx + r)} ${n(ey + r)} M${n(cx + r)} ${n(ey - r)} L${n(cx - r)} ${n(ey + r)}`;
    face = path(`${cross(x - ex)} ${cross(x + ex)}`, t.ink, sw) + path(`M${n(x - size * 0.16)} ${n(y + size * 0.2)} q${n(size * 0.08)} ${n(-size * 0.08)} ${n(size * 0.16)} 0 t${n(size * 0.16)} 0`, t.ink, sw);
  } else if (mood === "proud") {
    const arc = (cx: number) => `M${n(cx - r)} ${n(ey + r * 0.4)} Q${n(cx)} ${n(ey - r * 1.2)} ${n(cx + r)} ${n(ey + r * 0.4)}`;
    face = path(`${arc(x - ex)} ${arc(x + ex)}`, t.ink, sw) + `<path d="M${n(x - size * 0.16)} ${n(y + size * 0.1)} Q${n(x)} ${n(y + size * 0.34)} ${n(x + size * 0.16)} ${n(y + size * 0.1)} Z" fill="${t.ink}"/>`;
  } else if (mood !== "plain") {
    const big = mood === "wow" ? 1.35 : 1;
    const look = mood === "up" ? -r * 0.6 : 0;
    const eye = (cx: number) =>
      `<circle cx="${n(cx)}" cy="${n(ey)}" r="${n(r * big)}" fill="${t.ink}"/><circle cx="${n(cx - r * 0.3)}" cy="${n(ey - r * 0.35 + look)}" r="${n(r * 0.38)}" fill="${t.paper}"/>`;
    face =
      eye(x - ex) +
      eye(x + ex) +
      (mood === "wow"
        ? `<ellipse cx="${n(x)}" cy="${n(y + size * 0.2)}" rx="${n(size * 0.07)}" ry="${n(size * 0.09)}" fill="${t.ink}"/>`
        : path(`M${n(x - size * 0.13)} ${n(y + size * 0.13)} Q${n(x)} ${n(y + size * 0.27)} ${n(x + size * 0.13)} ${n(y + size * 0.13)}`, t.ink, sw));
  }
  const cheeks =
    mood === "plain" || mood === "dizzy"
      ? path(`M${n(x - size * 0.3)} ${n(y + size * 0.3)} L${n(x + size * 0.3)} ${n(y + size * 0.3)}`, t.ink, sw, ` opacity="0.25"`)
      : `<circle cx="${n(x - size * 0.31)}" cy="${n(y + size * 0.1)}" r="${n(size * 0.06)}" fill="${t.bad}" opacity="0.35"/><circle cx="${n(x + size * 0.31)}" cy="${n(y + size * 0.1)}" r="${n(size * 0.06)}" fill="${t.bad}" opacity="0.35"/>`;
  const stroke = `stroke="${t.ink}" stroke-width="${w}" stroke-linejoin="round"`;
  return (
    `<g transform="rotate(${n(rotate)} ${n(x)} ${n(y)})">` +
    `<polygon points="${poly(side)}" fill="${fill}" ${stroke}/><polygon points="${poly(side)}" fill="${t.ink}" opacity="0.22"/>` +
    `<polygon points="${poly(top)}" fill="${fill}" ${stroke}/><polygon points="${poly(top)}" fill="${t.paper}" opacity="0.45"/>` +
    `<rect x="${n(x - h)}" y="${n(y - h)}" width="${n(size)}" height="${n(size)}" rx="${n(size * 0.08)}" fill="${fill}" ${stroke}/>` +
    face +
    cheeks +
    `</g>`
  );
}

// ---------------------------------------------------------------- small drawn pieces

/** An arrow from a to b, optionally bent through c, with a drawn head (no SVG markers). */
export function arrow(a: Pt, b: Pt, color: string, width = 8, c?: Pt, dash = ""): string {
  const d = c ? `M${n(a[0])} ${n(a[1])} Q${n(c[0])} ${n(c[1])} ${n(b[0])} ${n(b[1])}` : `M${n(a[0])} ${n(a[1])} L${n(b[0])} ${n(b[1])}`;
  const from = c ?? a;
  const angle = Math.atan2(b[1] - from[1], b[0] - from[0]);
  const len = width * 3.2;
  const p = (da: number): string => `${n(b[0] - len * Math.cos(angle + da))},${n(b[1] - len * Math.sin(angle + da))}`;
  return path(d, color, width, dash ? ` stroke-dasharray="${dash}"` : "") + `<polygon points="${n(b[0])},${n(b[1])} ${p(0.5)} ${p(-0.5)}" fill="${color}" stroke="${color}" stroke-width="${n(width * 0.4)}" stroke-linejoin="round"/>`;
}

/** The digits 1 to 4 drawn as strokes (the slides carry no text); h is the glyph height. */
export function digit(d: number, x: number, y: number, h: number, color: string): string {
  const k = (v: number) => n(v * h);
  const shapes: Record<number, string> = {
    1: `M${k(-0.16)} ${k(-0.28)} L${k(0.06)} ${k(-0.5)} L${k(0.06)} ${k(0.5)}`,
    2: `M${k(-0.27)} ${k(-0.24)} Q${k(-0.24)} ${k(-0.5)} 0 ${k(-0.5)} Q${k(0.28)} ${k(-0.5)} ${k(0.28)} ${k(-0.22)} Q${k(0.28)} 0 ${k(-0.28)} ${k(0.5)} L${k(0.3)} ${k(0.5)}`,
    3: `M${k(-0.26)} ${k(-0.38)} Q${k(0)} ${k(-0.6)} ${k(0.24)} ${k(-0.36)} Q${k(0.34)} ${k(-0.08)} ${k(-0.04)} ${k(-0.02)} Q${k(0.36)} ${k(0.02)} ${k(0.28)} ${k(0.3)} Q${k(0.06)} ${k(0.64)} ${k(-0.28)} ${k(0.38)}`,
    4: `M${k(0.14)} ${k(0.5)} L${k(0.14)} ${k(-0.5)} L${k(-0.3)} ${k(0.18)} L${k(0.32)} ${k(0.18)}`,
  };
  return `<g transform="translate(${n(x)} ${n(y)})">${path(shapes[d], color, n(h * 0.17))}</g>`;
}

/** A round badge with a step number, so the order of a flow reads without text. */
function badge(c: Ctx, x: number, y: number, num: number, r = 32): string {
  return `<circle cx="${n(x)}" cy="${n(y)}" r="${r}" fill="${c.tone.accent}" stroke="${c.t.ink}" stroke-width="5"/>` + digit(num, x, y, r * 1.05, c.t.paper);
}

function check(x: number, y: number, size: number, color: string): string {
  return path(`M${n(x - size * 0.38)} ${n(y + size * 0.02)} L${n(x - size * 0.1)} ${n(y + size * 0.3)} L${n(x + size * 0.42)} ${n(y - size * 0.32)}`, color, n(size * 0.17));
}

/** A green disc with a check (done) or a red disc with an x (failed). */
function mark(t: CarouselTheme, x: number, y: number, r: number, ok: boolean): string {
  const s = r * 0.62;
  const icon = ok ? check(x, y, r * 1.1, t.paper) : path(`M${n(x - s)} ${n(y - s)} L${n(x + s)} ${n(y + s)} M${n(x + s)} ${n(y - s)} L${n(x - s)} ${n(y + s)}`, t.paper, n(r * 0.2));
  return `<circle cx="${n(x)}" cy="${n(y)}" r="${r}" fill="${ok ? t.good : t.bad}" stroke="${t.ink}" stroke-width="5"/>` + icon;
}

function sparkle(x: number, y: number, r: number, color: string, opacity = 1): string {
  const k = r * 0.28;
  return `<path d="M${n(x)} ${n(y - r)} Q${n(x + k)} ${n(y - k)} ${n(x + r)} ${n(y)} Q${n(x + k)} ${n(y + k)} ${n(x)} ${n(y + r)} Q${n(x - k)} ${n(y + k)} ${n(x - r)} ${n(y)} Q${n(x - k)} ${n(y - k)} ${n(x)} ${n(y - r)} Z" fill="${color}" opacity="${opacity}"/>`;
}

/** A spiky star where something hits. */
function burst(x: number, y: number, r: number, fill: string, ink: string): string {
  const pts: Pt[] = Array.from({ length: 16 }, (_, i) => {
    const a = (i / 16) * Math.PI * 2;
    const rr = i % 2 ? r * 0.55 : r;
    return [x + rr * Math.cos(a), y + rr * Math.sin(a)];
  });
  return `<polygon points="${poly(pts)}" fill="${fill}" stroke="${ink}" stroke-width="5" stroke-linejoin="round"/>`;
}

/** Speed lines behind something moving towards +x (dir 1) or -x (dir -1). */
function speed(x: number, y: number, len: number, color: string, dir = 1): string {
  return [-1, 0, 1]
    .map((i) => {
      const x0 = x - dir * (Math.abs(i) * len * 0.3);
      return path(`M${n(x0)} ${n(y + i * 18)} L${n(x0 - dir * len * (i ? 0.6 : 1))} ${n(y + i * 18)}`, color, 7);
    })
    .join("");
}

/** A music note (the conductor's world). */
function note(x: number, y: number, s: number, fill: string, ink: string): string {
  return (
    `<ellipse cx="${n(x)}" cy="${n(y)}" rx="${n(s * 0.32)}" ry="${n(s * 0.24)}" transform="rotate(-20 ${n(x)} ${n(y)})" fill="${fill}" stroke="${ink}" stroke-width="4"/>` +
    path(`M${n(x + s * 0.28)} ${n(y - s * 0.08)} L${n(x + s * 0.28)} ${n(y - s)} Q${n(x + s * 0.7)} ${n(y - s * 0.8)} ${n(x + s * 0.62)} ${n(y - s * 0.45)}`, ink, 5)
  );
}

/** Seeded sparkles, dots and a dotted blob in the sky: what changes from one topic to another. */
function decor(c: Ctx, count: number, top: number): string {
  const rnd = random(seedOf(c.seed));
  const out: string[] = [];
  const bx = 120 + rnd() * 840;
  const by = 120 + rnd() * 260;
  out.push(`<circle cx="${n(bx)}" cy="${n(by)}" r="${n(120 + rnd() * 70)}" fill="url(#dots)"/>`);
  for (let i = 0; i < count; i++) {
    const x = 40 + rnd() * (W - 80);
    const y = 40 + rnd() * top;
    out.push(
      i % 3 === 0
        ? `<circle cx="${n(x)}" cy="${n(y)}" r="${n(5 + rnd() * 5)}" fill="${c.t.paper}" opacity="0.9"/>`
        : sparkle(x, y, 12 + rnd() * 12, i % 2 ? c.t.paper : c.tone.accent, n(0.5 + rnd() * 0.4)),
    );
  }
  return out.join("");
}

/** The ground plane from the horizon down, with soft far hills and a hatch texture. */
function ground(c: Ctx, horizon: number): string {
  // it runs past the board on both sides and below, so a scene drawn smaller (integrated layout) still has ground
  const g = `M${-BLEED} ${horizon} L0 ${horizon} Q${W * 0.3} ${horizon - 26} ${W / 2} ${horizon - 6} T${W} ${horizon - 14} L${W + BLEED} ${horizon - 14} V${H + BLEED} H${-BLEED} Z`;
  return (
    `<path d="M${-BLEED} ${horizon - 30} L0 ${horizon - 30} Q${W * 0.2} ${horizon - 110} ${W * 0.42} ${horizon - 40} Q${W * 0.66} ${horizon - 120} ${W} ${horizon - 50} L${W + BLEED} ${horizon - 50} V${horizon + 40} H${-BLEED} Z" fill="${c.tone.ground}" opacity="0.45"/>` +
    `<path d="${g}" fill="${c.tone.ground}"/><path d="${g}" fill="url(#hatch)"/>`
  );
}

const shadow = (t: CarouselTheme, x: number, y: number, rx: number) =>
  `<ellipse cx="${n(x)}" cy="${n(y)}" rx="${n(rx)}" ry="${n(rx * 0.17)}" fill="${t.ink}" opacity="0.14"/>`;

/** A block standing on the ground at (x, ground y), with its shadow. */
function standing(c: Ctx, x: number, gy: number, size: number, fill: string, mood: Mood, rotate = 0): string {
  return shadow(c.t, x + size * 0.1, gy + 4, size * 0.62) + bit(c.t, x, gy - size / 2, size, fill, mood, rotate);
}

// ---------------------------------------------------------------- the scenes

/** The cover's curtains: a drape on each side down to `bottom` and the scalloped valance on top (`top` is its band). */
function curtains(c: Ctx, bottom: number, top: number, r: number, slim = 1): string {
  const { t, tone } = c;
  const k = bottom / 760;
  const drape = (side: 1 | -1) => {
    const x = (v: number) => n(side === 1 ? v * slim : W - v * slim);
    const d = `M${x(0)} 0 H${x(150)} Q${x(96)} ${n(280 * k)} ${x(150)} ${n(560 * k)} Q${x(168)} ${n(660 * k)} ${x(110)} ${bottom} H${x(0)} Z`;
    return `<path d="${d}" fill="${tone.accent}" stroke="${t.ink}" stroke-width="${LINE}"/>` + path(`M${x(50)} 60 Q${x(30)} ${n(400 * k)} ${x(56)} ${n(740 * k)} M${x(100)} 60 Q${x(70)} ${n(380 * k)} ${x(96)} ${n(740 * k)}`, t.ink, 5, ` opacity="0.25"`);
  };
  const count = Math.round(W / (r * 1.86));
  const step = W / count;
  const valance =
    Array.from({ length: count }, (_, i) => `<circle cx="${n(step / 2 + i * step)}" cy="${top}" r="${r}" fill="${tone.accent}" stroke="${t.ink}" stroke-width="${LINE}"/>`).join("") +
    `<rect x="0" y="0" width="${W}" height="${top}" fill="${tone.accent}"/>`;
  return drape(1) + drape(-1) + valance;
}

const COVER_FEET = 846;
const COVER_SPOTS: [number, number, number, Mood][] = [
  [250, 540, -14, "happy"],
  [262, 330, -8, "wow"],
  [410, 190, -4, "happy"],
  [680, 190, 4, "proud"],
  [838, 310, 8, "happy"],
  [850, 540, 14, "wow"],
];

/** The cover's stage: floor, the blocks floating to the baton like an orchestra, notes and the conductor. */
function coverStage(c: Ctx, beam: boolean): string {
  const { t, pal } = c;
  const horizon = 700;
  const planks = [-3, -2, -1, 0, 1, 2, 3].map((k) => path(`M${540 + k * 60} ${horizon} L${540 + k * 260} ${H}`, t.ink, 4, ` opacity="0.1"`)).join("");
  const tip: Pt = [540 + 222 * 0.96, COVER_FEET - 482 * 0.96];
  return (
    ground(c, horizon) +
    planks +
    (beam ? `<path d="M480 0 L600 0 L860 ${COVER_FEET} A320 52 0 0 1 220 ${COVER_FEET} Z" fill="${t.paper}" opacity="0.4"/>` : "") +
    `<ellipse cx="540" cy="${COVER_FEET}" rx="320" ry="52" fill="${t.paper}" opacity="0.55"/>` +
    decor(c, 5, 420) +
    COVER_SPOTS.map(([x, y]) => path(`M${tip[0]} ${tip[1]} Q${n((tip[0] + x) / 2)} ${n(Math.min(tip[1], y) - 70)} ${x} ${y}`, t.ink, 4, ` stroke-dasharray="2 16" opacity="0.45"`)).join("") +
    note(350, 450, 60, t.scarf, t.ink) +
    note(740, 520, 52, pal[2], t.ink) +
    note(548, 120, 46, pal[3], t.ink) +
    COVER_SPOTS.map(([x, y, r, mood], i) => bit(t, x, y, 104, pal[i % pal.length], mood, r)).join("")
  );
}

/** Cover: the conductor on a stage between curtains, the blocks floating to the baton like an orchestra. */
function cover(c: Ctx): string {
  if (c.mode === "integrated") {
    // the title is the show: it hangs in the spotlight between the curtains, the stage is drawn smaller below it
    const f = FRAMES.cover;
    const [fx, fy] = place(f, [540, COVER_FEET]);
    const beam = `<path d="M470 0 L610 0 L${n(fx + 320 * f.s)} ${fy} A${n(320 * f.s)} ${n(52 * f.s)} 0 0 1 ${n(fx - 320 * f.s)} ${fy} Z" fill="${c.t.paper}" opacity="0.4"/>`;
    return beam + framed(f, coverStage(c, false) + character(c.t, 540, COVER_FEET, "baton", "grin", 0.96)) + curtains(c, 1180, 24, 40, 0.74);
  }
  return coverStage(c, true) + curtains(c, 760, 40, 58) + character(c.t, 540, COVER_FEET, "baton", "grin", 0.96);
}

/** A small alarm clock shaking, its hands at its own time: everybody keeps a different time. */
function alarm(c: Ctx, x: number, y: number, hour: number): string {
  const { t } = c;
  const a = (hour / 12) * Math.PI * 2 - Math.PI / 2;
  return (
    `<circle cx="${x - 40}" cy="${y - 48}" r="18" fill="${t.scarf}" stroke="${t.ink}" stroke-width="5"/><circle cx="${x + 40}" cy="${y - 48}" r="18" fill="${t.scarf}" stroke="${t.ink}" stroke-width="5"/>` +
    `<circle cx="${x}" cy="${y}" r="58" fill="${t.paper}" stroke="${t.ink}" stroke-width="${LINE}"/>` +
    path(`M${x} ${y} L${n(x + 36 * Math.cos(a))} ${n(y + 36 * Math.sin(a))} M${x} ${y} L${x} ${y - 42}`, t.ink, 7) +
    path(`M${x - 84} ${y - 20} L${x - 104} ${y - 30} M${x - 84} ${y + 8} L${x - 108} ${y + 8} M${x + 84} ${y - 20} L${x + 104} ${y - 30} M${x + 84} ${y + 8} L${x + 108} ${y + 8}`, t.ink, 5)
  );
}

/** Problem: a storm, clocks ringing at different times, a tangle of lines and the blocks tumbling, dizzy. */
function problem(c: Ctx): string {
  const { t, pal } = c;
  const horizon = 690;
  const rnd = random(seedOf(`${c.seed}:chaos`));
  const pts: Pt[] = Array.from({ length: 9 }, () => [140 + rnd() * 800, 300 + rnd() * 330]);
  const tangle = `M${n(pts[0][0])} ${n(pts[0][1])}` + pts.slice(1).map(([x, y], i) => ` Q${n(pts[i][0] + (rnd() - 0.5) * 300)} ${n(pts[i][1] + (rnd() - 0.5) * 300)} ${n(x)} ${n(y)}`).join("");
  const cloud = [
    [380, 150, 70],
    [470, 118, 86],
    [570, 146, 72],
    [300, 182, 52],
    [640, 184, 50],
  ]
    .map(([x, y, r]) => `<circle cx="${x}" cy="${y}" r="${r}" fill="${t.pants}"/>`)
    .join("");
  const rain = [330, 400, 470, 540, 610].map((x, i) => path(`M${x} ${250 + (i % 2) * 24} l-18 40`, t.pants, 6, ` opacity="0.55"`)).join("");
  const blocks: [number, number, number, Mood][] = [
    [190, 380, -32, "dizzy"],
    [860, 330, 28, "wow"],
    [330, 560, 48, "dizzy"],
    [760, 560, -40, "dizzy"],
    [930, 520, 18, "wow"],
  ];
  return (
    ground(c, horizon) +
    decor(c, 4, 300) +
    cloud +
    `<rect x="300" y="150" width="340" height="86" rx="43" fill="${t.pants}"/>` +
    rain +
    `<polygon points="476,226 438,322 478,316 452,404 532,290 490,296 514,226" fill="${t.scarf}" stroke="${t.ink}" stroke-width="5" stroke-linejoin="round"/>` +
    alarm(c, 150, 170, 2) +
    alarm(c, 940, 160, 8) +
    path(tangle, t.bad, 7, ` opacity="0.75"`) +
    arrow([130, 470], [420, 640], t.ink, 6, [180, 640]) +
    arrow([960, 430], [700, 640], t.ink, 6, [960, 640]) +
    blocks.map(([x, y, r, mood], i) => path(`M${x - 70} ${y - 60} q-30 30 -10 70`, t.ink, 5, ` opacity="0.4"`) + bit(t, x, y, 98, pal[i % pal.length], mood, r)).join("") +
    burst(200, 760, 76, t.scarf, t.ink) +
    bit(t, 200, 760, 84, pal[3], "dizzy", 180) +
    burst(880, 770, 66, t.scarf, t.ink) +
    bit(t, 880, 764, 76, pal[0], "dizzy", 120) +
    character(t, 540, 872, "head", "worried")
  );
}

/** The idea: a sunburst of wedges behind everything, then the glow, the rays and the lit bulb at (cx, cy). */
function bulb(c: Ctx, cx: number, cy: number): { wedges: string; lamp: string } {
  const { t, tone } = c;
  const wedges = Array.from({ length: 12 }, (_, i) => {
    const a = (i / 12) * Math.PI * 2;
    const b = a + Math.PI / 12;
    return `<polygon points="${cx},${cy} ${n(cx + 1400 * Math.cos(a))},${n(cy + 1400 * Math.sin(a))} ${n(cx + 1400 * Math.cos(b))},${n(cy + 1400 * Math.sin(b))}" fill="${tone.glow}" opacity="0.6"/>`;
  }).join("");
  const rays = Array.from({ length: 10 }, (_, i) => {
    const a = Math.PI + (i / 9) * Math.PI;
    const p = (r: number) => `${n(cx + r * Math.cos(a))} ${n(cy + r * Math.sin(a))}`;
    return path(`M${p(132)} L${p(182)}`, t.ink, 12);
  }).join("");
  const lamp =
    `<circle cx="${cx}" cy="${cy}" r="210" fill="${t.paper}" opacity="0.55"/>` +
    rays +
    `<circle cx="${cx}" cy="${cy}" r="104" fill="${t.scarf}" stroke="${t.ink}" stroke-width="${LINE}"/>` +
    `<path d="M${cx - 60} ${cy - 30} A70 70 0 0 1 ${cx - 10} ${cy - 74}" fill="none" stroke="${t.paper}" stroke-width="14" stroke-linecap="round" opacity="0.8"/>` +
    path(`M${cx - 30} ${cy + 40} L${cx - 22} ${cy + 8} q5 -16 11 0 q5 -16 11 0 q5 -16 11 0 q5 -16 11 0 L${cx + 30} ${cy + 40}`, t.ink, 5, ` opacity="0.6"`) +
    `<rect x="${cx - 46}" y="${cy + 92}" width="92" height="28" rx="10" fill="${t.paper}" stroke="${t.ink}" stroke-width="5"/>` +
    `<rect x="${cx - 36}" y="${cy + 118}" width="72" height="26" rx="10" fill="${t.paper}" stroke="${t.ink}" stroke-width="5"/>`;
  return { wedges, lamp };
}

/** Where the character stands on the speech slides (integrated layout): feet x, feet y and scale. */
const TURN_SPEAKER = { x: 270, y: 1250, s: 1.08 };
const QUESTION_SPEAKER = { x: 236, y: 1262, s: 1.02 };

/** Turn: a lit bulb over a sunburst; the blocks walk in a neat line, in step, towards the character. */
function turn(c: Ctx): string {
  const { t, pal } = c;
  if (c.mode === "integrated") {
    // the character has the idea and says it: the bulb over his head, the bubble (the caption) beside it
    const gy = 1250;
    const light = bulb(c, 240, 470);
    const xs = [610, 730, 850, 970];
    return (
      light.wedges +
      ground(c, 1090) +
      decor(c, 4, 300) +
      light.lamp +
      path(`M40 ${gy + 26} L1040 ${gy + 26}`, t.ink, 5, ` stroke-dasharray="4 18" opacity="0.35"`) +
      speed(xs[xs.length - 1] + 66, gy - 50, 50, t.ink, -1) +
      xs.map((x, i) => standing(c, x, gy, 96, pal[(i + 3) % pal.length], i === 0 ? "wow" : "happy")).join("") +
      standing(c, 84, gy, 78, pal[1], "up", -4) +
      character(t, TURN_SPEAKER.x, TURN_SPEAKER.y, "up", "wow", TURN_SPEAKER.s)
    );
  }
  const horizon = 690;
  const light = bulb(c, 540, 250);
  const line = (xs: number[], dir: 1 | -1) =>
    speed(xs[0] - dir * 66, 790, 50, t.ink, dir) +
    xs.map((x, i) => standing(c, x, 840, 90, pal[(i + (dir === 1 ? 0 : 3)) % pal.length], i === xs.length - 1 ? "wow" : "happy")).join("");
  return (
    light.wedges +
    ground(c, horizon) +
    decor(c, 6, 520) +
    light.lamp +
    path(`M70 870 L1010 870`, t.ink, 5, ` stroke-dasharray="4 18" opacity="0.35"`) +
    line([140, 250, 360], 1) +
    line([940, 830, 720], -1) +
    character(t, 540, 905, "up", "wow", 0.92)
  );
}

/** A machine of the flow: a booth on a post with an awning, a door the blocks go through and its step number. */
function station(c: Ctx, x: number, y: number, size: number, color: string, num: number, gy: number): string {
  const { t } = c;
  const h = size / 2;
  const scallops = Array.from({ length: 4 }, (_, i) => `<circle cx="${n(x - h + size / 8 + (i * size) / 4)}" cy="${n(y - h + 18)}" r="${n(size / 8)}" fill="${color}" stroke="${t.ink}" stroke-width="5"/>`).join("");
  return (
    shadow(t, x, gy + 4, 60) +
    `<rect x="${x - 14}" y="${y}" width="28" height="${gy - y}" fill="${t.paper}" stroke="${t.ink}" stroke-width="5"/>` +
    `<rect x="${n(x - h)}" y="${n(y - h)}" width="${size}" height="${size}" rx="18" fill="${t.paper}" stroke="${t.ink}" stroke-width="${LINE}"/>` +
    scallops +
    `<rect x="${n(x - h - 8)}" y="${n(y - h - 10)}" width="${size + 16}" height="30" rx="12" fill="${color}" stroke="${t.ink}" stroke-width="5"/>` +
    `<rect x="${n(x - size * 0.24)}" y="${n(y - size * 0.02)}" width="${n(size * 0.48)}" height="${n(size * 0.46)}" rx="12" fill="${t.ink}" opacity="0.85"/>` +
    `<circle cx="${n(x + h - 20)}" cy="${n(y - h + 54)}" r="9" fill="${t.good}" stroke="${t.ink}" stroke-width="4"/>` +
    badge(c, x - h + 4, y - h - 30, num)
  );
}

/** A conveyor belt from a to b with chevrons that show the direction, and blocks riding it at the given fractions. */
function belt(c: Ctx, a: Pt, b: Pt, riders: [number, string][]): string {
  const { t } = c;
  const len = Math.hypot(b[0] - a[0], b[1] - a[1]);
  const ux = (b[0] - a[0]) / len;
  const uy = (b[1] - a[1]) / len;
  const deg = (Math.atan2(uy, ux) * 180) / Math.PI;
  const d = `M${n(a[0])} ${n(a[1])} L${n(b[0])} ${n(b[1])}`;
  const chevrons = Array.from({ length: Math.floor(len / 56) }, (_, i) => {
    const x = a[0] + ux * (28 + i * 56);
    const y = a[1] + uy * (28 + i * 56);
    return `<g transform="translate(${n(x)} ${n(y)}) rotate(${n(deg)})">${path("M-6 -8 L4 0 L-6 8", t.paper, 4)}</g>`;
  }).join("");
  const ride = riders
    .map(([f, fill]) => {
      const x = a[0] + (b[0] - a[0]) * f + uy * 44;
      const y = a[1] + (b[1] - a[1]) * f - ux * 44;
      return `<g transform="rotate(${n(deg)} ${n(x)} ${n(y)})">${speed(x - 46, y, 40, c.t.ink)}</g>` + bit(t, x, y, 60, fill, "happy", deg);
    })
    .join("");
  return path(d, t.ink, 40) + path(d, t.pants, 28) + chevrons + ride;
}

/** A soft cloud far away (depth for the empty sky). */
function cloud(c: Ctx, x: number, y: number, s: number): string {
  const puffs: [number, number, number][] = [
    [-0.5, 0.1, 0.42],
    [0, -0.2, 0.6],
    [0.55, 0.05, 0.45],
  ];
  return (
    `<g opacity="0.85">` +
    puffs.map(([dx, dy, r]) => `<circle cx="${n(x + dx * s)}" cy="${n(y + dy * s)}" r="${n(r * s)}" fill="${c.t.paper}"/>`).join("") +
    `<rect x="${n(x - s)}" y="${n(y)}" width="${n(s * 2.1)}" height="${n(s * 0.5)}" rx="${n(s * 0.25)}" fill="${c.t.paper}"/></g>`
  );
}

/** How 1 (the flow): numbered stations joined by belts; 1 splits into two 2s that run side by side and meet at 3. */
function howFlow(c: Ctx): string {
  const { t, pal } = c;
  const gy = 872;
  const s1: Pt = [250, 540];
  const s2a: Pt = [530, 360];
  const s2b: Pt = [530, 690];
  const s3: Pt = [810, 530];
  const end: Pt = [990, 730];
  return (
    cloud(c, 200, 160, 70) +
    cloud(c, 860, 120, 56) +
    ground(c, 800) +
    decor(c, 5, 220) +
    belt(c, [s1[0] + 60, s1[1] - 40], [s2a[0] - 60, s2a[1] + 10], [[0.5, pal[0]]]) +
    belt(c, [s1[0] + 60, s1[1] + 30], [s2b[0] - 60, s2b[1] - 10], [[0.5, pal[1]]]) +
    belt(c, [s2a[0] + 60, s2a[1] + 10], [s3[0] - 70, s3[1] - 30], [[0.5, pal[2]]]) +
    belt(c, [s2b[0] + 60, s2b[1] - 10], [s3[0] - 70, s3[1] + 30], [[0.5, pal[3]]]) +
    belt(c, [s3[0] + 60, s3[1] + 20], [end[0] - 40, end[1] - 50], []) +
    station(c, s1[0], s1[1], 156, pal[0], 1, gy) +
    station(c, s2a[0], s2a[1], 140, pal[2], 2, gy) +
    station(c, s2b[0], s2b[1], 140, pal[3], 2, gy) +
    station(c, s3[0], s3[1], 156, pal[4], 3, gy) +
    shadow(t, end[0], gy + 4, 90) +
    `<rect x="${end[0] - 70}" y="${end[1]}" width="140" height="${gy - end[1]}" rx="14" fill="${pal[1]}" stroke="${t.ink}" stroke-width="${LINE}"/>` +
    badge(c, end[0], end[1] + 74, 4) +
    standing(c, end[0] - 22, end[1], 74, pal[5], "proud") +
    mark(t, end[0] + 46, end[1] - 104, 28, true) +
    character(t, 120, 930, "baton", "smile", 0.76)
  );
}

/** How 2 (the schedule): the sun rises as a clock whose hand points at today; each day's block waits on its page. */
function howSchedule(c: Ctx): string {
  const { t, tone, pal } = c;
  const horizon = 650;
  const sx = 640;
  const sy = 400;
  const top = 770;
  const days = [330, 480, 630, 780, 930];
  const today: Pt = [days[4], 620];
  const hand = Math.atan2(today[1] - sy, today[0] - sx);
  const rays = Array.from({ length: 16 }, (_, i) => {
    const a = (i / 16) * Math.PI * 2;
    const p = (r: number) => `${n(sx + r * Math.cos(a))} ${n(sy + r * Math.sin(a))}`;
    return path(`M${p(168)} L${p(i % 2 ? 200 : 222)}`, t.scarf, 14);
  }).join("");
  const ticks = Array.from({ length: 12 }, (_, i) => {
    const a = (i / 12) * Math.PI * 2;
    const p = (r: number) => `${n(sx + r * Math.cos(a))} ${n(sy + r * Math.sin(a))}`;
    return path(`M${p(92)} L${p(i % 3 ? 102 : 108)}`, t.ink, i % 3 ? 5 : 8);
  }).join("");
  const page = (x: number, i: number) => {
    const done = i < 4;
    return (
      shadow(t, x, top + 110, 70) +
      `<rect x="${x - 60}" y="${top}" width="120" height="108" rx="14" fill="${t.paper}" stroke="${done ? t.ink : tone.accent}" stroke-width="${done ? LINE : 9}"/>` +
      `<rect x="${x - 60}" y="${top}" width="120" height="32" rx="12" fill="${done ? pal[2] : tone.accent}" stroke="${t.ink}" stroke-width="5"/>` +
      `<circle cx="${x - 30}" cy="${top}" r="8" fill="${t.ink}"/><circle cx="${x + 30}" cy="${top}" r="8" fill="${t.ink}"/>` +
      [0, 1, 2].map((k) => `<circle cx="${x - 30 + k * 30}" cy="${top + 70}" r="8" fill="${t.ink}" opacity="${k <= i % 3 ? 0.5 : 0.15}"/>`).join("")
    );
  };
  return (
    decor(c, 5, 160) +
    rays +
    `<circle cx="${sx}" cy="${sy}" r="150" fill="${t.scarf}" stroke="${t.ink}" stroke-width="${LINE}"/>` +
    `<circle cx="${sx}" cy="${sy}" r="114" fill="${t.paper}" stroke="${t.ink}" stroke-width="5"/>` +
    ticks +
    path(`M${sx} ${sy} L${sx} ${sy - 80}`, t.ink, 10) +
    path(`M${sx} ${sy} L${n(sx + 96 * Math.cos(hand))} ${n(sy + 96 * Math.sin(hand))}`, tone.accent, 12) +
    `<circle cx="${sx}" cy="${sy}" r="13" fill="${t.ink}"/>` +
    arrow([sx - 236, sy - 30], [sx + 156, sy - 196], tone.accent, 9, [sx - 150, sy - 300]) +
    ground(c, horizon) +
    arrow([sx + 126 * Math.cos(hand), sy + 126 * Math.sin(hand)], [today[0] - 66, today[1] - 30], tone.accent, 7, undefined, "2 16") +
    days.map((x, i) => page(x, i)).join("") +
    days.slice(0, 4).map((x, i) => standing(c, x, top, 76, pal[i % pal.length], "proud") + mark(t, x + 46, top - 108, 21, true)).join("") +
    path(`M${today[0] - 30} ${top - 46} L${today[0] - 30} ${top - 20} M${today[0]} ${top - 52} L${today[0]} ${top - 16} M${today[0] + 30} ${top - 46} L${today[0] + 30} ${top - 20}`, t.ink, 6, ` opacity="0.5"`) +
    sparkle(today[0] + 72, today[1] - 62, 24, tone.accent) +
    bit(t, today[0], today[1], 84, pal[4], "wow", -8) +
    character(t, 150, 930, "point", "smile", 0.8)
  );
}

/** A hurdle on the track: two posts and a striped bar. */
function hurdle(c: Ctx, x: number, gy: number): string {
  const { t } = c;
  const stripes = [0, 1, 2, 3].map((i) => `<rect x="${x - 64 + i * 32}" y="${gy - 116}" width="32" height="28" fill="${i % 2 ? t.paper : t.bad}"/>`).join("");
  return (
    shadow(t, x, gy + 2, 70) +
    `<rect x="${x - 56}" y="${gy - 116}" width="14" height="116" rx="6" fill="${t.ink}"/><rect x="${x + 42}" y="${gy - 116}" width="14" height="116" rx="6" fill="${t.ink}"/>` +
    stripes +
    `<rect x="${x - 64}" y="${gy - 116}" width="128" height="28" rx="7" fill="none" stroke="${t.ink}" stroke-width="5"/>`
  );
}

/** How 3 (watching): the block trips on the 1st try, a loop arrow marked 2 sends it back, it clears the hurdle on the
 * 2nd try and reaches the finish with a check, and the character's phone shows the alert. */
function howWatch(c: Ctx): string {
  const { t, tone, pal } = c;
  const gy = 860;
  const track = `M${-BLEED} ${gy - 40} L${W + BLEED} ${gy - 40} L${W + BLEED} ${gy + 40} L${-BLEED} ${gy + 40} Z`;
  const flag = Array.from({ length: 8 }, (_, i) => {
    const col = i % 4;
    const row = Math.floor(i / 4);
    return `<rect x="${748 + col * 24}" y="${gy - 236 + row * 24}" width="24" height="24" fill="${(col + row) % 2 ? t.paper : t.ink}"/>`;
  }).join("");
  return (
    cloud(c, 190, 170, 64) +
    cloud(c, 700, 110, 52) +
    ground(c, 700) +
    decor(c, 5, 200) +
    `<path d="${track}" fill="${t.paper}" opacity="0.55"/>` +
    path(`M${-BLEED} ${gy} L${W + BLEED} ${gy}`, t.ink, 4, ` stroke-dasharray="18 22" opacity="0.25"`) +
    standing(c, 104, gy, 84, pal[0], "happy") +
    hurdle(c, 262, gy) +
    burst(340, gy - 70, 62, t.scarf, t.ink) +
    bit(t, 360, gy - 46, 84, pal[0], "dizzy", 112) +
    mark(t, 330, gy - 240, 36, false) +
    arrow([400, gy - 200], [112, gy - 150], tone.accent, 12, [260, gy - 640]) +
    badge(c, 258, gy - 412, 2, 40) +
    path(`M450 ${gy} Q585 ${gy - 520} 720 ${gy}`, t.ink, 5, ` stroke-dasharray="3 16" opacity="0.5"`) +
    hurdle(c, 585, gy) +
    speed(510, gy - 300, 56, t.ink) +
    bit(t, 585, gy - 320, 88, pal[0], "wow", 12) +
    `<rect x="736" y="${gy - 244}" width="12" height="244" rx="5" fill="${t.ink}"/>` +
    flag +
    `<rect x="748" y="${gy - 236}" width="96" height="48" fill="none" stroke="${t.ink}" stroke-width="4"/>` +
    standing(c, 826, gy, 84, pal[0], "proud") +
    mark(t, 832, gy - 150, 32, true) +
    `<rect x="800" y="420" width="240" height="120" rx="30" fill="${t.paper}" stroke="${t.ink}" stroke-width="${LINE}"/>` +
    `<polygon points="986,536 1016,590 950,538" fill="${t.paper}" stroke="${t.ink}" stroke-width="5" stroke-linejoin="round"/>` +
    `<rect x="950" y="532" width="34" height="9" fill="${t.paper}"/>` +
    `<path d="M852 512 L852 474 Q852 444 874 440 Q896 444 896 474 L896 512 Z" fill="${tone.accent}" stroke="${t.ink}" stroke-width="5" stroke-linejoin="round"/>` +
    `<circle cx="874" cy="520" r="7" fill="${t.ink}"/>` +
    path("M836 452 Q826 470 834 490 M912 452 Q922 470 914 490", t.ink, 4) +
    mark(t, 980, 480, 30, true) +
    character(t, 958, 930, "phone", "smile", 0.72)
  );
}

/** Lesson: the blocks stack themselves into a staircase, together; the character reached the top with a flag. */
function lesson(c: Ctx): string {
  const { t, tone, pal } = c;
  const size = 116;
  const gy = 900;
  const cols = [0, 1, 2, 3].map((i) => {
    const x = 320 + i * (size + 16);
    return Array.from({ length: i + 1 }, (_, k) => bit(t, x, gy - size / 2 - k * size, size, pal[(i + k) % pal.length], k === i ? "proud" : "plain")).join("");
  });
  const topX = 320 + 3 * (size + 16) + 12;
  const topY = gy - 4 * size - 12;
  const rnd = random(seedOf(`${c.seed}:confetti`));
  const confetti = Array.from({ length: 24 }, (_, i) => {
    const x = 60 + rnd() * 960;
    const y = 60 + rnd() * 380;
    return `<rect x="${n(x)}" y="${n(y)}" width="20" height="11" rx="3" fill="${[t.scarf, tone.accent, ...pal][i % (pal.length + 2)]}" transform="rotate(${n(rnd() * 180)} ${n(x)} ${n(y)})"/>`;
  }).join("");
  return (
    cloud(c, 180, 640, 60) +
    ground(c, 740) +
    decor(c, 4, 300) +
    confetti +
    shadow(t, 560, gy + 6, 320) +
    cols.join("") +
    standing(c, 150, gy, 80, pal[4], "proud", -6) +
    note(150, 700, 60, pal[2], t.ink) +
    note(230, 560, 48, t.scarf, t.ink) +
    `<rect x="${topX + 92}" y="${topY - 214}" width="10" height="218" rx="4" fill="${t.ink}"/>` +
    `<path d="M${topX + 102} ${topY - 210} L${topX + 214} ${topY - 178} L${topX + 102} ${topY - 142} Z" fill="${tone.accent}" stroke="${t.ink}" stroke-width="5" stroke-linejoin="round"/>` +
    character(t, topX, topY, "up", "grin", 0.62)
  );
}

/** The cheat-sheet board on an easel: the composer writes "metáfora → termo real" inside SHEET_BOARD. */
const SHEET_BOARD: Box = { x: 536, y: 878, w: 500, h: 330 };

function easel(c: Ctx, gy: number): string {
  const { t, tone } = c;
  const { x, y, w, h } = SHEET_BOARD;
  return (
    shadow(t, x + w / 2, gy + 4, w * 0.5) +
    path(`M${x + w / 2} ${y - 30} L${x + w / 2 + 40} ${gy}`, t.ink, 12) +
    path(`M${x + 70} ${y + h - 20} L${x + 30} ${gy} M${x + w - 70} ${y + h - 20} L${x + w - 30} ${gy}`, t.ink, 14) +
    path(`M${x + 70} ${y + h - 20} L${x + 30} ${gy} M${x + w - 70} ${y + h - 20} L${x + w - 30} ${gy}`, t.pants, 6) +
    `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="18" fill="${t.paper}" stroke="${t.ink}" stroke-width="${LINE}"/>` +
    `<rect x="${x}" y="${y}" width="${w}" height="20" rx="10" fill="${tone.accent}" stroke="${t.ink}" stroke-width="5"/>` +
    `<rect x="${x - 14}" y="${y + h - 6}" width="${w + 28}" height="18" rx="9" fill="${t.pants}" stroke="${t.ink}" stroke-width="5"/>` +
    `<rect x="${x + 60}" y="${y + h - 16}" width="44" height="12" rx="5" fill="${t.scarf}" stroke="${t.ink}" stroke-width="3"/>`
  );
}

/** Question: the character waves next to a big speech bubble with a question mark; the blocks look up, curious. */
function question(c: Ctx): string {
  const { t, tone, pal } = c;
  if (c.mode === "integrated") {
    // the question is the character's own line (the composer's bubble); the cheat-sheet board stands beside him
    const gy = 1262;
    const blocks = c.sheet
      ? standing(c, 470, gy, 84, pal[0], "up", -6)
      : standing(c, 560, gy, 92, pal[0], "up", -6) + standing(c, 730, gy - 14, 104, pal[2], "up", 4) + standing(c, 900, gy, 88, pal[3], "up", 8);
    return (
      ground(c, 1100) +
      decor(c, 4, 300) +
      (c.sheet ? easel(c, gy) : "") +
      blocks +
      character(t, QUESTION_SPEAKER.x, QUESTION_SPEAKER.y, "wave", "smile", QUESTION_SPEAKER.s)
    );
  }
  const q = "M650 258 Q650 180 724 180 Q798 180 798 252 Q798 300 744 326 Q724 338 724 372 L724 386";
  return (
    cloud(c, 150, 130, 56) +
    ground(c, 710) +
    decor(c, 6, 520) +
    // the bubble and its tail are one outline, so no seam where they meet
    `<path d="M488 110 H962 A48 48 0 0 1 1010 158 V452 A48 48 0 0 1 962 500 H560 L390 610 L496 500 H488 A48 48 0 0 1 440 452 V158 A48 48 0 0 1 488 110 Z" fill="${t.paper}" stroke="${t.ink}" stroke-width="8" stroke-linejoin="round"/>` +
    path(q, tone.accent, 46) +
    `<circle cx="724" cy="448" r="27" fill="${tone.accent}"/>` +
    sparkle(560, 200, 24, t.scarf) +
    sparkle(900, 400, 18, pal[2]) +
    standing(c, 680, 880, 88, pal[0], "up", -6) +
    standing(c, 826, 866, 100, pal[2], "up", 4) +
    standing(c, 966, 886, 82, pal[3], "up", 8) +
    character(t, 270, 920, "wave", "smile", 0.98)
  );
}

const SCENES: Record<SceneName, (c: Ctx) => string> = {
  cover,
  problem,
  turn,
  flow: howFlow,
  schedule: howSchedule,
  watch: howWatch,
  lesson,
  question,
};

/** The block colors for a topic: the theme's list shuffled by the topic, so two topics do not look the same. */
export function blockColors(theme: CarouselTheme, topicKey: string): string[] {
  const rnd = random(seedOf(`${topicKey}:blocks`));
  const out = [...theme.blocks];
  for (let i = out.length - 1; i > 0; i--) {
    const j = Math.floor(rnd() * (i + 1));
    [out[i], out[j]] = [out[j], out[i]];
  }
  return out;
}

/** The header row (topic chip, counter) sits above this line; the caption starts below it. */
const TEXT_TOP = 136;
const wide = (bottom: number): Box => ({ x: 60, y: TEXT_TOP, w: 960, h: bottom - TEXT_TOP });

/** The mouth of a speaker drawn at (x, y) with scale s: where a speech bubble's tail points. */
const mouthOf = (p: { x: number; y: number; s: number }): Pt => [n(p.x + 88 * p.s), n(p.y - 352 * p.s)];

/** The label slots of the framed scenes, in scene units: the main object, a data block, the character. */
const ANCHORS: Record<keyof typeof FRAMES, [Pt, Pt, Pt]> = {
  cover: [[762, 384], [410, 190], [540, 470]],
  problem: [[470, 170], [330, 560], [540, 500]],
  flow: [[530, 300], [372, 404], [120, 760]],
  schedule: [[640, 290], [930, 620], [150, 640]],
  watch: [[258, 448], [360, 814], [920, 480]],
  lesson: [[540, 650], [716, 494], [728, 190]],
};

/** Where each label of a framed scene sits (board units), chosen so no label covers the caption or the focus. */
const TAGS: Record<keyof typeof FRAMES, [Pt, Pt, Pt]> = {
  cover: [[880, 640], [200, 640], [540, 1250]],
  problem: [[200, 560], [150, 820], [880, 760]],
  flow: [[640, 560], [230, 560], [120, 1290]],
  schedule: [[880, 560], [940, 800], [200, 560]],
  watch: [[440, 560], [150, 780], [800, 560]],
  lesson: [[220, 700], [920, 760], [880, 600]],
};

const TEXT_BOTTOM: Record<keyof typeof FRAMES, number> = { cover: 610, problem: 500, flow: 500, schedule: 500, watch: 500, lesson: 540 };

function framedLayout(name: keyof typeof FRAMES): SceneLayout {
  const f = FRAMES[name];
  const pins = ANCHORS[name].map((at, i): Pin => ({ at: place(f, at), tag: TAGS[name][i] }));
  const cover = name === "cover";
  return {
    text: cover ? { x: 136, y: TEXT_TOP, w: 808, h: TEXT_BOTTOM.cover - TEXT_TOP } : wide(TEXT_BOTTOM[name]),
    mouth: null,
    pins,
    sheet: null,
    hint: cover ? [540, 1262] : null,
    haze: false,
  };
}

/** The layout of an AI background: the style asks for a calm top; labels go in a row, not pinned. */
export const AI_LAYOUT: SceneLayout = { text: wide(560), mouth: null, pins: [], sheet: null, hint: [540, 1262], haze: true };

/**
 * Where the composer puts the caption, the labels and the cheat-sheet on a code-drawn slide (integrated layout).
 * `sheet`: the last slide carries the cheat-sheet board.
 */
export function sceneLayout(kind: SlideKind, step: number, sheet = false): SceneLayout {
  const name = sceneName(kind, step);
  if (name === "turn") {
    const head: Pt = [TURN_SPEAKER.x, TURN_SPEAKER.y - 384 * TURN_SPEAKER.s];
    return {
      text: { x: 476, y: TEXT_TOP + 40, w: 544, h: 800 - TEXT_TOP - 40 },
      mouth: mouthOf(TURN_SPEAKER),
      pins: [
        { at: [240, 400], tag: [240, 220] },
        { at: [730, 1180], tag: [760, 960] },
        { at: [head[0] - 60, head[1] - 40], tag: [110, 640] },
      ],
      sheet: null,
      hint: null,
      haze: false,
    };
  }
  if (name === "question") {
    return {
      text: { x: 380, y: TEXT_TOP + 40, w: 640, h: 850 - TEXT_TOP - 40 },
      mouth: mouthOf(QUESTION_SPEAKER),
      pins: [],
      sheet: sheet ? { x: SHEET_BOARD.x + 28, y: SHEET_BOARD.y + 38, w: SHEET_BOARD.w - 56, h: SHEET_BOARD.h - 58 } : null,
      hint: null,
      haze: false,
    };
  }
  return framedLayout(name);
}

/**
 * The scene of one slide as an SVG of the given size (cropped from the 1080x1350 board when the size differs).
 * `step` tells the "how" slides apart: the 1st is a flow, the 2nd a schedule, the 3rd monitoring. With the
 * integrated layout (theme.caption_layout) the drawing leaves its top calm for the caption; `sheet` puts the
 * cheat-sheet board on the last slide.
 */
export function sceneSvg(kind: SlideKind, step: number, topicKey: string, width: number, height: number, theme: CarouselTheme = DEFAULT_THEME, sheet = false): string {
  const name = sceneName(kind, step);
  const tone = theme.scenes[name];
  const ctx: Ctx = { t: theme, tone, seed: `${topicKey}:${kind}:${step}`, pal: blockColors(theme, topicKey), mode: theme.caption_layout, sheet };
  const drawn = SCENES[name](ctx);
  const body = ctx.mode === "integrated" && name !== "cover" && name in FRAMES ? framed(FRAMES[name as keyof typeof FRAMES], drawn) : drawn;
  return (
    `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid slice">` +
    `<defs><linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${tone.sky}"/><stop offset="0.6" stop-color="${tone.glow}"/></linearGradient>` +
    `<pattern id="dots" width="26" height="26" patternUnits="userSpaceOnUse"><circle cx="6" cy="6" r="3.4" fill="${theme.ink}" opacity="0.13"/></pattern>` +
    `<pattern id="hatch" width="24" height="24" patternUnits="userSpaceOnUse" patternTransform="rotate(35)"><rect width="6" height="24" fill="${theme.ink}" opacity="0.07"/></pattern></defs>` +
    `<rect width="${W}" height="${H}" fill="url(#sky)"/>${body}</svg>`
  );
}

/** For each slide, its position among the "how" slides (0 for the first "how", 1 for the next...), else 0. */
export function howSteps(kinds: SlideKind[]): number[] {
  let seen = 0;
  return kinds.map((k) => (k === "how" ? seen++ : 0));
}
