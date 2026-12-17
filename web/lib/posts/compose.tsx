/**
 * The final post image: the background (AI illustration or code drawing) with our own title box on top, rendered
 * to PNG by next/og (Satori + resvg). The text is drawn with the fonts in lib/posts/fonts, so accents are exact.
 */
import { readFile } from "node:fs/promises";
import { join } from "node:path";
import { ImageResponse } from "next/og";
import { PALETTE, type Bar } from "./background";
import type { Pt, SceneLayout } from "./scenes";
import { cardColors, DEFAULT_THEME, readable, type CardColors } from "./theme";
import type { Picture, Term } from "./types";

type Font = { name: string; data: ArrayBuffer; weight: 500 | 700; style: "normal" };
let fonts: Promise<Font[]> | null = null;

/** The font files, read once per process (next.config.ts ships them with the /publicacoes functions). */
export function loadFonts(dir = join(process.cwd(), "lib/posts/fonts")): Promise<Font[]> {
  const read = async (file: string) => {
    const b = await readFile(join(dir, file));
    return b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength) as ArrayBuffer;
  };
  fonts ??= Promise.all([
    read("Fraunces-Bold.ttf").then((data): Font => ({ name: "Fraunces", data, weight: 700, style: "normal" })),
    read("Inter-Medium.ttf").then((data): Font => ({ name: "Inter", data, weight: 500, style: "normal" })),
    read("Inter-Bold.ttf").then((data): Font => ({ name: "Inter", data, weight: 700, style: "normal" })),
  ]).catch((e) => {
    fonts = null;
    throw e;
  });
  return fonts;
}

export type Overlay = { title: string; subtitle: string; topic: string; bars?: Bar[] };

function dataUri(p: Picture): string {
  return `data:${p.mediaType};base64,${Buffer.from(p.bytes).toString("base64")}`;
}

/** Title size that keeps long titles inside the box: fewer characters, bigger letters. */
export function titleSize(title: string, scale: number): number {
  const base = title.length <= 28 ? 84 : title.length <= 45 ? 72 : 60;
  return Math.round(base * scale);
}

export async function composePostImage(background: Picture, overlay: Overlay, width: number, height: number): Promise<Uint8Array> {
  const s = Math.min(width, height) / 1080;
  const landscape = width > height;
  const border = Math.max(3, Math.round(6 * s));
  const element = (
    <div style={{ display: "flex", width: "100%", height: "100%", position: "relative", fontFamily: "Inter" }}>
      {/* eslint-disable-next-line @next/next/no-img-element -- Satori draws <img>, not next/image */}
      <img src={dataUri(background)} width={width} height={height} style={{ position: "absolute", top: 0, left: 0, width, height, objectFit: "cover" }} alt="" />
      {(overlay.bars ?? []).map((b) => (
        <div
          key={b.label}
          style={{
            position: "absolute",
            left: b.x,
            top: b.y - Math.round(46 * s),
            display: "flex",
            gap: Math.round(14 * s),
            fontSize: Math.round(32 * s),
            fontWeight: 700,
            color: b.highlight ? PALETTE.sun : PALETTE.paper,
          }}
        >
          <span>{b.label}</span>
          <span style={{ fontWeight: 500 }}>{`${Math.round(b.share * 100)}%`}</span>
        </div>
      ))}
      <div
        style={{
          position: "absolute",
          left: Math.round(56 * s),
          right: landscape ? Math.round(width * 0.38) : Math.round(56 * s),
          bottom: Math.round(56 * s),
          display: "flex",
          flexDirection: "column",
          gap: Math.round(22 * s),
          padding: Math.round(44 * s),
          background: PALETTE.paper,
          border: `${border}px solid ${PALETTE.ink}`,
          borderRadius: Math.round(28 * s),
          boxShadow: `${Math.round(10 * s)}px ${Math.round(10 * s)}px 0 ${PALETTE.ink}`,
          color: PALETTE.ink,
        }}
      >
        <div style={{ display: "flex" }}>
          <span
            style={{
              fontSize: Math.round(28 * s),
              fontWeight: 700,
              padding: `${Math.round(6 * s)}px ${Math.round(20 * s)}px`,
              borderRadius: 999,
              border: `${Math.max(2, Math.round(4 * s))}px solid ${PALETTE.ink}`,
              background: PALETTE.sun,
            }}
          >
            {overlay.topic}
          </span>
        </div>
        <div style={{ display: "flex", fontFamily: "Fraunces", fontWeight: 700, fontSize: titleSize(overlay.title, s), lineHeight: 1.08 }}>
          {overlay.title}
        </div>
        {overlay.subtitle ? (
          <div style={{ display: "flex", fontSize: Math.round(36 * s), fontWeight: 500, color: PALETTE.leaf }}>{overlay.subtitle}</div>
        ) : null}
      </div>
    </div>
  );
  const res = new ImageResponse(element, { width, height, fonts: await loadFonts() });
  return new Uint8Array(await res.arrayBuffer());
}

/**
 * What a carousel slide says. `label` names the story beat ("O problema"); empty on the cover. `highlight`: phrases
 * of the caption drawn in the accent; `terms`: the real terms of the slide (pinned to the drawing when the layout has
 * slots, else a row of tags); `sheet`: the "metáfora → termo real" cheat-sheet (last slide).
 */
export type SlideOverlay = {
  caption: string;
  topic: string;
  label: string;
  index: number;
  total: number;
  cover: boolean;
  hint: string;
  highlight?: string[];
  terms?: Term[];
  sheet?: Term[];
};

/** Caption size: the cover is a title; the other slides a shorter line of story. Fewer characters, bigger letters. */
export function captionSize(caption: string, cover: boolean, scale: number): number {
  const base = cover ? (caption.length <= 40 ? 84 : caption.length <= 60 ? 72 : caption.length <= 75 ? 64 : 56) : caption.length <= 50 ? 60 : caption.length <= 75 ? 52 : 46;
  return Math.round(base * scale);
}

/** "#rrggbb" with an alpha, as rgba() (the card's soft shadow and muted text). */
export function rgba(hex: string, alpha: number): string {
  const v = (i: number) => parseInt(hex.slice(i, i + 2), 16);
  return `rgba(${v(1)}, ${v(3)}, ${v(5)}, ${alpha})`;
}

/**
 * One carousel slide. With a layout (caption_layout 'integrated') the caption is part of the picture: see
 * integratedSlide. Without one, the scene gets the carousel's own card on top: a light card with a soft shadow and a
 * strip in the slide's accent, the topic chip, the story beat, a big counter "2/8", the caption in Fraunces and the
 * slide's real terms as small tags. The card sits at the bottom with the same margins on every slide.
 */
export async function composeSlide(
  background: Picture,
  overlay: SlideOverlay,
  width: number,
  height: number,
  colors: CardColors = cardColors(DEFAULT_THEME, "cover"),
  layout: SceneLayout | null = null,
): Promise<Uint8Array> {
  const element = layout ? integratedSlide(background, overlay, width, height, colors, layout) : cardSlide(background, overlay, width, height, colors);
  const res = new ImageResponse(element, { width, height, fonts: await loadFonts() });
  return new Uint8Array(await res.arrayBuffer());
}

/** The term pairs as small tags in a row that wraps ("partitura → DAG"): the card, and AI backgrounds. */
function termRow(terms: Term[], colors: CardColors, size: number) {
  const { ink, paper, accent } = colors;
  return (
    <div style={{ display: "flex", flexWrap: "wrap", gap: Math.round(size * 0.45) }}>
      {terms.map((t) => (
        <span
          key={`${t.metaphor}:${t.term}`}
          style={{ display: "flex", alignItems: "center", gap: Math.round(size * 0.3), fontSize: size, padding: `${Math.round(size * 0.22)}px ${Math.round(size * 0.55)}px`, borderRadius: 999, background: paper, border: `${Math.max(2, Math.round(size * 0.1))}px solid ${ink}`, color: ink }}
        >
          <span style={{ fontWeight: 500, color: rgba(ink, 0.75) }}>{t.metaphor}</span>
          <span style={{ fontWeight: 700, color: rgba(ink, 0.6) }}>→</span>
          <span style={{ fontWeight: 700, color: readable(accent, paper, ink) }}>{t.term}</span>
        </span>
      ))}
    </div>
  );
}

function cardSlide(background: Picture, overlay: SlideOverlay, width: number, height: number, colors: CardColors) {
  const s = Math.min(width, height) / 1080;
  // 60 px safe margin on a 1080 px slide: LinkedIn's document viewer crops nothing inside it
  const m = Math.round(60 * s);
  const { ink, paper, accent } = colors;
  const element = (
    <div style={{ display: "flex", width: "100%", height: "100%", position: "relative", fontFamily: "Inter" }}>
      {/* eslint-disable-next-line @next/next/no-img-element -- Satori draws <img>, not next/image */}
      <img src={dataUri(background)} width={width} height={height} style={{ position: "absolute", top: 0, left: 0, width, height, objectFit: "cover" }} alt="" />
      <div
        style={{
          position: "absolute",
          left: m,
          right: m,
          bottom: m,
          display: "flex",
          flexDirection: "column",
          gap: Math.round(18 * s),
          padding: `${Math.round(34 * s)}px ${Math.round(42 * s)}px ${Math.round(40 * s)}px`,
          background: paper,
          borderTop: `${Math.max(4, Math.round(14 * s))}px solid ${accent}`,
          borderRadius: Math.round(36 * s),
          boxShadow: `0 ${Math.round(18 * s)}px ${Math.round(44 * s)}px ${rgba(ink, 0.22)}`,
          color: ink,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: Math.round(16 * s) }}>
          <span
            style={{
              fontSize: Math.round(26 * s),
              fontWeight: 700,
              padding: `${Math.round(7 * s)}px ${Math.round(20 * s)}px`,
              borderRadius: 999,
              background: ink,
              color: paper,
            }}
          >
            {overlay.topic}
          </span>
          {overlay.label ? (
            <span style={{ fontSize: Math.round(25 * s), fontWeight: 700, letterSpacing: 1.6 * s, textTransform: "uppercase", color: accent }}>{overlay.label}</span>
          ) : null}
          <span style={{ display: "flex", alignItems: "baseline", marginLeft: "auto", gap: Math.round(4 * s) }}>
            <span style={{ fontFamily: "Fraunces", fontWeight: 700, fontSize: Math.round(54 * s), lineHeight: 1, color: accent }}>{String(overlay.index)}</span>
            <span style={{ fontSize: Math.round(28 * s), fontWeight: 700, color: rgba(ink, 0.5) }}>{`/${overlay.total}`}</span>
          </span>
        </div>
        <div style={{ display: "flex", fontFamily: "Fraunces", fontWeight: 700, fontSize: captionSize(overlay.caption, overlay.cover, s), lineHeight: 1.1 }}>
          {overlay.caption}
        </div>
        {(overlay.terms ?? []).length + (overlay.sheet ?? []).length ? termRow([...(overlay.terms ?? []), ...(overlay.sheet ?? [])], colors, Math.round(26 * s)) : null}
        {overlay.hint ? (
          <div style={{ display: "flex" }}>
            <span
              style={{
                fontSize: Math.round(28 * s),
                fontWeight: 700,
                padding: `${Math.round(10 * s)}px ${Math.round(24 * s)}px`,
                borderRadius: 999,
                background: accent,
                color: paper,
              }}
            >
              {overlay.hint}
            </span>
          </div>
        ) : null}
      </div>
    </div>
  );
  return element;
}

// ---------------------------------------------------------------- the integrated layout

/** Average glyph width of Fraunces Bold as a share of the font size, spaces included (measured on Portuguese captions). */
const GLYPH = 0.6;
const LEADING = 1.1;

/** How many lines a text takes at a font size in a width: greedy word wrap with the average glyph width. */
export function lineCount(text: string, size: number, width: number, glyph = GLYPH): number {
  const space = size * glyph;
  let lines = 1;
  let used = 0;
  for (const word of text.split(/\s+/).filter(Boolean)) {
    const w = word.length * size * glyph;
    if (used > 0 && used + space + w > width) {
      lines += 1;
      used = w;
    } else used += (used > 0 ? space : 0) + w;
  }
  return lines;
}

/** The biggest size from max down to min (steps of 2) whose lines fit the height; at the floor the text just wraps. */
export function fitSize(text: string, width: number, height: number, max: number, min: number): number {
  for (let size = max; size > min; size -= 2) {
    if (lineCount(text, size, width) * size * LEADING <= height) return size;
  }
  return min;
}

/** The caption split in words, each marked hot when it falls inside a highlighted phrase (case ignored). */
export function hotWords(caption: string, phrases: string[]): { word: string; hot: boolean }[] {
  const lower = caption.toLowerCase();
  const ranges = phrases
    .map((p) => p.trim().toLowerCase())
    .filter(Boolean)
    .map((p) => [lower.indexOf(p), p.length])
    .filter(([at]) => at >= 0)
    .map(([at, len]) => [at, at + len]);
  const out: { word: string; hot: boolean }[] = [];
  for (const m of caption.matchAll(/\S+/g)) {
    const a = m.index;
    const b = a + m[0].length;
    out.push({ word: m[0], hot: ranges.some(([x, y]) => a < y && b > x) });
  }
  return out;
}

/** The caption as display type: one span per word, the highlighted words in the accent over a soft marker stroke. */
function display(caption: string, phrases: string[], size: number, ink: string, hot: string) {
  const words = hotWords(caption, phrases);
  return (
    <div style={{ display: "flex", flexWrap: "wrap", fontFamily: "Fraunces", fontWeight: 700, fontSize: size, lineHeight: LEADING, color: ink }}>
      {words.map((w, i) => (
        <span
          key={i}
          style={{
            marginRight: i < words.length - 1 ? Math.round(size * 0.26) : 0,
            color: w.hot ? hot : ink,
            ...(w.hot ? { backgroundImage: `linear-gradient(transparent 64%, ${rgba(hot, 0.2)} 64%, ${rgba(hot, 0.2)} 92%, transparent 92%)` } : {}),
          }}
        >
          {w.word}
        </span>
      ))}
    </div>
  );
}

/** Estimated width of a label (Inter): the longer of its two lines. */
const tagWidth = (t: Term) => Math.max(t.metaphor.length * 22 * 0.56, t.term.length * 30 * 0.62) + 44;
const TAG_HEIGHT = 84;

/**
 * One slide with the caption inside the picture: the scene's calm area holds the caption as big display type on the
 * sky (no box), the key words in the slide's accent; on speech slides it is a bubble out of the character's mouth.
 * The topic chip and the counter sit in the top corners, the real terms are tags pinned to the objects by a leader
 * line, the cheat-sheet is written on the board the scene draws, and the cover keeps its swipe cue. Every position
 * comes from the scene's layout, in board units (1080x1350), scaled the way the scene SVG is (slice, centered).
 */
function integratedSlide(background: Picture, overlay: SlideOverlay, width: number, height: number, colors: CardColors, layout: SceneLayout) {
  const k = Math.max(width / 1080, height / 1350);
  const ox = (width - 1080 * k) / 2;
  const oy = (height - 1350 * k) / 2;
  const X = (v: number) => Math.round(ox + v * k);
  const Y = (v: number) => Math.round(oy + v * k);
  const z = (v: number) => Math.round(v * k);
  const { ink, paper, accent, sky } = colors;
  const bubble = layout.mouth !== null;
  const ground = bubble ? paper : sky;
  const text = readable(ink, ground, "#000000", 7);
  const hot = readable(accent, ground, ink);
  const tagHot = readable(accent, paper, ink);
  const { text: box } = layout;
  // the header row spans the caption's width, or the safe width when the caption is a bubble beside the character
  const head = bubble ? { x: 60, w: 960 } : box;
  const pinned = (overlay.terms ?? []).slice(0, layout.pins.length);
  const loose = [...(overlay.terms ?? []).slice(layout.pins.length), ...(layout.sheet ? [] : (overlay.sheet ?? []))];
  // the caption's room: the box less the beat line, the loose tags and (bubble) the padding
  const pad = bubble ? 40 : 0;
  const labelH = overlay.label ? 44 : 0;
  const looseH = loose.length ? 70 * Math.ceil(loose.length / 2) : 0;
  const room = box.h - labelH - looseH - pad * 2 - (bubble ? 10 : 0);
  const size = fitSize(overlay.caption, box.w - pad * 2, room, overlay.cover ? 88 : 64, overlay.cover ? 64 : 44);
  const phrases = overlay.highlight ?? [];
  const caption = (
    <div style={{ display: "flex", flexDirection: "column", gap: z(12) }}>
      {overlay.label ? <span style={{ fontSize: z(26), fontWeight: 700, letterSpacing: 2 * k, textTransform: "uppercase", color: hot }}>{overlay.label}</span> : null}
      {display(overlay.caption, phrases, z(size), text, hot)}
      {loose.length ? <div style={{ display: "flex", marginTop: z(8) }}>{termRow(loose, colors, z(26))}</div> : null}
    </div>
  );
  // the speech bubble's tail: from the bubble's lower left towards the mouth, stopping short of it
  const bottom = box.y + box.h;
  const mouth: Pt = layout.mouth ?? [0, 0];
  const base: [number, number] = [box.x + 70, box.x + 170];
  const tip: Pt = [mouth[0] + ((base[0] + base[1]) / 2 - mouth[0]) * 0.08, mouth[1] + (bottom - mouth[1]) * 0.08];
  const edge = (bx: number, y: number) => bx + ((tip[0] - bx) * (y - (bottom - 24))) / (tip[1] - (bottom - 24));
  const tail = `M${base[0]} ${bottom - 24} L${n1(tip[0])} ${n1(tip[1])} L${base[1]} ${bottom - 24} Z`;
  const seam = `M${n1(edge(base[0], bottom - 10) + 4)} ${bottom - 10} L${n1(edge(base[1], bottom - 10) - 4)} ${bottom - 10} L${n1(edge(base[1], bottom + 4) - 4)} ${bottom + 4} L${n1(edge(base[0], bottom + 4) + 4)} ${bottom + 4} Z`;
  const board = `0 0 1080 1350`;
  const svgStyle = { position: "absolute" as const, top: 0, left: 0, width, height };
  return (
    <div style={{ display: "flex", width: "100%", height: "100%", position: "relative", fontFamily: "Inter" }}>
      {/* eslint-disable-next-line @next/next/no-img-element -- Satori draws <img>, not next/image */}
      <img src={dataUri(background)} width={width} height={height} style={{ position: "absolute", top: 0, left: 0, width, height, objectFit: "cover" }} alt="" />
      {layout.haze ? (
        <div style={{ position: "absolute", top: 0, left: 0, width, height: Y(bottom + 120), backgroundImage: `linear-gradient(${rgba(paper, 0.82)} 0%, ${rgba(paper, 0.7)} 70%, ${rgba(paper, 0)} 100%)` }} />
      ) : null}
      <svg width={width} height={height} viewBox={board} preserveAspectRatio="xMidYMid slice" style={svgStyle}>
        {pinned.map((_, i) => {
          const { at, tag } = layout.pins[i];
          return <path key={`l${i}`} d={`M${tag[0]} ${tag[1]} L${at[0]} ${at[1]}`} stroke={ink} strokeWidth={4} strokeLinecap="round" strokeDasharray="1 9" fill="none" />;
        })}
        {pinned.map((_, i) => {
          const { at } = layout.pins[i];
          return <circle key={`d${i}`} cx={at[0]} cy={at[1]} r={11} fill={accent} stroke={paper} strokeWidth={5} />;
        })}
        {bubble ? <path d={tail} fill={paper} stroke={ink} strokeWidth={6} strokeLinejoin="round" /> : null}
      </svg>
      <div style={{ position: "absolute", top: Y(52), left: X(head.x), right: width - X(head.x + head.w), display: "flex", alignItems: "center", justifyContent: "space-between" }}>
        <span style={{ fontSize: z(26), fontWeight: 700, padding: `${z(8)}px ${z(22)}px`, borderRadius: 999, background: ink, color: paper }}>{overlay.topic}</span>
        <span style={{ display: "flex", alignItems: "baseline", gap: z(4), padding: `${z(4)}px ${z(18)}px`, borderRadius: 999, background: rgba(paper, 0.7) }}>
          <span style={{ fontFamily: "Fraunces", fontWeight: 700, fontSize: z(46), lineHeight: 1, color: tagHot }}>{String(overlay.index)}</span>
          <span style={{ fontSize: z(26), fontWeight: 700, color: rgba(ink, 0.6) }}>{`/${overlay.total}`}</span>
        </span>
      </div>
      {bubble ? (
        <div
          style={{
            position: "absolute",
            left: X(box.x),
            width: z(box.w),
            bottom: height - Y(bottom),
            display: "flex",
            padding: z(pad),
            background: paper,
            border: `${z(6)}px solid ${ink}`,
            borderRadius: z(48),
            boxShadow: `0 ${z(14)}px ${z(30)}px ${rgba(ink, 0.18)}`,
          }}
        >
          {caption}
        </div>
      ) : (
        <div style={{ position: "absolute", left: X(box.x), top: Y(box.y), width: z(box.w), display: "flex" }}>{caption}</div>
      )}
      {bubble ? (
        <svg width={width} height={height} viewBox={board} preserveAspectRatio="xMidYMid slice" style={svgStyle}>
          <path d={seam} fill={paper} />
        </svg>
      ) : null}
      {pinned.map((t, i) => {
        const [cx, cy] = layout.pins[i].tag;
        const w = tagWidth(t);
        const left = Math.min(Math.max(cx - w / 2, 24), 1056 - w);
        return (
          <div
            key={`t${i}`}
            style={{
              position: "absolute",
              left: X(left),
              top: Y(cy - TAG_HEIGHT / 2),
              width: z(w),
              height: z(TAG_HEIGHT),
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              justifyContent: "center",
              background: paper,
              border: `${z(4)}px solid ${ink}`,
              borderRadius: z(20),
              boxShadow: `0 ${z(6)}px 0 ${rgba(ink, 0.9)}`,
            }}
          >
            <span style={{ fontSize: z(22), fontWeight: 500, lineHeight: 1.1, color: rgba(ink, 0.72) }}>{t.metaphor}</span>
            <span style={{ fontSize: z(30), fontWeight: 700, lineHeight: 1.1, color: tagHot }}>{t.term}</span>
          </div>
        );
      })}
      {layout.sheet && overlay.sheet?.length ? sheetBoard(overlay.sheet, layout.sheet, colors, X, Y, z) : null}
      {overlay.hint && layout.hint ? (
        <div style={{ position: "absolute", top: Y(layout.hint[1] - 34), left: 0, width, display: "flex", justifyContent: "center" }}>
          <span style={{ fontSize: z(30), fontWeight: 700, padding: `${z(14)}px ${z(30)}px`, borderRadius: 999, background: ink, color: paper, boxShadow: `0 ${z(8)}px 0 ${accent}` }}>
            {overlay.hint}
          </span>
        </div>
      ) : null}
    </div>
  );
}

const n1 = (v: number) => Math.round(v * 10) / 10;

/**
 * The cheat-sheet rows written on the scene's board: "metáfora → termo real", as many as fit. A row too long for one
 * line at the smallest size is written in two (the metaphor, then "→ term").
 */
function sheetBoard(terms: Term[], box: SceneLayout["text"], colors: CardColors, X: (v: number) => number, Y: (v: number) => number, z: (v: number) => number) {
  const { ink, paper, accent } = colors;
  const term = readable(accent, paper, ink);
  const head = 40;
  const longest = Math.max(...terms.map((t) => t.metaphor.length + t.term.length + 3));
  const fitted = Math.floor(box.w / longest / 0.56);
  const two = fitted < 24;
  const size = two ? 26 : Math.min(30, fitted);
  const rowH = two ? 70 : Math.round(size * 1.5);
  const rows = terms.slice(0, Math.max(1, Math.floor((box.h - head) / rowH)));
  return (
    <div style={{ position: "absolute", left: X(box.x), top: Y(box.y), width: z(box.w), height: z(box.h), display: "flex", flexDirection: "column" }}>
      <span style={{ height: z(head), fontSize: z(22), fontWeight: 700, letterSpacing: 1.5 * z(1), textTransform: "uppercase", color: term }}>Metáfora → termo real</span>
      {rows.map((t) => (
        <span
          key={`${t.metaphor}:${t.term}`}
          style={{ display: "flex", flexDirection: two ? "column" : "row", alignItems: two ? "flex-start" : "baseline", gap: two ? 0 : z(10), height: z(rowH), fontSize: z(size), lineHeight: 1.15, color: ink }}
        >
          <span style={{ fontWeight: 500 }}>{t.metaphor}</span>
          <span style={{ display: "flex", gap: z(10), fontWeight: 700, color: term }}>
            <span style={{ color: rgba(ink, 0.5) }}>→</span>
            <span>{t.term}</span>
          </span>
        </span>
      ))}
    </div>
  );
}
