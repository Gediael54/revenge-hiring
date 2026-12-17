/**
 * Carousel posts: one illustration per slide (AI through the gateway with the fixed style of
 * image_settings.carousel_style, or the code-drawn scene of lib/posts/scenes.ts), our caption card on top of each,
 * and a PDF with every slide (LinkedIn publishes a carousel as a document post). See docs/posts.md, "Carousel".
 */
import { PDFDocument } from "pdf-lib";
import type { SlideOverlay } from "./compose";
import { generateBackground } from "./gateway";
import { AI_LAYOUT, howSteps, sceneLayout, sceneSvg, type SceneLayout } from "./scenes";
import { cardColors, DEFAULT_THEME, sceneName, themeOf, type CardColors, type CarouselTheme } from "./theme";
import type { ImageModel, ImageSettings, Picture, Slide, SlideKind, Term } from "./types";

/** The beat's name on the card; the cover has none (its caption is the title). */
export const LABELS: Record<SlideKind, string> = {
  cover: "",
  problem: "O problema",
  turn: "A virada",
  how: "Como funciona",
  lesson: "A lição",
  question: "E você?",
};

/** Under the cover's title: tells people a story follows. */
export const COVER_HINT = "Deslize para ver a história →";

/** The prompt of one slide: the fixed style with the scene in it, cut to plain characters (no markup, no URLs). */
export function scenePrompt(style: string, scene: string): string {
  const clean = scene
    .replace(/[^\p{L}\p{N} .,;:'()+#/-]/gu, " ")
    .replace(/\s+/g, " ")
    .trim()
    .slice(0, 400);
  return style.replaceAll("{scene}", clean || "the character smiling at the viewer");
}

const svgPicture = (svg: string): Picture => ({ bytes: new TextEncoder().encode(svg), mediaType: "image/svg+xml" });

/** The "metáfora → termo real" cheat-sheet: every slide's terms in order, each real term once (case ignored). */
export function cheatSheet(slides: Slide[]): Term[] {
  const seen = new Set<string>();
  return slides
    .flatMap((s) => s.terms ?? [])
    .filter((t) => {
      const key = t.term.toLowerCase();
      return seen.has(key) ? false : (seen.add(key), true);
    });
}

/** Which slide carries the cheat-sheet board: the last one, when the script has terms. */
const sheetOn = (slides: Slide[], i: number) => i === slides.length - 1 && cheatSheet(slides).length > 0;

/**
 * Every slide drawn by code, from its kind (and its place among the "how" slides). With the integrated layout the
 * last slide draws the cheat-sheet board when there are terms.
 */
export function codeScenes(topicKey: string, slides: Slide[], width: number, height: number, theme: CarouselTheme = DEFAULT_THEME): Picture[] {
  const steps = howSteps(slides.map((s) => s.kind));
  return slides.map((s, i) => svgPicture(sceneSvg(s.kind, steps[i], topicKey, width, height, theme, sheetOn(slides, i))));
}

/**
 * Where the composer puts each slide's text: null for the card layout; with the integrated layout the scene's own
 * layout on a code drawing, or the generic one on an AI background (calm top, labels in a row).
 */
export function slideLayouts(slides: Slide[], theme: CarouselTheme, source: "ai" | "code"): (SceneLayout | null)[] {
  const steps = howSteps(slides.map((s) => s.kind));
  return slides.map((s, i) => (theme.caption_layout === "card" ? null : source === "ai" ? AI_LAYOUT : sceneLayout(s.kind, steps[i], sheetOn(slides, i))));
}

/**
 * The words drawn in the accent: the script's highlight when it is in the caption, else the slide's terms (metaphor
 * or real term) found in it, else the topic's name.
 */
export function highlights(slide: Slide, topic: string): string[] {
  const has = (p: string) => p.trim() !== "" && slide.caption.toLowerCase().includes(p.trim().toLowerCase());
  if (slide.highlight && has(slide.highlight)) return [slide.highlight];
  const terms = (slide.terms ?? []).flatMap((t) => [t.metaphor, t.term]).filter(has);
  return terms.length ? terms : has(topic) ? [topic] : [];
}

/** What each slide says: caption, beat, counter, the cover's swipe cue, highlights, terms and (last) the cheat-sheet. */
export function slideOverlays(slides: Slide[], topic: string): SlideOverlay[] {
  const sheet = cheatSheet(slides);
  return slides.map((s, i) => ({
    caption: s.caption,
    topic,
    label: LABELS[s.kind],
    index: i + 1,
    total: slides.length,
    cover: i === 0,
    hint: i === 0 ? COVER_HINT : "",
    highlight: highlights(s, topic),
    terms: s.terms ?? [],
    sheet: i === slides.length - 1 ? sheet : [],
  }));
}

/** The card colors of every slide: the accent follows the slide's scene, the same with AI or code backgrounds. */
export function slideCards(slides: Slide[], theme: CarouselTheme = DEFAULT_THEME): CardColors[] {
  const steps = howSteps(slides.map((s) => s.kind));
  return slides.map((s, i) => cardColors(theme, sceneName(s.kind, steps[i])));
}

export type SlideBackgrounds = { pictures: Picture[]; source: "ai" | "code"; model: string; cost: number; note: string };

const reason = (e: unknown) => (e instanceof Error ? e.message : String(e));

/**
 * The backgrounds of all slides. AI only when chosen, affordable and possible; the calls run side by side. If any
 * slide fails, every slide is drawn by code, so the story keeps one style (what was already paid is still counted).
 */
export async function slideBackgrounds(
  topicKey: string,
  slides: Slide[],
  settings: ImageSettings,
  model: ImageModel,
  token: string | undefined,
  fetcher: typeof fetch,
): Promise<SlideBackgrounds> {
  const code = (note: string, cost = 0): SlideBackgrounds => ({
    pictures: codeScenes(topicKey, slides, settings.width, settings.height, themeOf(settings.carousel_theme)),
    source: "code",
    model: "",
    cost,
    note,
  });
  const price = Number(model.price_usd);
  if (settings.source === "code") return code("");
  if (price > Number(settings.price_cap_usd)) return code(`preço de ${model.id} acima do teto`);
  if (!token) return code("sem credencial do AI Gateway");
  const results = await Promise.allSettled(
    slides.map((s) => generateBackground(model, scenePrompt(settings.carousel_style, s.scene), token, fetcher)),
  );
  const paid = Math.round(results.filter((r) => r.status === "fulfilled").length * price * 10_000) / 10_000;
  const failed = results.find((r): r is PromiseRejectedResult => r.status === "rejected");
  if (failed) return code(`IA falhou: ${reason(failed.reason)}`.slice(0, 300), paid);
  return {
    pictures: results.map((r) => (r as PromiseFulfilledResult<Picture>).value),
    source: "ai",
    model: model.id,
    cost: paid,
    note: "",
  };
}

/**
 * The PDF LinkedIn takes as a document post: one page per slide, the page the size of the slide. No producer or
 * date metadata (the person publishes it as theirs); the title is the metaphor.
 */
export async function carouselPdf(pngs: Uint8Array[], width: number, height: number, title: string): Promise<Uint8Array> {
  const pdf = await PDFDocument.create({ updateMetadata: false });
  pdf.setTitle(title);
  for (const png of pngs) {
    const image = await pdf.embedPng(png);
    pdf.addPage([width, height]).drawImage(image, { x: 0, y: 0, width, height });
  }
  return pdf.save();
}
