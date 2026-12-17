/**
 * The final post image: the background (AI illustration or code drawing) with our own title box on top, rendered
 * to PNG by next/og (Satori + resvg). The text is drawn with the fonts in lib/posts/fonts, so accents are exact.
 */
import { readFile } from "node:fs/promises";
import { join } from "node:path";
import { ImageResponse } from "next/og";
import { PALETTE, type Bar } from "./background";
import { cardColors, DEFAULT_THEME, type CardColors } from "./theme";
import type { Picture } from "./types";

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

/** What the card of a carousel slide says. `label` names the story beat ("O problema"); empty on the cover. */
export type SlideOverlay = { caption: string; topic: string; label: string; index: number; total: number; cover: boolean; hint: string };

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
 * One carousel slide: the scene with the carousel's own card on top: a light card with a soft shadow and a strip in
 * the slide's accent, the topic chip, the story beat, a big counter "2/8" and the caption in Fraunces. The card sits
 * at the bottom with the same margins on every slide.
 */
export async function composeSlide(
  background: Picture,
  overlay: SlideOverlay,
  width: number,
  height: number,
  colors: CardColors = cardColors(DEFAULT_THEME, "cover"),
): Promise<Uint8Array> {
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
  const res = new ImageResponse(element, { width, height, fonts: await loadFonts() });
  return new Uint8Array(await res.arrayBuffer());
}
