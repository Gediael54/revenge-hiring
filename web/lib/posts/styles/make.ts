/**
 * Making a carousel set in one style: each slide drawn (AI scene when allowed, retried up to max_ai_attempts, then
 * the code drawing of the same scene_id), re-checked, and the set checked as a whole with its PDF. A code drawing
 * that fails a check is a bug: it is logged and the set is marked as not passed (not offered for download).
 */
import { PDFDocument } from "pdf-lib";
import { carouselPdf } from "../pdfFile";
import type { Picture } from "../types";
import { checkSet, checkSlide, type CheckResult, type ImageCheck, type SlideSummary } from "./checks";
import { AI_SIDE, decode, encodePng, quantise } from "./png";
import { AI_SCENES, renderSlide, STYLE_IMPL, type Rendered } from "./render";
import type { SceneId, Script, ScriptSlide, StyleId } from "./script";

/** What the image model is asked for when the script has no scene_prompt: the scene, never text. */
export const SCENE_TEXT: Record<SceneId, string> = {
  cover: "a calm overview of the whole system, many small data blocks working in order",
  manual: "a person moving data blocks one by one by hand along a row of stations, a clock on the wall",
  repeat: "three identical machines doing the same job side by side, wasted copies",
  flow: "data blocks travelling along a branching path of stations that join again",
  fix: "many small broken pieces merging into one solid working machine with a green check",
  retry: "a data block bouncing back after a failure and trying again until it passes",
  schedule: "a big clock above a row of days, today highlighted",
  checklist: "a clipboard with three ticked items",
  code: "a code editor window",
  doc: "an open documentation page with one section highlighted",
  question: "a big speech bubble with a question mark above small data blocks",
};

/** The prompt of a slide's scene: the style's master prompt with the scene in it, cut to plain characters. */
export function scenePromptOf(style: StyleId, slide: ScriptSlide): string {
  const scene = (slide.scene_prompt || SCENE_TEXT[slide.scene_id]).replace(/[^\p{L}\p{N} .,;:'()+#/-]/gu, " ").replace(/\s+/g, " ").trim().slice(0, 400);
  return STYLE_IMPL[style].prompt.replaceAll("{scene}", scene);
}

/** Calls the image model once for a prompt (lib/posts/gateway.ts behind it); throws on any failure. */
export type SceneGateway = (prompt: string) => Promise<Picture>;
export type Log = (message: string) => void;

export type SlideOutcome = { rendered: Rendered; results: CheckResult[]; passed: boolean; source: "ai" | "code"; attempts: number; note: string };

export type SlideJob = {
  script: Script;
  index: number;
  style: StyleId;
  topic: string;
  postId: number | string;
  variant?: number;
  rules: ImageCheck[];
  gateway?: SceneGateway;
  maxAttempts?: number;
  log?: Log;
};

const passedAll = (rs: CheckResult[]) => rs.every((r) => r.passed);
const failed = (rs: CheckResult[]) => rs.filter((r) => !r.passed).map((r) => `${r.id}: ${r.detail}`).join("; ");
const reason = (e: unknown) => (e instanceof Error ? e.message : String(e));

/** One slide: AI scene -> AI again -> code drawing. */
export async function makeSlide(job: SlideJob): Promise<SlideOutcome> {
  const slide = job.script.slides[job.index];
  const base = { script: job.script, index: job.index, style: job.style, topic: job.topic, postId: job.postId, variant: job.variant };
  const notes: string[] = [];
  let attempts = 0;
  if (job.gateway && AI_SCENES.includes(slide.scene_id)) {
    const palette = job.rules.find((r) => r.kind === "palette");
    const tolerance = typeof palette?.params.tolerance === "number" ? palette.params.tolerance : 60;
    const prompt = scenePromptOf(job.style, slide);
    for (attempts = 1; attempts <= (job.maxAttempts ?? 2); attempts++) {
      try {
        const q = quantise(decode(await job.gateway(prompt)), STYLE_IMPL[job.style].palette, tolerance);
        const rendered = renderSlide({ ...base, ai: encodePng(q.rgba, AI_SIDE, AI_SIDE), aiShare: q.share });
        const results = checkSlide(job.rules, rendered, job.script);
        if (passedAll(results)) return { rendered, results, passed: true, source: "ai", attempts, note: "" };
        notes.push(`IA ${attempts}: ${failed(results)}`);
      } catch (e) {
        notes.push(`IA ${attempts}: ${reason(e)}`);
      }
    }
    attempts--;
  }
  const rendered = renderSlide(base);
  const results = checkSlide(job.rules, rendered, job.script);
  const passed = passedAll(results);
  if (!passed) (job.log ?? console.error)(`carousel ${job.style} slide ${job.index + 1} (${slide.scene_id}): code drawing failed the re-check: ${failed(results)}`);
  return { rendered, results, passed, source: "code", attempts, note: notes.join(" | ").slice(0, 300) };
}

export type SetOutcome = { slides: SlideOutcome[]; results: CheckResult[]; passed: boolean; pdf: Uint8Array };

/** The PDF of the slides and the set checks over it, added to the slides' own results. */
export async function finishSet(
  rules: ImageCheck[],
  script: Script,
  pngs: Uint8Array[],
  summaries: SlideSummary[],
  slideResults: CheckResult[],
  title: string,
): Promise<Omit<SetOutcome, "slides">> {
  const pdf = await carouselPdf(pngs, 1080, 1350, title);
  const pages = (await PDFDocument.load(pdf)).getPageCount();
  const results = [...slideResults, ...checkSet(rules, summaries, script, { pages, bytes: pdf.length })];
  return { results, passed: passedAll(results), pdf };
}

/** Every slide of the script in one style (the AI calls run side by side), then the set checks. */
export async function makeSet(job: Omit<SlideJob, "index" | "variant"> & { variants?: number[]; title: string }): Promise<SetOutcome> {
  const slides = await Promise.all(job.script.slides.map((_, index) => makeSlide({ ...job, index, variant: job.variants?.[index] ?? 0 })));
  const done = await finishSet(job.rules, job.script, slides.map((s) => s.rendered.png), slides.map((s) => s.rendered.layout), slides.flatMap((s) => s.results), job.title);
  return { slides, ...done };
}
