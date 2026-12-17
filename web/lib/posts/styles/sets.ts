/**
 * The carousel sets of a post, made on request from the post screen: one set per style, each stored under its own
 * immutable names, recorded in posts.image_sets with the re-check results. Downloads are offered only for a set
 * that passed. "Refazer este quadro" redraws one slide (a new seed) and re-checks the set. See docs/posts.md.
 */
import { generateBackground } from "../gateway";
import type { ImageModel, ImageSettings, Post } from "../types";
import { checksOf, type CheckResult, type ImageCheck } from "./checks";
import { finishSet, makeSet, makeSlide, type Log, type SceneGateway } from "./make";
import { STYLE_IMPL } from "./render";
export { cleanTitle, pdfName } from "./title";
import { isStyle, scriptOfPost, type Kind, type SceneId, type Script, type StyleId } from "./script";

export type ImageSet = {
  style: StyleId;
  palette_version: string;
  slide_paths: string[];
  sources: ("ai" | "code")[];
  scenes: SceneId[];
  kinds: Kind[];
  /** how many times each slide was redone: part of its seed */
  variants: number[];
  results: CheckResult[];
  passed: boolean;
  cost_usd: number;
  note: string;
  created_at: string;
};

export type CarouselStore = {
  load(id: number): Promise<Post | null>;
  settings(): Promise<{ settings: ImageSettings; model: ImageModel }>;
  /** rows of image_checks (the defaults when the table is empty) */
  checks(): Promise<unknown>;
  upload(path: string, bytes: Uint8Array, contentType?: "image/png" | "application/pdf"): Promise<void>;
  /** a stored slide, to rebuild the set's PDF after one slide is redone */
  download(path: string): Promise<Uint8Array>;
  saveSets(id: number, sets: Record<string, ImageSet>, style: StyleId): Promise<void>;
  /** the profile's last style: the default of the selector next time */
  rememberStyle(perfilId: string, style: StyleId): Promise<void>;
  saveTitle(id: number, title: string): Promise<void>;
};

export type SetDeps = { store: CarouselStore; token?: string; fetcher?: typeof fetch; now?: () => Date; randomId?: () => string; log?: Log };

export type SetResult = { status: "ready"; passed: boolean } | { status: "missing" } | { status: "error"; message: string };

const message = (e: unknown) => (e instanceof Error ? e.message : String(e)).slice(0, 300);

/** The sets stored on a post, keyed by style (anything unknown is dropped). */
export function setsOf(post: Pick<Post, "image_sets">): Partial<Record<StyleId, ImageSet>> {
  const raw = post.image_sets && typeof post.image_sets === "object" ? post.image_sets : {};
  return Object.fromEntries(Object.entries(raw).filter(([k]) => isStyle(k))) as Partial<Record<StyleId, ImageSet>>;
}

/** The title of the publication: the person's, else the script's, else the post's. */
export function publicationTitle(post: Pick<Post, "publication_title" | "carousel" | "title">): string {
  const fromScript = (post.carousel as { publication_title?: unknown } | null)?.publication_title;
  return post.publication_title || (typeof fromScript === "string" && fromScript) || (post.carousel as { metaphor?: string } | null)?.metaphor || post.title;
}

/** The AI scene maker when AI is chosen, affordable and possible; none otherwise (code drawing only). */
export function sceneGateway(settings: ImageSettings, model: ImageModel, token: string | undefined, fetcher: typeof fetch): SceneGateway | undefined {
  if (settings.source !== "ai" || !token || Number(model.price_usd) > Number(settings.price_cap_usd)) return undefined;
  return (prompt) => generateBackground(model, prompt, token, fetcher);
}

type Loaded = { post: Post; script: Script; rules: ImageCheck[]; gateway?: SceneGateway; settings: ImageSettings; model: ImageModel };

async function prepare(id: number, deps: SetDeps): Promise<Loaded | null> {
  const post = await deps.store.load(id);
  if (!post || post.format !== "carousel" || !post.carousel) return null;
  const { settings, model } = await deps.store.settings();
  return {
    post,
    script: scriptOfPost(post.carousel, post.title),
    rules: checksOf(await deps.store.checks()),
    gateway: sceneGateway(settings, model, deps.token, deps.fetcher ?? fetch),
    settings,
    model,
  };
}

const price = (l: Loaded, aiCalls: number) => Math.round(aiCalls * Number(l.model.price_usd) * 10_000) / 10_000;

/** Makes (again) the set of a style: every slide, the checks, the upload, the record. */
export async function generateSet(id: number, style: StyleId, deps: SetDeps): Promise<SetResult> {
  try {
    const l = await prepare(id, deps);
    if (!l) return { status: "missing" };
    const now = (deps.now ?? (() => new Date()))();
    const made = await makeSet({
      script: l.script,
      style,
      topic: l.post.topic_label,
      postId: l.post.id,
      rules: l.rules,
      gateway: l.gateway,
      maxAttempts: l.settings.max_ai_attempts ?? 2,
      log: deps.log,
      title: publicationTitle(l.post),
    });
    const base = `${l.post.perfil_id}/${l.post.id}-${style}-${(deps.randomId ?? (() => crypto.randomUUID()))()}`;
    const paths = made.slides.map((_, i) => `${base}-${i + 1}.png`);
    await Promise.all(made.slides.map((s, i) => deps.store.upload(paths[i], s.rendered.png)));
    const set: ImageSet = {
      style,
      palette_version: STYLE_IMPL[style].paletteVersion,
      slide_paths: paths,
      sources: made.slides.map((s) => s.source),
      scenes: made.slides.map((s) => s.rendered.layout.sceneId),
      kinds: made.slides.map((s) => s.rendered.layout.kind),
      variants: made.slides.map(() => 0),
      results: made.results,
      passed: made.passed,
      cost_usd: price(l, made.slides.reduce((n, s) => n + s.attempts, 0)),
      note: made.slides.map((s) => s.note).filter(Boolean).join(" | ").slice(0, 300),
      created_at: now.toISOString(),
    };
    await deps.store.saveSets(id, { ...setsOf(l.post), [style]: set }, style);
    await deps.store.rememberStyle(l.post.perfil_id, style);
    return { status: "ready", passed: set.passed };
  } catch (e) {
    return { status: "error", message: message(e) };
  }
}

/** Redraws one slide of a set with a new seed (and AI again when chosen), then re-checks the whole set. */
export async function redoSlide(id: number, style: StyleId, index: number, deps: SetDeps): Promise<SetResult> {
  try {
    const l = await prepare(id, deps);
    const set = l ? setsOf(l.post)[style] : undefined;
    if (!l || !set || !set.slide_paths[index]) return { status: "missing" };
    const variant = (set.variants[index] ?? 0) + 1;
    const slide = await makeSlide({ script: l.script, index, style, topic: l.post.topic_label, postId: l.post.id, variant, rules: l.rules, gateway: l.gateway, maxAttempts: l.settings.max_ai_attempts ?? 2, log: deps.log });
    const path = set.slide_paths[index].replace(/(-\d+)?(-r\d+)?\.png$/, `$1-r${variant}.png`);
    await deps.store.upload(path, slide.rendered.png);
    const pngs = await Promise.all(set.slide_paths.map((p, i) => (i === index ? slide.rendered.png : deps.store.download(p))));
    const summaries = set.scenes.map((sceneId, i) => (i === index ? slide.rendered.layout : { style: set.style, paletteVersion: set.palette_version, sceneId, kind: set.kinds[i] }));
    const others = set.results.filter((r) => r.slide !== null && r.slide !== index + 1);
    const done = await finishSet(l.rules, l.script, pngs, summaries, [...others, ...slide.results], publicationTitle(l.post));
    const next: ImageSet = {
      ...set,
      slide_paths: set.slide_paths.map((p, i) => (i === index ? path : p)),
      sources: set.sources.map((s, i) => (i === index ? slide.source : s)),
      variants: set.variants.map((v, i) => (i === index ? variant : v)),
      results: done.results.sort((a, b) => (a.slide ?? 99) - (b.slide ?? 99)),
      passed: done.passed,
      cost_usd: set.cost_usd + price(l, slide.attempts),
      note: slide.note || set.note,
    };
    await deps.store.saveSets(id, { ...setsOf(l.post), [style]: next }, style);
    return { status: "ready", passed: next.passed };
  } catch (e) {
    return { status: "error", message: message(e) };
  }
}

/** The sets as the post screen shows them: public URLs, the failed checks in words, the AI note. */
export function studioSets(post: Pick<Post, "image_sets">, url: (path: string) => string) {
  return Object.fromEntries(
    Object.entries(setsOf(post)).map(([style, set]) => [
      style,
      {
        urls: set.slide_paths.map(url),
        passed: set.passed,
        problems: set.results.filter((r) => !r.passed).map((r) => `${r.slide ? `Quadro ${r.slide}` : "Conjunto"} · ${r.label}${r.detail ? `: ${r.detail}` : ""}`),
        aiNote: set.note,
      },
    ]),
  ) as Partial<Record<StyleId, { urls: string[]; passed: boolean; problems: string[]; aiNote: string }>>;
}

/** The design the selector opens on: the post's shown set, else the profile's last choice, else Sistema. */
export function startStyle(post: Pick<Post, "image_style">, profileStyle: unknown): StyleId {
  return [post.image_style, profileStyle].find(isStyle) ?? "sistema";
}
