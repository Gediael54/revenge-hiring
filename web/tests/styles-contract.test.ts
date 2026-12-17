// @vitest-environment node
// The Script contract (docs/carousel-engine.md, "Contracts") and its agreement with the robot's schema and fixtures
// (copied from feature/tip-script: tests/fixtures/tip_script/).
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import {
  fromStory,
  isStyle,
  KIND_LABELS,
  KIND_SCENES,
  KINDS,
  LIMITS,
  parseScript,
  SCENE_IDS,
  ScriptError,
  scriptOfPost,
  STYLE_LABELS,
  STYLES,
  TIP_KINDS,
} from "@/lib/posts/styles/script";
import type { CarouselScript } from "@/lib/posts/types";

const read = (name: string) => JSON.parse(readFileSync(join(__dirname, "fixtures", name), "utf8"));
const FIXTURES = ["tip-script-python-tenacity.json", "tip-script-airflow-pools.json"];
const SCHEMA = read("tip-script.schema.json");
const slideSchema = SCHEMA.properties.slides.items;

const cover = { kind: "cover", caption: "Capa", scene_id: "cover", terms: [] };
const question = { kind: "question", caption: "E você?", scene_id: "question", terms: [] };
const mid = { kind: "why", caption: "Por quê", scene_id: "flow", terms: [] };
const base = (slides: unknown[], extra: Record<string, unknown> = {}) => ({ version: 1, publication_title: "Título", slides: [cover, ...(slides.length ? slides : [mid]), question], ...extra });
const problems = (raw: unknown) => {
  try {
    parseScript(raw);
  } catch (e) {
    return (e as ScriptError).problems;
  }
  return [];
};

describe("the robot's fixtures and schema", () => {
  it.each(FIXTURES)("%s passes the contract unchanged", (name) => {
    const raw = read(name);
    const s = parseScript(raw);
    expect(s.publication_title).toBe(raw.publication_title);
    expect(s.style_hint).toBe(raw.style_hint);
    expect(s.tip).toEqual(raw.tip);
    expect(s.slides.map((x) => [x.kind, x.scene_id, x.caption, x.terms])).toEqual(raw.slides.map((x: Record<string, unknown>) => [x.kind, x.scene_id, x.caption, x.terms]));
    const code = s.slides.find((x) => x.kind === "before_after")!.code!;
    expect(code.language).toBe("python");
  });

  it("every value the schema allows is in the site's vocabulary, and the robot's kind -> scene map is allowed here", () => {
    expect(SCHEMA.properties.style_hint.enum).toEqual([...STYLES]);
    expect(slideSchema.properties.kind.enum).toEqual([...TIP_KINDS]);
    for (const id of slideSchema.properties.scene_id.enum) expect(SCENE_IDS).toContain(id);
    const robot: Record<string, string[]> = { cover: ["cover"], problem: ["manual", "repeat"], why: ["flow"], fix: ["fix"], before_after: ["code"], doc: ["doc"], question: ["question"] };
    for (const [kind, scenes] of Object.entries(robot)) for (const id of scenes) expect(KIND_SCENES[kind as keyof typeof KIND_SCENES]).toContain(id);
    expect(Object.keys(slideSchema.properties.code.properties).sort()).toEqual(["after", "before", "language"]);
    expect(Object.keys(SCHEMA.properties.tip.properties).sort()).toEqual(["doc_section", "doc_url", "feature", "feature_code", "id", "problem_ref", "technology"]);
  });

  it("labels and every kind have names; the styles have Portuguese labels", () => {
    expect(KINDS.every((k) => typeof KIND_LABELS[k] === "string")).toBe(true);
    expect(STYLE_LABELS.isometrico).toBe("Isométrico");
    expect(STYLE_LABELS.rabisco).toBe("Rabisco à mão");
    expect(isStyle("diagrama")).toBe(true);
    expect(isStyle("editorial")).toBe(false);
    expect(isStyle(3)).toBe(false);
  });
});

describe("parseScript refuses anything outside the contract", () => {
  it("the whole script", () => {
    expect(problems(null)).toEqual(expect.arrayContaining(["versão undefined desconhecida", "sem título da publicação", "de 3 a 10 slides"]));
    expect(problems(base([], { publication_title: "x".repeat(LIMITS.titleMax + 1) }))).toContain("título com mais de 120 caracteres");
    expect(problems(base([], { style_hint: "editorial" }))).toContain("estilo desconhecido (editorial)");
    expect(problems({ ...base([]), slides: "no" })).toContain("de 3 a 10 slides");
    expect(new ScriptError(["a", "b"]).message).toBe("script inválido: a; b");
  });

  it("each slide", () => {
    expect(problems(base(["x"]))).toEqual(expect.arrayContaining(["slide 2: não é um objeto", "slide 2: kind desconhecido (undefined)", "slide 2: scene_id desconhecido (undefined)", "slide 2: legenda vazia"]));
    expect(problems(base([{ kind: "why", caption: "a", scene_id: "code", terms: [] }]))).toContain("slide 2: why não mostra a cena code");
    expect(problems(base([{ kind: "why", caption: "a".repeat(96), scene_id: "flow", terms: "x" }]))).toEqual(
      expect.arrayContaining(["slide 2: legenda com mais de 95 caracteres", "slide 2: terms não é uma lista"]),
    );
    const t = { term: "t", label: "l" };
    expect(problems(base([{ kind: "why", caption: "a", scene_id: "flow", terms: [t, t, t, t, {}, { term: "x".repeat(25), label: "y".repeat(41) }] }]))).toEqual(
      expect.arrayContaining([
        "slide 2: mais de 3 termos",
        "slide 2: termo 5 sem term e label",
        `slide 2: termo "${"x".repeat(25)}" longo demais`,
        `slide 2: explicação de "${"x".repeat(25)}" longa demais`,
      ]),
    );
  });

  it("code, labels and the scene prompt", () => {
    const ba = (code: unknown) => base([{ kind: "before_after", caption: "a", scene_id: "code", terms: [], code }]);
    expect(problems(ba("x"))).toEqual(expect.arrayContaining(["slide 2: code não é um objeto", "slide 2: antes e depois precisam de código", "slide 2: a cena code precisa de código"]));
    expect(problems(ba({ before: " ", after: "ok" }))).toContain("slide 2 antes: código vazio");
    expect(problems(ba({ before: Array(10).fill("a").join("\n"), after: "y".repeat(57) }))).toEqual(
      expect.arrayContaining(["slide 2 antes: mais de 9 linhas", "slide 2 depois: linha com mais de 56 caracteres"]),
    );
    const ok = parseScript(ba({ before: "a  \n", after: "b", language: 3 }));
    expect(ok.slides[1].code).toEqual({ language: undefined, before: "a", after: "b" });
    const lab = (labels: unknown) => base([{ kind: "why", caption: "a", scene_id: "flow", terms: [], labels, scene_prompt: "p".repeat(500) }]);
    expect(problems(lab("x"))).toContain("slide 2: labels fora do limite (até 5, 12 caracteres)");
    expect(problems(lab(["a", "b", "c", "d", "e", "f"]))).toHaveLength(1);
    expect(problems(lab(["x".repeat(13)]))).toHaveLength(1);
    const good = parseScript(lab(["extrair", "carregar"]));
    expect(good.slides[1].labels).toEqual(["extrair", "carregar"]);
    expect(good.slides[1].scene_prompt).toHaveLength(LIMITS.promptMax);
  });

  it("the tip", () => {
    const tip = { id: "a", technology: "b", feature: "c", feature_code: "d", doc_url: "https://x.dev/a", doc_section: "e", problem_ref: "f" };
    expect(parseScript(base([], { tip: { ...tip, extra: 1 } })).tip).toEqual(tip);
    expect(problems(base([], { tip: "x" }))).toEqual(["tip incompleta"]);
    expect(problems(base([], { tip: { ...tip, doc_url: "http://x" } }))).toEqual(["tip.doc_url inválida"]);
    expect(problems(base([], { tip: { ...tip, doc_url: "https://" + "a".repeat(160) } }))).toEqual(["tip.doc_url inválida"]);
  });
});

describe("story scripts (before the tips) in the contract", () => {
  const story = (metaphor: string): CarouselScript => ({
    metaphor,
    slides: (["cover", "problem", "turn", "how", "how", "how", "how", "lesson", "question"] as const).map((kind) => ({ kind, caption: `Legenda ${kind}`, scene: `cena ${kind}` })),
  });

  it("gives each kind its scene, cycling the 'how' scenes, and keeps the free-text scene as the AI prompt", () => {
    const s = fromStory(story("O maestro"), "Título do post");
    expect(s.publication_title).toBe("O maestro");
    expect(s.slides.map((x) => x.scene_id)).toEqual(["cover", "manual", "fix", "flow", "schedule", "retry", "flow", "checklist", "question"]);
    expect(s.slides[1].scene_prompt).toBe("cena problem");
    expect(fromStory(story(""), "Título do post").publication_title).toBe("Título do post");
  });

  it("scriptOfPost reads both shapes", () => {
    expect(scriptOfPost(story("M"), "T").slides).toHaveLength(9);
    expect(scriptOfPost(read(FIXTURES[0]), "T").tip?.technology).toBe("python");
    expect(() => scriptOfPost({ version: 2 }, "T")).toThrow(ScriptError);
  });
});
