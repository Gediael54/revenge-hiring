import { describe, expect, it } from "vitest";
import { agruparSites, type Site } from "@/lib/sites";

describe("agruparSites", () => {
  const s = (id: number, company: string, system: string): Site => ({ id, company, url: `https://x/${id}`, mine: false, system, built_in: true });
  it("páginas do Claude primeiro, depois sistemas do maior para o menor, empresas em ordem", () => {
    const g = agruparSites([s(1, "Zeta", "Greenhouse"), s(2, "Alfa", "Greenhouse"), s(3, "Onetopia", "Página (Claude)"), s(4, "Itaú", "Gupy"), s(5, "X", "")]);
    expect(g.map((x) => x.system)).toEqual(["Página (Claude)", "Greenhouse", "Gupy"]);
    expect(g[0].sites.map((x) => x.company)).toEqual(["Onetopia", "X"]);
    expect(g[1].sites.map((x) => x.company)).toEqual(["Alfa", "Zeta"]);
  });
  it("empate de tamanho ordena pelo nome do sistema", () => {
    const g = agruparSites([s(1, "A", "Lever"), s(2, "B", "Ashby")]);
    expect(g.map((x) => x.system)).toEqual(["Ashby", "Lever"]);
  });
});
