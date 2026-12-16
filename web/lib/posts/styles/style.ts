/**
 * What a carousel style is: its palette and the primitives the shared scenes are drawn with (a node, an edge, a
 * frame, a panel, a glyph, a term chip...). The scenes (scenes.ts) are written once against this interface; each
 * style (sistema, isometrico, rabisco, diagrama) draws the primitives its own way, so every style draws every
 * scene_id. Covers are drawn by each style on its own, ported from the approved study.
 */
import type { Canvas, TextItem } from "./canvas";
import type { Pt, Rect } from "./kit";
import type { Kind, SceneId, ScriptSlide, StyleId, Term, Tip } from "./script";

export type NodeState = "idle" | "run" | "done" | "bad";
export type Icon = "extract" | "clean" | "validate" | "load" | "clock" | "baton" | "copy" | "gear" | "doc" | "code";
export type Glyph = "check" | "cross" | "clock" | "hand" | "question";

/** `maxW`: the widest the node (with its name) may be drawn, so it stays clear of its neighbours. */
export type NodeSpec = { id: string; c: Pt; size: number; state: NodeState; icon: Icon; label?: string; n?: string; maxW: number };
/** A drawn node: `box` is the object (its label is a text item of its own), `anchor` where a term's leader ends. */
export type Placed = NodeSpec & { box: Rect; anchor: Pt };

/** Everything a style needs to draw one slide. */
export type Ctx = {
  cv: Canvas;
  seed: number;
  rnd: () => number;
  dark: boolean;
  slide: ScriptSlide;
  index: number;
  total: number;
  topic: string;
  kindLabel: string;
  /** the scene's area (set before the scene is drawn) */
  area: Rect;
  /** the tip the script came from, when the robot sent it (the doc slide shows its address and section) */
  tip?: Tip;
};

export type SceneOut = { key: Rect; anchors: Pt[] };

export interface Style {
  id: StyleId;
  /** bumps when the palette changes: a set mixing versions fails the consistency check */
  paletteVersion: string;
  /** the colours an AI scene is quantised to */
  palette: string[];
  /** the style's master prompt for the image model; {scene} is replaced by the slide's scene */
  prompt: string;
  /** the slide is drawn on the style's dark variant */
  dark(kind: Kind, scene: SceneId): boolean;
  background(c: Ctx): void;
  /** topic, counter and beat name; returns the bottom of the header */
  chrome(c: Ctx): number;
  /** the caption: at `top` (content slides) or ending at `bottom` (the cover's title) */
  caption(c: Ctx, at: { top?: number; bottom?: number }): TextItem;
  /** the cover's "swipe" line; returns its box */
  hint(c: Ctx): Rect;
  cover(c: Ctx, r: Rect): SceneOut;
  /** drawn before the nodes of a scene (the isometric floor) */
  stage(c: Ctx, nodes: NodeSpec[], r: Rect): void;
  node(c: Ctx, n: NodeSpec): Placed;
  /** an edge as SVG (the scene puts edges under the nodes) */
  edge(c: Ctx, a: Placed, b: Placed, tone: "go" | "back" | "dashed"): string;
  frame(c: Ctx, r: Rect): void;
  glyph(c: Ctx, g: Glyph, at: Pt, size: number): Rect;
  /** a card holding code, a page or a list; returns the inside area */
  panel(c: Ctx, r: Rect, tone: "plain" | "bad" | "good", title: string): Rect;
  /** a grey line standing for text in a panel */
  bar(c: Ctx, x: number, y: number, w: number, h: number): void;
  /** the highlight of a region (the doc section, a code term) */
  mark(c: Ctx, r: Rect): void;
  /** the colour of code text in a panel */
  ink(tone: "plain" | "bad" | "good"): string;
  /** the colour of plain text on the slide */
  fg(c: Ctx): string;
  /** the size of a term's chip and its explanation, laid out within `maxWidth` */
  termSize(t: Term, maxWidth: number): { w: number; h: number };
  /** draws the term group in `box`; returns its leader to `anchor` as SVG (put under every chip) */
  term(c: Ctx, t: Term, box: Rect, anchor: Pt): string;
  /** the question bubble (with its drawn question mark) */
  bubble(c: Ctx, r: Rect): void;
}
