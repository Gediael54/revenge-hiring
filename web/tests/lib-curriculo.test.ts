import { describe, expect, it } from "vitest";
import { normalizar, pdfSafe } from "@/lib/curriculo";
import type { Curriculo } from "@/lib/tipos";

describe("normalizar fills every missing field of the list items", () => {
  it("uses empty text for absent item fields", () => {
    const c = normalizar({
      contatos: [{ texto: "a@b.c" } as never],
      competencias: [{ categoria: "Dados" } as never],
      experiencias: [{ empresa: "Alfa" } as never],
      projetos: [{ nome: "Bot" } as never, { descricao: "Robô de vagas" } as never],
      formacao: [{ instituicao: "UFPE" } as never],
    });
    expect(c.contatos).toEqual([{ texto: "a@b.c", url: "" }]);
    expect(c.competencias).toEqual([{ categoria: "Dados", itens: "" }]);
    expect(c.experiencias).toEqual([{ cargo: "", empresa: "Alfa", periodo: "", local: "", topicos: [] }]);
    expect(c.projetos).toEqual([
      { nome: "Bot", descricao: "" },
      { nome: "", descricao: "Robô de vagas" },
    ]);
    expect(c.formacao).toEqual([{ curso: "", instituicao: "UFPE", periodo: "" }]);
  });
  it("uses empty text for absent contact text and skill category", () => {
    const c = normalizar({ contatos: [{ url: "https://x" } as never], competencias: [{ itens: "SQL" } as never] });
    expect(c.contatos).toEqual([{ texto: "", url: "https://x" }]);
    expect(c.competencias).toEqual([{ categoria: "", itens: "SQL" }]);
  });
});

describe("pdfSafe", () => {
  it("leaves values that are not text untouched", () => {
    const cv = { ...normalizar({ nome: "Ana → Dados" }), extra: null, paginas: 1 } as unknown as Curriculo;
    expect(pdfSafe(cv)).toMatchObject({ nome: "Ana -> Dados", extra: null, paginas: 1 });
  });
});
