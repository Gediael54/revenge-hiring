// @vitest-environment node
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { checkText, draftKind, loadRules, plain, recheck, type DraftKind, type PostRuleRow } from "@/lib/posts/rules";

/**
 * The cases the robot is tested on too (tests/test_post_rules_cases.py reads the same file): the site's port and
 * src/vagas/content/rules.py must agree on the same post_rules rows. tests/integracao/test_posts_edit_approve_rls.py
 * checks that these rows are the table's.
 */
type Case = { name: string; text: string; topic: string; draft: DraftKind; failed: string[]; checked: string[] };
const SHARED = JSON.parse(readFileSync(fileURLToPath(new URL("../../tests/fixtures/post_rules/cases.json", import.meta.url)), "utf8")) as {
  rows: PostRuleRow[];
  cases: Case[];
};

describe("post rules: the same results as the robot", () => {
  it.each(SHARED.cases.map((c) => [c.name, c] as const))("%s", (_name, c) => {
    const results = checkText(c.text, c.topic, loadRules(SHARED.rows, c.draft));
    expect(results.map((r) => r.id)).toEqual(c.checked);
    expect(results.filter((r) => !r.passed).map((r) => r.id)).toEqual(c.failed);
  });
});

describe("post rules: the site's side", () => {
  it("loads active rules in order, every draft when none is named, and rows without params or applies_to", () => {
    const rows: PostRuleRow[] = [
      { id: "b", position: 2, kind: "no_links", label: "B", params: null },
      { id: "a", position: 1, kind: "no_links", label: "A", applies_to: ["tip"] },
      { id: "off", position: 0, kind: "no_links", label: "Off", active: false },
    ];
    expect(loadRules(rows).map((r) => r.id)).toEqual(["a", "b"]);
    expect(loadRules(rows, "single").map((r) => r.id)).toEqual(["b"]);
    expect(loadRules(rows)[1].params).toEqual({});
  });

  it("defaults: two hook lines and no lesson words", () => {
    const [hook, lesson] = loadRules([
      { id: "h", position: 1, kind: "hook_max_chars", label: "H", params: { max: 5 } },
      { id: "n", position: 2, kind: "number_or_lesson", label: "N" },
    ]);
    expect(checkText("ab\ncd\nefghijkl", "x", [hook])[0].passed).toBe(true);
    expect(checkText("sem nada", "x", [lesson])[0].passed).toBe(false);
  });

  it("an unknown kind is an error", () => {
    expect(() => checkText("x", "y", [{ id: "x", kind: "nope", params: {}, label: "X" }])).toThrow("unknown post rule kind: nope");
  });

  it("plain drops accents, case and extra spaces", () => {
    expect(plain("  Ação   RÁPIDA\n")).toBe("acao rapida");
  });

  it("the kind of draft follows the format and the tip", () => {
    expect(draftKind({ format: "single", tip_id: "t" })).toBe("single");
    expect(draftKind({ format: "carousel", tip_id: "t" })).toBe("tip");
    expect(draftKind({ format: "carousel", tip_id: null })).toBe("story");
    expect(draftKind({ format: "carousel" })).toBe("story");
  });

  it("recheck replaces the text results and keeps the carousel's, after them", () => {
    const post = {
      format: "carousel" as const,
      tip_id: null,
      topic_label: "Airflow",
      rule_results: [
        { id: "no_links", label: "Sem link externo", passed: false },
        { id: "slide_count", label: "6 a 8 quadros", passed: true },
      ],
    };
    const results = recheck(post, "Airflow 1?\n\n#a #b #c", SHARED.rows);
    expect(results.at(-1)).toEqual({ id: "slide_count", label: "6 a 8 quadros", passed: true });
    expect(results.find((r) => r.id === "no_links")?.passed).toBe(true);
    expect(results.filter((r) => r.id === "no_links")).toHaveLength(1);
  });
});
