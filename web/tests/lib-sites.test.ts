import { describe, expect, it } from "vitest";
import { agruparSites, type Site } from "@/lib/sites";

describe("agruparSites", () => {
  const s = (id: number, empresa: string, sistema: string): Site => ({ id, empresa, url: `https://x/${id}`, mine: false, sistema, da_base: true });
  it("páginas do Claude primeiro, depois sistemas do maior para o menor, empresas em ordem", () => {
    const g = agruparSites([s(1, "Zeta", "Greenhouse"), s(2, "Alfa", "Greenhouse"), s(3, "Onetopia", "Página (Claude)"), s(4, "Itaú", "Gupy"), s(5, "X", "")]);
    expect(g.map((x) => x.sistema)).toEqual(["Página (Claude)", "Greenhouse", "Gupy"]);
    expect(g[0].sites.map((x) => x.empresa)).toEqual(["Onetopia", "X"]);
    expect(g[1].sites.map((x) => x.empresa)).toEqual(["Alfa", "Zeta"]);
  });
  it("empate de tamanho ordena pelo nome do sistema", () => {
    const g = agruparSites([s(1, "A", "Lever"), s(2, "B", "Ashby")]);
    expect(g.map((x) => x.sistema)).toEqual(["Ashby", "Lever"]);
  });
});
