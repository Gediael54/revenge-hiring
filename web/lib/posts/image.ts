/**
 * Makes a post's image once: background (AI through the gateway, or drawn by code), our title box on top, upload to
 * Storage under a new name, and the post row updated. A carousel post gets one image per slide and a PDF instead. Runs on the site (Vercel Function) the first time the owner
 * opens the post; see docs/posts.md for why there.
 */
import { chartLayout, codeBackground } from "./background";
import { carouselPdf, COVER_HINT, LABELS, slideBackgrounds, slideCards } from "./carousel";
import { composePostImage, composeSlide, type Overlay } from "./compose";
import { generateBackground, imagePrompt } from "./gateway";
import { themeOf } from "./theme";
import type { ImageModel, ImageSettings, Picture, Post } from "./types";

export const BUCKET = "post-images";
/** A claim older than this is considered abandoned (the request died) and can be taken again. */
export const CLAIM_MS = 2 * 60_000;

export type PostImageFields = Pick<
  Post,
  | "image_path"
  | "image_source"
  | "image_model"
  | "image_error"
  | "image_width"
  | "image_height"
  | "image_claimed_at"
  | "slide_paths"
  | "pdf_path"
> & { image_cost_usd: number | null; image_created_at: string | null };

/** What the image maker needs from the database and Storage (lib/posts/store.ts implements it with Supabase). */
export type PostStore = {
  load(id: number): Promise<Post | null>;
  /** Marks the post as being worked on; false when another request holds a fresh claim or the image exists. */
  claim(id: number, now: string, staleBefore: string): Promise<boolean>;
  settings(): Promise<{ settings: ImageSettings; model: ImageModel }>;
  upload(path: string, bytes: Uint8Array, contentType?: "image/png" | "application/pdf"): Promise<void>;
  save(id: number, fields: Partial<PostImageFields>): Promise<void>;
};

export type ImageDeps = {
  store: PostStore;
  token?: string;
  fetcher?: typeof fetch;
  now?: () => Date;
  randomId?: () => string;
  compose?: typeof composePostImage;
  composeSlide?: typeof composeSlide;
};

export type ImageOutcome = { status: "ready"; path: string } | { status: "busy" } | { status: "missing" } | { status: "error"; message: string };

type Background = { picture: Picture; source: "ai" | "code"; model: string; cost: number; note: string };

/** The background by the settings: AI when chosen, affordable and possible; the code drawing otherwise. */
export async function pickBackground(
  post: Post,
  settings: ImageSettings,
  model: ImageModel,
  token: string | undefined,
  fetcher: typeof fetch,
): Promise<Background> {
  const code = (note: string): Background => ({
    picture: { bytes: new TextEncoder().encode(codeBackground(settings.code_style, post, settings.width, settings.height)), mediaType: "image/svg+xml" },
    source: "code",
    model: "",
    cost: 0,
    note,
  });
  if (settings.source === "code") return code("");
  if (Number(model.price_usd) > Number(settings.price_cap_usd)) return code(`preço de ${model.id} acima do teto`);
  if (!token) return code("sem credencial do AI Gateway");
  try {
    const g = await generateBackground(model, imagePrompt(settings.prompt_template, post.topic_label), token, fetcher);
    return { picture: g, source: "ai", model: model.id, cost: Number(model.price_usd), note: "" };
  } catch (e) {
    return code(`IA falhou: ${e instanceof Error ? e.message : String(e)}`.slice(0, 300));
  }
}

export function overlayOf(post: Post, chart: boolean, width: number, height: number): Overlay {
  return {
    title: post.title,
    subtitle: post.subtitle,
    topic: post.topic_label,
    bars: chart ? chartLayout(post.stats, post.topic_label, width, height) : undefined,
  };
}

type Made = Pick<PostImageFields, "image_path" | "image_source" | "image_model" | "image_error"> &
  Partial<Pick<PostImageFields, "slide_paths" | "pdf_path">> & { image_cost_usd: number };

/** A single image post: one background, the title box, one PNG named <base>.png. */
async function makeSingle(post: Post, settings: ImageSettings, model: ImageModel, deps: ImageDeps, base: string): Promise<Made> {
  const bg = await pickBackground(post, settings, model, deps.token, deps.fetcher ?? fetch);
  const chart = bg.source === "code" && settings.code_style === "chart" && post.stats.length > 0;
  const png = await (deps.compose ?? composePostImage)(bg.picture, overlayOf(post, chart, settings.width, settings.height), settings.width, settings.height);
  const path = `${base}.png`;
  await deps.store.upload(path, png);
  return { image_path: path, image_source: bg.source, image_model: bg.model, image_cost_usd: bg.cost, image_error: bg.note };
}

/** A carousel post: one PNG per slide (<base>-1.png, <base>-2.png...) and the PDF of them all (<base>.pdf). */
async function makeCarousel(post: Post, settings: ImageSettings, model: ImageModel, deps: ImageDeps, base: string): Promise<Made> {
  const slides = post.carousel!.slides;
  const { width, height } = settings;
  const bg = await slideBackgrounds(post.topic_key, slides, settings, model, deps.token, deps.fetcher ?? fetch);
  const compose = deps.composeSlide ?? composeSlide;
  const cards = slideCards(slides, themeOf(settings.carousel_theme));
  const pngs = await Promise.all(
    slides.map((s, i) =>
      compose(
        bg.pictures[i],
        { caption: s.caption, topic: post.topic_label, label: LABELS[s.kind], index: i + 1, total: slides.length, cover: i === 0, hint: i === 0 ? COVER_HINT : "" },
        width,
        height,
        cards[i],
      ),
    ),
  );
  const paths = pngs.map((_, i) => `${base}-${i + 1}.png`);
  await Promise.all(pngs.map((png, i) => deps.store.upload(paths[i], png)));
  const pdfPath = `${base}.pdf`;
  await deps.store.upload(pdfPath, await carouselPdf(pngs, width, height, post.carousel!.metaphor || post.title), "application/pdf");
  return { image_path: paths[0], image_source: bg.source, image_model: bg.model, image_cost_usd: bg.cost, image_error: bg.note, slide_paths: paths, pdf_path: pdfPath };
}

export async function ensurePostImage(id: number, deps: ImageDeps): Promise<ImageOutcome> {
  const { store } = deps;
  const now = (deps.now ?? (() => new Date()))();
  const post = await store.load(id);
  if (!post) return { status: "missing" };
  if (post.image_path) return { status: "ready", path: post.image_path };
  if (!(await store.claim(id, now.toISOString(), new Date(now.getTime() - CLAIM_MS).toISOString()))) return { status: "busy" };
  try {
    const { settings, model } = await store.settings();
    const base = `${post.perfil_id}/${post.id}-${(deps.randomId ?? (() => crypto.randomUUID()))()}`;
    const carousel = post.format === "carousel" && (post.carousel?.slides.length ?? 0) > 0;
    const made = await (carousel ? makeCarousel : makeSingle)(post, settings, model, deps, base);
    await store.save(id, {
      ...made,
      image_width: settings.width,
      image_height: settings.height,
      image_created_at: now.toISOString(),
      image_claimed_at: null,
    });
    return { status: "ready", path: made.image_path! };
  } catch (e) {
    const message = (e instanceof Error ? e.message : String(e)).slice(0, 300);
    await store.save(id, { image_claimed_at: null, image_error: message });
    return { status: "error", message };
  }
}
