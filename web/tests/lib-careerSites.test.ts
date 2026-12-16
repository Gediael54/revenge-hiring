import { describe, expect, it } from "vitest";
import { isPublicUrl } from "@/lib/careerSites";

describe("isPublicUrl with numeric hosts", () => {
  it("rejects decimal, hexadecimal and octal forms of a private address", () => {
    // the URL parser turns these into dotted IPv4, so the private ranges catch them
    expect(isPublicUrl("http://2130706433/", false)).toBe(false);
    expect(isPublicUrl("http://0x7f000001/", false)).toBe(false);
    expect(isPublicUrl("http://017700000001/", false)).toBe(false);
  });
  it("accepts the numeric form of a public address", () => {
    expect(isPublicUrl("http://134744072/", false)).toBe(true);
  });
});
