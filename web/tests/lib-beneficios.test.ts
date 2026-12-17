import { describe, expect, it } from "vitest";
import { beneficiosDaVaga, rotulo } from "@/lib/beneficios";

describe("beneficiosDaVaga", () => {
  it("reads the benefits text without accents, in the order of the list", () => {
    expect(beneficiosDaVaga({ beneficios: "Vale-refeição, Odontológico e PLR", plano_saude: "Não" })).toEqual(["alimentacao", "odonto", "plr"]);
  });
  it("counts the health plan from its own column even without a benefits text", () => {
    expect(beneficiosDaVaga({ beneficios: null, plano_saude: "Sim" })).toEqual(["saude"]);
    expect(beneficiosDaVaga({ plano_saude: null })).toEqual([]);
  });
  it("ignores a benefits text that only says it was not informed", () => {
    expect(beneficiosDaVaga({ beneficios: "Não informado.", plano_saude: "Não" })).toEqual([]);
  });
  it("labels each id", () => {
    expect(rotulo("academia")).toBe("Gympass / Wellhub");
  });
});
