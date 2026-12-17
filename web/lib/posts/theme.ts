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
 * ink: outlines and text; paper: the card and light details; skin, hair, jacket, scarf, pants: the recurring
 * character; good / bad: the check and the failure marks; blocks: the little data-block creatures; scenes: the tones
 * of each drawing.
 */
export type CarouselTheme = Record<ColorKey, string> & { blocks: string[]; scenes: Record<SceneName, Tone> };

export const DEFAULT_THEME: CarouselTheme = {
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
  return { ...colors, blocks, scenes: tones };
}

const HOW: SceneName[] = ["flow", "schedule", "watch"];

/** The drawing of a slide: its kind, and for "how" its place (1st flow, 2nd schedule, 3rd watch, then again). */
export function sceneName(kind: SlideKind, step: number): SceneName {
  return kind === "how" ? HOW[step % HOW.length] : kind;
}

/** The colors of a slide's caption card. */
export type CardColors = { ink: string; paper: string; accent: string };

export function cardColors(theme: CarouselTheme, scene: SceneName): CardColors {
  return { ink: theme.ink, paper: theme.paper, accent: theme.scenes[scene].accent };
}
