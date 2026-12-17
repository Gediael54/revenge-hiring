/**
 * The Script contract of a carousel (docs/carousel-engine.md, "Contracts"): what the robot (or a person) writes and
 * the renderers draw. Versioned: a change of shape bumps SCRIPT_VERSION. parseScript refuses anything outside the
 * contract (unknown kind, style or scene_id, a scene its kind does not allow, text longer than the drawing holds).
 */
import type { CarouselScript, SlideKind as StoryKind } from "../types";

export const SCRIPT_VERSION = 1;

/** The four styles the person picks from (editorial was removed). */
export const STYLES = ["sistema", "isometrico", "rabisco", "diagrama"] as const;
export type StyleId = (typeof STYLES)[number];
export const STYLE_LABELS: Record<StyleId, string> = {
  sistema: "Sistema",
  isometrico: "Isométrico",
  rabisco: "Rabisco à mão",
  diagrama: "Diagrama",
};
export const isStyle = (v: unknown): v is StyleId => typeof v === "string" && (STYLES as readonly string[]).includes(v);

/** Tip kinds, then the story kinds that stay valid. */
export const TIP_KINDS = ["cover", "problem", "why", "fix", "before_after", "doc", "question"] as const;
export const STORY_KINDS = ["turn", "how", "lesson"] as const;
export const KINDS = [...TIP_KINDS, ...STORY_KINDS] as const;
export type Kind = (typeof KINDS)[number];

/** The closed vocabulary of scenes: every style draws every one of them. */
export const SCENE_IDS = ["cover", "manual", "repeat", "flow", "fix", "retry", "schedule", "checklist", "code", "doc", "question"] as const;
export type SceneId = (typeof SCENE_IDS)[number];

/** Which scenes each kind may show ("Images follow the story"). */
export const KIND_SCENES: Record<Kind, readonly SceneId[]> = {
  cover: ["cover"],
  problem: ["manual", "repeat", "retry", "flow"],
  why: ["checklist", "flow", "repeat", "manual"],
  fix: ["fix", "flow", "retry", "schedule"],
  before_after: ["code"],
  doc: ["doc"],
  question: ["question"],
  turn: ["fix"],
  how: ["flow", "schedule", "retry"],
  lesson: ["checklist"],
};

/** The beat's name on the slide; the cover has none (its caption is the title). */
export const KIND_LABELS: Record<Kind, string> = {
  cover: "",
  problem: "O problema",
  why: "Por quê",
  fix: "A solução",
  before_after: "Antes e depois",
  doc: "Na documentação",
  question: "E você?",
  turn: "A virada",
  how: "Como funciona",
  lesson: "A lição",
};

/**
 * What the drawing guarantees to fit (the robot's rules must stay within these). Captions: carousel_rules'
 * caption_max_chars (95). Terms are short technical words with a short gloss.
 */
export const LIMITS = {
  slidesMin: 3,
  slidesMax: 10,
  titleMax: 120,
  captionMax: 95,
  termsMax: 3,
  termMax: 24,
  termLabelMax: 40,
  labelsMax: 5,
  labelMax: 12,
  codeLinesMax: 9,
  codeLineMax: 56,
  urlMax: 160,
  promptMax: 400,
} as const;

export type Term = { term: string; label: string };
/** Only on before_after (the robot's contract): both blocks and their language. */
export type Code = { language?: string; before?: string; after?: string };
/** The tip the script came from (robot, optional): the doc slide shows doc_url and doc_section. */
export type Tip = { id: string; technology: string; feature: string; feature_code: string; doc_url: string; doc_section: string; problem_ref: string };
export type ScriptSlide = {
  kind: Kind;
  caption: string;
  scene_id: SceneId;
  terms: Term[];
  code?: Code;
  /** optional, not in the spec: short names of the scene's objects (the flow's steps, the checklist's items) */
  labels?: string[];
  /** optional free text for the image model; never drawn */
  scene_prompt?: string;
};
export type Script = {
  version: number;
  publication_title: string;
  style_hint?: StyleId;
  slides: ScriptSlide[];
  tip?: Tip;
};

export class ScriptError extends Error {
  constructor(public readonly problems: string[]) {
    super(`script inválido: ${problems.join("; ")}`);
  }
}

const isObj = (v: unknown): v is Record<string, unknown> => !!v && typeof v === "object" && !Array.isArray(v);
const text = (v: unknown): v is string => typeof v === "string" && v.trim().length > 0;

function codeLines(v: unknown, where: string, bad: string[]): string | undefined {
  if (v === undefined) return undefined;
  if (!text(v)) return void bad.push(`${where}: código vazio`);
  const lines = v.replace(/\s+$/, "").split("\n");
  if (lines.length > LIMITS.codeLinesMax) bad.push(`${where}: mais de ${LIMITS.codeLinesMax} linhas`);
  if (lines.some((l) => l.length > LIMITS.codeLineMax)) bad.push(`${where}: linha com mais de ${LIMITS.codeLineMax} caracteres`);
  return v.replace(/\s+$/, "");
}

function slideOf(raw: unknown, i: number, bad: string[]): ScriptSlide {
  const at = `slide ${i + 1}`;
  const s = isObj(raw) ? raw : {};
  if (!isObj(raw)) bad.push(`${at}: não é um objeto`);
  const kind = (KINDS as readonly string[]).includes(s.kind as string) ? (s.kind as Kind) : null;
  if (!kind) bad.push(`${at}: kind desconhecido (${String(s.kind)})`);
  const scene = (SCENE_IDS as readonly string[]).includes(s.scene_id as string) ? (s.scene_id as SceneId) : null;
  if (!scene) bad.push(`${at}: scene_id desconhecido (${String(s.scene_id)})`);
  if (kind && scene && !KIND_SCENES[kind].includes(scene)) bad.push(`${at}: ${kind} não mostra a cena ${scene}`);
  if (!text(s.caption)) bad.push(`${at}: legenda vazia`);
  else if (s.caption.length > LIMITS.captionMax) bad.push(`${at}: legenda com mais de ${LIMITS.captionMax} caracteres`);
  const terms = Array.isArray(s.terms) ? s.terms : [];
  if (s.terms !== undefined && !Array.isArray(s.terms)) bad.push(`${at}: terms não é uma lista`);
  if (terms.length > LIMITS.termsMax) bad.push(`${at}: mais de ${LIMITS.termsMax} termos`);
  const termList = terms.map((t, j): Term => {
    const ok = isObj(t) && text(t.term) && text(t.label);
    if (!ok) bad.push(`${at}: termo ${j + 1} sem term e label`);
    const term = ok ? (t.term as string) : "";
    const label = ok ? (t.label as string) : "";
    if (term.length > LIMITS.termMax) bad.push(`${at}: termo "${term}" longo demais`);
    if (label.length > LIMITS.termLabelMax) bad.push(`${at}: explicação de "${term}" longa demais`);
    return { term, label };
  });
  const out: ScriptSlide = { kind: kind ?? "cover", caption: String(s.caption ?? ""), scene_id: scene ?? "cover", terms: termList };
  if (s.code !== undefined) {
    const c = isObj(s.code) ? s.code : {};
    if (!isObj(s.code)) bad.push(`${at}: code não é um objeto`);
    out.code = { language: typeof c.language === "string" ? c.language : undefined, before: codeLines(c.before, `${at} antes`, bad), after: codeLines(c.after, `${at} depois`, bad) };
  }
  if (kind === "before_after" && !(out.code?.before && out.code.after)) bad.push(`${at}: antes e depois precisam de código`);
  if (scene === "code" && !(out.code?.before || out.code?.after)) bad.push(`${at}: a cena code precisa de código`);
  if (s.labels !== undefined) {
    const labels = Array.isArray(s.labels) ? s.labels : [];
    if (!Array.isArray(s.labels) || labels.length > LIMITS.labelsMax || !labels.every((l) => text(l) && l.length <= LIMITS.labelMax))
      bad.push(`${at}: labels fora do limite (até ${LIMITS.labelsMax}, ${LIMITS.labelMax} caracteres)`);
    out.labels = labels.map(String);
  }
  if (s.scene_prompt !== undefined) out.scene_prompt = String(s.scene_prompt).slice(0, LIMITS.promptMax);
  return out;
}

const TIP_KEYS = ["id", "technology", "feature", "feature_code", "doc_url", "doc_section", "problem_ref"] as const;

function tipOf(raw: unknown, bad: string[]): Tip | undefined {
  const t = isObj(raw) ? raw : {};
  if (!TIP_KEYS.every((k) => typeof t[k] === "string")) return void bad.push("tip incompleta");
  if (!/^https:\/\//.test(t.doc_url as string) || (t.doc_url as string).length > LIMITS.urlMax) bad.push("tip.doc_url inválida");
  return Object.fromEntries(TIP_KEYS.map((k) => [k, t[k]])) as Tip;
}

/** The script, checked against the contract; throws ScriptError with every problem found. */
export function parseScript(raw: unknown): Script {
  const bad: string[] = [];
  const r = isObj(raw) ? raw : {};
  if (r.version !== SCRIPT_VERSION) bad.push(`versão ${String(r.version)} desconhecida`);
  if (!text(r.publication_title)) bad.push("sem título da publicação");
  else if (r.publication_title.length > LIMITS.titleMax) bad.push(`título com mais de ${LIMITS.titleMax} caracteres`);
  if (r.style_hint !== undefined && !isStyle(r.style_hint)) bad.push(`estilo desconhecido (${String(r.style_hint)})`);
  const slides = Array.isArray(r.slides) ? r.slides : [];
  if (slides.length < LIMITS.slidesMin || slides.length > LIMITS.slidesMax) bad.push(`de ${LIMITS.slidesMin} a ${LIMITS.slidesMax} slides`);
  const parsed = slides.map((s, i) => slideOf(s, i, bad));
  const tip = r.tip === undefined ? undefined : tipOf(r.tip, bad);
  if (bad.length) throw new ScriptError(bad);
  return {
    version: SCRIPT_VERSION,
    publication_title: r.publication_title as string,
    ...(r.style_hint ? { style_hint: r.style_hint as StyleId } : {}),
    slides: parsed,
    ...(tip ? { tip } : {}),
  };
}

const STORY_SCENES: Record<StoryKind, SceneId> = { cover: "cover", problem: "manual", turn: "fix", how: "flow", lesson: "checklist", question: "question" };
const HOW_SCENES: SceneId[] = ["flow", "schedule", "retry"];

/** A story script (metaphor + slides with free-text scenes) in the Script contract: each kind gets its scene id. */
export function fromStory(story: CarouselScript, title: string): Script {
  let how = 0;
  return {
    version: SCRIPT_VERSION,
    publication_title: (story.metaphor || title).slice(0, LIMITS.titleMax),
    slides: story.slides.map((s) => ({
      kind: s.kind,
      caption: s.caption,
      scene_id: s.kind === "how" ? HOW_SCENES[how++ % HOW_SCENES.length] : STORY_SCENES[s.kind],
      terms: [],
      scene_prompt: s.scene,
    })),
  };
}

/** The Script of a post's carousel column: the new contract when it has a version, the story shape otherwise. */
export function scriptOfPost(carousel: unknown, title: string): Script {
  if (isObj(carousel) && carousel.version !== undefined) return parseScript(carousel);
  return parseScript(fromStory(carousel as CarouselScript, title));
}
