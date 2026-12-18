import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { discardChip, isRelatedTrack, RULE_LABELS, shorten } from "@/lib/matchRules";

describe("RULE_LABELS", () => {
  it("mirrors RULE_LABELS of the backend's matching module", () => {
    const py = readFileSync(resolve(process.cwd(), "../api/app/modules/matching/decision.py"), "utf8");
    const block = /RULE_LABELS = \{([\s\S]*?)\n\}/.exec(py)![1];
    const robot = Object.fromEntries([...block.matchAll(/"(\w+)": "([^"]*)"/g)].map((m) => [m[1], m[2]]));
    expect(RULE_LABELS).toEqual(robot);
  });
});

describe("discardChip", () => {
  it("names the engine rule, or shortens Claude's reason when there is no rule", () => {
    expect(discardChip({ match_rule: "work_mode", motivo: "Híbrido fora da cidade" })).toBe("modalidade");
    expect(discardChip({ match_rule: "new_rule" })).toBe("new_rule");
    expect(discardChip({ match_rule: "", motivo: "presencial em outra cidade" })).toBe("presencial em outra cidade");
    expect(discardChip({ match_rule: null, motivo: "" })).toBe("");
    expect(discardChip({})).toBe("");
  });
  it("cuts long reasons at a word", () => {
    const long = "Apesar de o anúncio indicar remoto, a descrição exige modelo híbrido com três dias presenciais por semana";
    const chip = shorten(long);
    expect(chip.endsWith("…")).toBe(true);
    expect(chip.length).toBeLessThanOrEqual(61);
    expect(long.startsWith(chip.slice(0, -1))).toBe(true);
    expect(shorten("x".repeat(80), 10)).toBe("xxxxxxxxxx…"); // no space to cut at
    expect(shorten("  curto  ")).toBe("curto");
  });
});

describe("isRelatedTrack", () => {
  it("is true only for a match by a near track", () => {
    expect(isRelatedTrack({ match_rule: "related_track" })).toBe(true);
    expect(isRelatedTrack({ match_rule: "match" })).toBe(false);
  });
});
