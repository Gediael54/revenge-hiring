import { describe, expect, it } from "vitest";
import { stableJson } from "@/lib/stableJson";

describe("stableJson", () => {
  it("ignores key order at any depth and keeps array order", () => {
    expect(stableJson({ b: 1, a: { d: [2, 1], c: null } })).toBe(stableJson({ a: { c: null, d: [2, 1] }, b: 1 }));
    expect(stableJson({ a: [1, 2] })).not.toBe(stableJson({ a: [2, 1] }));
  });

  it("serializes null and scalars like JSON.stringify", () => {
    expect(stableJson(null)).toBe("null");
    expect(stableJson("x")).toBe('"x"');
  });
});
