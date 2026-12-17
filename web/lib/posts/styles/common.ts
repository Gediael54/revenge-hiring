/** Small pieces every style uses the same way. */
import type { ScriptSlide, Tip } from "./script";
import { fit, type FontId } from "./text";

/** The words of the caption that are terms of the slide or the tip's feature: drawn highlighted (marker or colour, by style). */
export function highlightWords(slide: ScriptSlide, tip?: Tip): string[] {
  const words = new Set(slide.caption.toLowerCase().split(/\s+/).map((w) => w.replace(/[^\p{L}\p{N}_@.]/gu, "").replace(/^\.+|\.+$/g, "")));
  const wanted = [...slide.terms.map((t) => t.term), ...(tip ? [tip.feature_code] : [])];
  return wanted.flatMap((t) => t.split(/\s+/)).filter((w) => words.has(w.toLowerCase()));
}

/** Where the caption starts: at `top`, or so that it ends at `bottom` (the cover's title sits above the hint). */
export function captionBox(
  font: FontId,
  text: string,
  size: number,
  floor: number,
  maxWidth: number,
  maxLines: number,
  lineHeight: number,
  tracking: number,
  at: { top?: number; bottom?: number },
): { y: number; h: number } {
  const r = fit(font, text, size, floor, maxWidth, maxLines, tracking);
  const h = r.lines.length * r.size * lineHeight;
  return { y: at.top ?? at.bottom! - h, h };
}
