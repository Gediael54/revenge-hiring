import { describe, expect, it } from "vitest";
import { buildQuery } from "@/lib/naturalQuery";

describe("buildQuery", () => {
  it("drops an OR left dangling when the next word became a filter", () => {
    expect(buildQuery("python ou remoto")).not.toMatch(/\bOR\b/);
    expect(buildQuery("python ou remoto")).toMatch(/^python local:/);
  });
});
