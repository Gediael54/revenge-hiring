import { describe, expect, it } from "vitest";
import { filled, mover, nomeArquivo, pdfSafe, pdfText, TITULOS } from "@/lib/curriculo";
import type { Curriculo } from "@/lib/tipos";
import { resume } from "./support/resume";

describe("filled", () => {
  it("leaves out the blank lines of the editor", () => {
    const c = filled(
      resume({
        nome: "Ana",
        contatos: [{ texto: " ", url: "" }, { texto: "ana@x.com", url: "" }],
        competencias: [{ categoria: "", itens: "" }, { categoria: "", itens: "Python" }],
        experiencias: [
          { cargo: "", empresa: "", periodo: "", local: "", topicos: [] },
          { cargo: "Dev", empresa: "X", periodo: "2024", local: "", topicos: ["Fiz algo", "  "] },
        ],
        projetos: [{ nome: "", descricao: "x" }],
        formacao: [{ curso: "", instituicao: "U", periodo: "" }],
        certificacoes: ["", "AWS"],
        idiomas: ["  "],
      }),
    );
    expect(c.contatos).toEqual([{ texto: "ana@x.com", url: "" }]);
    expect(c.competencias).toEqual([{ categoria: "", itens: "Python" }]);
    expect(c.experiencias).toEqual([{ cargo: "Dev", empresa: "X", periodo: "2024", local: "", topicos: ["Fiz algo"] }]);
    expect(c.projetos).toEqual([]);
    expect(c.formacao).toEqual([]);
    expect(c.certificacoes).toEqual(["AWS"]);
    expect(c.idiomas).toEqual([]);
  });
});

describe("nomeArquivo e mover", () => {
  it("monta o nome no padrão do robô, só ASCII", () => {
    expect(nomeArquivo("CI&T", "Engenheiro(a) de Dados, Sênior", "2026-12-15T10:00:00Z")).toBe(
      "Curriculo_CI_T_Engenheiro_a_de_Dados_Senior_2026-12-15.pdf",
    );
  });
  it("move itens e ignora movimentos inválidos", () => {
    expect(mover(["a", "b", "c"], 0, 2)).toEqual(["b", "c", "a"]);
    expect(mover(["a", "b"], 1, 0)).toEqual(["b", "a"]);
    const l = ["a", "b"];
    expect(mover(l, 0, -1)).toBe(l);
    expect(mover(l, 0, 2)).toBe(l);
    expect(mover(l, 1, 1)).toBe(l);
  });
  it("tem títulos de seção em português e inglês", () => {
    expect(TITULOS.pt.experiencias).toBe("Experiência Profissional");
    expect(TITULOS.en.experiencias).toBe("Professional Experience");
  });
});

describe("pdfSafe", () => {
  it("maps the glyphs the PDF font lacks, in every text", () => {
    expect(pdfText("MongoDB → PostgreSQL  ≥ 99%")).toBe("MongoDB -> PostgreSQL >= 99%");
    const c = pdfSafe(resume({ experiencias: [{ cargo: "Dev", empresa: "X", periodo: "2024", local: "", topicos: ["a → b"] }] }));
    expect(c.experiencias[0].topicos).toEqual(["a -> b"]);
  });
  it("leaves values that are not text untouched", () => {
    const cv = { ...resume({ nome: "Ana → Dados" }), extra: null, paginas: 1 } as unknown as Curriculo;
    expect(pdfSafe(cv)).toMatchObject({ nome: "Ana -> Dados", extra: null, paginas: 1 });
  });
});
