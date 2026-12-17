/**
 * The carousel's own art direction, as data: a light editorial-illustration palette that is not the site's. The
 * colors live in image_settings.carousel_theme (supabase/migrations/20261216180000_carousel_theme.sql); this file
 * holds the same values as the fallback when the row is missing or a color is not a valid hex, so a bad edit never
 * breaks a carousel. See docs/posts.md, "Carousel".
 */
import type { SlideKind } from "./types";

/** The tones of one scene: the sky (top), the glow near the horizon, the ground and the accent of its card. */
export type Tone = { sky: string; glow: string; ground: string; accent: string };

/** One name per drawing: the three "how" slides each have their own (flow, schedule, watch). */
export const SCENE_NAMES = ["cover", "problem", "turn", "flow", "schedule", "watch", "lesson", "question"] as const;
export type SceneName = (typeof SCENE_NAMES)[number];

const COLOR_KEYS = ["ink", "paper", "skin", "hair", "jacket", "scarf", "pants", "good", "bad"] as const;
type ColorKey = (typeof COLOR_KEYS)[number];

/**
 * Where the caption goes: "integrated" sets it as display type in a calm area of the scene (or in a speech bubble
 * out of the character), with the real terms pinned to the drawing; "card" is the light card at the bottom.
 */
export const CAPTION_LAYOUTS = ["integrated", "card"] as const;
export type CaptionLayout = (typeof CAPTION_LAYOUTS)[number];

/**
 * caption_layout: see CaptionLayout; ink: outlines and text; paper: the card and light details; skin, hair, jacket,
 * scarf, pants: the recurring character; good / bad: the check and the failure marks; blocks: the little data-block
 * creatures; scenes: the tones of each drawing.
 */
export type CarouselTheme = Record<ColorKey, string> & { caption_layout: CaptionLayout; blocks: string[]; scenes: Record<SceneName, Tone> };

export const DEFAULT_THEME: CarouselTheme = {
  caption_layout: "integrated",
  ink: "#2d2a4a",
  paper: "#fffdf8",
  skin: "#c98a5a",
  hair: "#2b1d16",
  jacket: "#2a9d8f",
  scarf: "#ffbe3d",
  pants: "#3e3b6b",
  good: "#2fb67c",
  bad: "#ef5a4c",
  blocks: ["#ff8a65", "#ffc94a", "#5fb7f5", "#9d84f0", "#4cc79a", "#ff9fc0"],
  scenes: {
    cover: { sky: "#ffd9bf", glow: "#fff1e4", ground: "#f2a98a", accent: "#d9583a" },
    problem: { sky: "#cfc9e8", glow: "#ebe8f6", ground: "#aca3d3", accent: "#6a52c9" },
    turn: { sky: "#ffeca8", glow: "#fffaea", ground: "#f0cc6c", accent: "#a86a00" },
    flow: { sky: "#cde7ff", glow: "#f0f8ff", ground: "#9fcbeb", accent: "#2368c4" },
    schedule: { sky: "#ffd3c9", glow: "#fff2e6", ground: "#f3ac9c", accent: "#c4462f" },
    watch: { sky: "#cdf0de", glow: "#f0fbf5", ground: "#93d6b4", accent: "#16805a" },
    lesson: { sky: "#cdeef2", glow: "#f1fbfc", ground: "#8fd0d8", accent: "#127482" },
    question: { sky: "#e2dbff", glow: "#f7f5ff", ground: "#bdb1f0", accent: "#5a3fc8" },
  },
};

const HEX = /^#[0-9a-f]{6}$/i;
const isHex = (v: unknown): v is string => typeof v === "string" && HEX.test(v);
const record = (v: unknown): Record<string, unknown> => (v && typeof v === "object" && !Array.isArray(v) ? (v as Record<string, unknown>) : {});

/** The theme stored in the database, with the default for every missing or invalid color. */
export function themeOf(raw: unknown): CarouselTheme {
  const r = record(raw);
  const scenes = record(r.scenes);
  const colors = Object.fromEntries(COLOR_KEYS.map((k) => [k, isHex(r[k]) ? r[k] : DEFAULT_THEME[k]])) as Record<ColorKey, string>;
  const blocks = Array.isArray(r.blocks) && r.blocks.length >= 3 && r.blocks.every(isHex) ? r.blocks : DEFAULT_THEME.blocks;
  const tones = Object.fromEntries(
    SCENE_NAMES.map((name) => {
      const given = record(scenes[name]);
      const base = DEFAULT_THEME.scenes[name];
      const pick = (k: keyof Tone) => (isHex(given[k]) ? given[k] : base[k]);
      return [name, { sky: pick("sky"), glow: pick("glow"), ground: pick("ground"), accent: pick("accent") }];
    }),
  ) as Record<SceneName, Tone>;
  const layout = CAPTION_LAYOUTS.find((l) => l === r.caption_layout) ?? DEFAULT_THEME.caption_layout;
  return { caption_layout: layout, ...colors, blocks, scenes: tones };
}

const HOW: SceneName[] = ["flow", "schedule", "watch"];

/** The drawing of a slide: its kind, and for "how" its place (1st flow, 2nd schedule, 3rd watch, then again). */
export function sceneName(kind: SlideKind, step: number): SceneName {
  return kind === "how" ? HOW[step % HOW.length] : kind;
}

/** The colors of a slide's caption (card or integrated): the sky is what the integrated caption is set on. */
export type CardColors = { ink: string; paper: string; accent: string; sky: string };

export function cardColors(theme: CarouselTheme, scene: SceneName): CardColors {
  return { ink: theme.ink, paper: theme.paper, accent: theme.scenes[scene].accent, sky: theme.scenes[scene].sky };
}

const channel = (hex: string, i: number) => parseInt(hex.slice(1 + i * 2, 3 + i * 2), 16);

/** WCAG relative luminance of a "#rrggbb" color. */
export function luminance(hex: string): number {
  const lin = (v: number) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
  const [r, g, b] = [0, 1, 2].map((i) => lin(channel(hex, i) / 255));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/** WCAG contrast ratio between two colors (1 to 21). */
export function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

/** `a` mixed towards `b` by f (0: a, 1: b), as "#rrggbb". */
export function mix(a: string, b: string, f: number): string {
  const v = (i: number) => Math.round(channel(a, i) + (channel(b, i) - channel(a, i)) * f).toString(16).padStart(2, "0");
  return `#${v(0)}${v(1)}${v(2)}`;
}

/**
 * The color, deepened towards `ink` in small steps until it reads on `bg` with at least `min` contrast: a theme
 * accent that is too light for a sky (a bad edit, or a pastel accent) still gives readable letters.
 */
export function readable(color: string, bg: string, ink: string, min = 4.5): string {
  let out = color;
  for (let f = 0.1; contrast(out, bg) < min && f <= 1; f += 0.1) out = mix(color, ink, f);
  return out;
}
