import { describe, expect, it } from "vitest";
import { analisar, casa } from "@/lib/busca";

describe("analisar edge cases", () => {
  it("drops terms that are empty after removing the quotes", () => {
    expect(analisar('""')).toBeNull();
    expect(analisar('python titulo:""')).toEqual({ tipo: "termo", valor: "python" });
  });
  it("ignores an OR with nothing after it", () => {
    expect(analisar("python OR")).toEqual({ tipo: "termo", valor: "python" });
    expect(analisar("python OR OR go")).toEqual({
      tipo: "ou",
      itens: [
        { tipo: "termo", valor: "python" },
        { tipo: "termo", valor: "go" },
      ],
    });
  });
  it("a NOT followed by an operator negates nothing", () => {
    expect(analisar("NOT OR go")).toEqual({ tipo: "termo", valor: "go" });
  });
});

describe("casa", () => {
  it("treats a field missing from the record as empty text", () => {
    expect(casa(analisar("empresa:itau"), { titulo: "Engenheiro" })).toBe(false);
    expect(casa(analisar("-empresa:itau"), { titulo: "Engenheiro" })).toBe(true);
  });
});
