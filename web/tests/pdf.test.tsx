// @vitest-environment node
import { describe, expect, it } from "vitest";
import { countPages, gerarPdf, shorten } from "@/components/CurriculoPdf";
import { resume } from "./support/resume";

async function textOf(blob: Blob): Promise<{ pages: number; text: string }> {
  const pdfjs = await import("pdfjs-dist/legacy/build/pdf.mjs");
  const doc = await pdfjs.getDocument({ data: new Uint8Array(await blob.arrayBuffer()) }).promise;
  let text = "";
  for (let i = 1; i <= doc.numPages; i++) {
    const page = await doc.getPage(i);
    const content = await page.getTextContent();
    // join items the way an ATS does: a line break where the PDF has one, nothing else
    text += content.items.map((it) => ("str" in it ? it.str + (it.hasEOL ? "\n" : "") : "")).join("") + "\n";
  }
  return { pages: doc.numPages, text };
}

const bullet = (i: number) => `Reduzi o tempo do processo ${i} de 12 h para 11 min com Python, Airflow e PostgreSQL → resultado`;
const cv = (bullets: number, jobs: number) =>
  resume({
    nome: "Gediael Kallebe",
    subtitulo: "Engenheiro de Software | Backend Python",
    contatos: [{ texto: "Caruaru, PE", url: "" }, { texto: "github.com/Gediael54", url: "https://github.com/Gediael54" }],
    resumo: "Engenheiro de software backend e de dados com Python, SQL e Linux.",
    competencias: [{ categoria: "Linguagens", itens: "Python, SQL, Go" }],
    experiencias: Array.from({ length: jobs }, (_, j) => ({
      cargo: "Desenvolvedor",
      empresa: `Empresa ${j}`,
      periodo: "2024 – atual",
      local: "",
      topicos: Array.from({ length: bullets }, (_, i) => bullet(i)),
    })),
    projetos: [{ nome: "Bot", descricao: "Robô de vagas" }],
    formacao: [{ curso: "Ciência da Computação", instituicao: "Universidade", periodo: "" }],
    idiomas: ["Português nativo"],
  });

describe("resume PDF", () => {
  it("is one page, keeps name and subtitle apart, has no unsupported glyph", async () => {
    const { pages, text } = await textOf(await gerarPdf(cv(4, 2), "pt"));
    expect(pages).toBe(1);
    expect(text).not.toMatch(/KallebeEngenheiro/);
    expect(text).toMatch(/Gediael Kallebe\s+Engenheiro de Software/);
    expect(text).not.toContain("→");
    expect(text).toContain("->");
  }, 60_000);

  it("fits a long resume on one page by tightening and trimming", async () => {
    const blob = await gerarPdf(cv(8, 4), "pt");
    expect(await countPages(blob)).toBe(1);
  }, 60_000);

  it("shorten trims bullets, then projects, then certifications", () => {
    const c = { ...cv(8, 1), certificacoes: ["a", "b", "c"] };
    expect(shorten(c, 0).experiencias[0].topicos).toHaveLength(5);
    expect(shorten(c, 2).experiencias[0].topicos).toHaveLength(3);
    expect(shorten(c, 3).projetos).toEqual([]);
    expect(shorten(c, 4).certificacoes).toEqual(["a", "b"]);
    expect(shorten(c, 9).experiencias[0].topicos).toHaveLength(2);
  });
});
