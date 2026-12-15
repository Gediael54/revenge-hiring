import { describe, expect, it } from "vitest";
import { limpar, mover, nomeArquivo, normalizar, TITULOS } from "@/lib/curriculo";

describe("normalizar", () => {
  it("preenche tudo que falta, inclusive dentro dos itens", () => {
    const c = normalizar({ nome: "Ana", experiencias: [{ cargo: "Dev" } as never], contatos: [{ texto: "a@b.c" }] });
    expect(c.subtitulo).toBe("");
    expect(c.projetos).toEqual([]);
    expect(c.experiencias[0]).toEqual({ cargo: "Dev", empresa: "", periodo: "", local: "", topicos: [] });
    expect(c.contatos[0]).toEqual({ texto: "a@b.c", url: "" });
  });
  it("aceita null e não compartilha listas com a origem", () => {
    expect(normalizar(null).competencias).toEqual([]);
    const origem = { idiomas: ["Inglês"] };
    normalizar(origem).idiomas!.push("Espanhol");
    expect(origem.idiomas).toEqual(["Inglês"]);
  });
  it("normaliza competências, projetos e formação vindos incompletos", () => {
    const c = normalizar({
      competencias: [{ categoria: "Dados" } as never],
      projetos: [{ nome: "Churn" } as never],
      formacao: [{ curso: "CC" } as never],
      certificacoes: ["AWS"],
    });
    expect(c.competencias[0]).toEqual({ categoria: "Dados", itens: "" });
    expect(c.projetos![0]).toEqual({ nome: "Churn", descricao: "" });
    expect(c.formacao[0]).toEqual({ curso: "CC", instituicao: "", periodo: "" });
    expect(c.certificacoes).toEqual(["AWS"]);
  });
});

describe("limpar", () => {
  it("tira linhas em branco deixadas pelo editor", () => {
    const c = limpar(
      normalizar({
        nome: "Ana",
        contatos: [{ texto: " " }, { texto: "ana@x.com" }],
        competencias: [{ categoria: "", itens: "" }, { categoria: "", itens: "Python" }],
        experiencias: [
          { cargo: "", empresa: "", periodo: "", topicos: [] },
          { cargo: "Dev", empresa: "X", periodo: "2024", topicos: ["Fiz algo", "  "] },
        ],
        projetos: [{ nome: "", descricao: "x" }],
        formacao: [{ curso: "", instituicao: "U" }],
        certificacoes: ["", "AWS"],
        idiomas: ["  "],
      }),
    );
    expect(c.contatos).toHaveLength(1);
    expect(c.competencias).toHaveLength(1);
    expect(c.experiencias).toEqual([{ cargo: "Dev", empresa: "X", periodo: "2024", local: "", topicos: ["Fiz algo"] }]);
    expect(c.projetos).toEqual([]);
    expect(c.formacao).toEqual([]);
    expect(c.certificacoes).toEqual(["AWS"]);
    expect(c.idiomas).toEqual([]);
  });
  it("aguenta listas opcionais ausentes", () => {
    const base = normalizar({ nome: "A" });
    const c = limpar({ ...base, projetos: undefined, certificacoes: undefined, idiomas: undefined });
    expect(c.projetos).toEqual([]);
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
  it("maps glyphs the PDF font lacks and drops placeholders", async () => {
    const { pdfSafe, pdfText } = await import("@/lib/curriculo");
    expect(pdfText("MongoDB → PostgreSQL ≥ 99%")).toBe("MongoDB -> PostgreSQL >= 99%");
    expect(pdfText("[Cargo não informado]")).toBe("");
    expect(pdfText("Engenheiro [PREENCHER] Sênior")).toBe("Engenheiro Sênior");
    const c = pdfSafe(normalizar({ nome: "A", experiencias: [{ cargo: "[Cargo não informado]", empresa: "X", periodo: "2024", topicos: ["a → b"] }] }));
    expect(c.experiencias[0].cargo).toBe("");
    expect(c.experiencias[0].topicos).toEqual(["a -> b"]);
  });
});
