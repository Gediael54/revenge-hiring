/** Scripts at the limits of the contract (script.ts, LIMITS): the longest text every slide may carry. */
import { KIND_SCENES, KINDS, LIMITS, parseScript, SCENE_IDS, type Kind, type SceneId, type Script, type ScriptSlide } from "@/lib/posts/styles/script";

/** 95 characters, accents included: the longest caption carousel_rules accepts. */
export const LONGEST = "Quando a carga atrasa, o time inteiro espera e ninguém sabe dizer qual etapa quebrou à noite!";
export const longest = (n: number, seed: string) => (seed + " ").repeat(Math.ceil(n / (seed.length + 1))).slice(0, n).trim();

const TERMS = [
  { term: "stop_after_attempt_ação", label: longest(LIMITS.termLabelMax, "espera crescente à mão") },
  { term: "wait_exponential_backoff", label: longest(LIMITS.termLabelMax, "exceção não registrada") },
  { term: "retry_if_exception_type", label: longest(LIMITS.termLabelMax, "três tentativas no máximo") },
];
const CODE_LINE = (i: number) => `${"    ".repeat(i % 3)}${"resposta = buscar_vagas(" + i + ")"}`.padEnd(LIMITS.codeLineMax, "#").slice(0, LIMITS.codeLineMax);
const CODE = Array.from({ length: LIMITS.codeLinesMax }, (_, i) => CODE_LINE(i)).join("\n");

/** The first kind that may show the scene. */
export const kindFor = (scene: SceneId): Kind => KINDS.find((k) => k !== "cover" && KIND_SCENES[k].includes(scene)) ?? "cover";

export function stressSlide(scene: SceneId): ScriptSlide {
  const kind = scene === "cover" ? "cover" : kindFor(scene);
  return {
    kind,
    caption: LONGEST.slice(0, LIMITS.captionMax),
    scene_id: scene,
    terms: TERMS.slice(0, scene === "code" ? 2 : LIMITS.termsMax).map((t) => ({ term: t.term.slice(0, LIMITS.termMax), label: t.label })),
    labels: Array.from({ length: LIMITS.labelsMax }, (_, i) => `etapa_${"çãoé"[i % 4]}${"x".repeat(LIMITS.labelMax)}`.slice(0, LIMITS.labelMax)),
    ...(scene === "code" ? { code: { language: "python", before: CODE, after: CODE } } : {}),
  };
}

/** A script with the longest cover, then the scene at its limits. */
export function stressScript(scene: SceneId): Script {
  return parseScript({
    version: 1,
    publication_title: longest(LIMITS.titleMax, "Título da publicação"),
    slides: [stressSlide("cover"), stressSlide(scene), { kind: "question", caption: LONGEST, scene_id: "question", terms: [] }],
    tip: {
      id: "t",
      technology: "python",
      feature: "x",
      feature_code: "stop_after_attempt_ação",
      doc_url: ("https://tenacity.readthedocs.io/" + "a/".repeat(80)).slice(0, LIMITS.urlMax),
      doc_section: "Waiting before retrying, ação",
      problem_ref: "https://stackoverflow.com/q/1",
    },
  });
}

export const SCENES = SCENE_IDS;
