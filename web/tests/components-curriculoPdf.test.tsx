import { render, screen } from "@testing-library/react";
import type { ReactElement, ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { Curriculo } from "@/lib/tipos";

// the renderer is replaced by plain DOM elements, so the tests read what the resume would print,
// and pdf() is a fake that answers with a document of a chosen number of pages
const pageCounts: number[] = [];
const pdf = vi.fn<(el: ReactElement) => { toBlob: () => Promise<Blob> }>(() => ({ toBlob: async () => fakePdf(pageCounts.shift() ?? 1) }));
const styleOf = (style: unknown) => JSON.stringify(style);
vi.mock("@react-pdf/renderer", () => ({
  StyleSheet: { create: <T,>(s: T) => s },
  Document: ({ title, author, children }: { title: string; author: string; children: ReactNode }) => (
    <div data-testid="document" data-title={title} data-author={author}>
      {children}
    </div>
  ),
  Page: ({ size, style, children }: { size: string; style: unknown; children: ReactNode }) => (
    <section data-testid="page" data-size={size} data-style={styleOf(style)}>
      {children}
    </section>
  ),
  View: ({ wrap, children }: { wrap?: boolean; children: ReactNode }) => <div data-wrap={String(wrap)}>{children}</div>,
  Text: ({ style, children }: { style?: unknown; children: ReactNode }) => <span data-style={styleOf(style)}>{children}</span>,
  Link: ({ src, children }: { src: string; children: ReactNode }) => <a href={src}>{children}</a>,
  pdf: (el: ReactElement) => pdf(el),
}));

import CurriculoPdf, { countPages, gerarPdf, shorten } from "@/components/CurriculoPdf";

function fakePdf(pages: number): Blob {
  return new Blob([`%PDF /Type /Pages /Count ${pages} ${"/Type /Page ".repeat(pages)}`]);
}

const full: Curriculo = {
  nome: "Ana Souza",
  subtitulo: "Engenheira de Dados",
  contatos: [{ texto: "Recife, PE" }, { texto: "github.com/ana", url: "https://github.com/ana" }],
  resumo: "Engenheira de dados com Python.",
  competencias: [{ categoria: "Linguagens", itens: "Python, SQL" }],
  experiencias: [
    { cargo: "Engenheira de Dados", empresa: "Itaú", periodo: "2023 – atual", local: "Remoto", topicos: ["Reduzi custos", "Migrei o Airflow"] },
    { cargo: "Analista", empresa: "", periodo: "", topicos: [] },
  ],
  projetos: [{ nome: "Bot", descricao: "Robô de vagas" }],
  formacao: [
    { curso: "Ciência da Computação", instituicao: "UFPE", periodo: "2018" },
    { curso: "Técnico", instituicao: "IFPE" },
  ],
  certificacoes: ["AWS SAA"],
  idiomas: ["Inglês avançado"],
};

const headings = () => screen.getAllByText((_, el) => el?.getAttribute("data-style")?.includes('"textTransform":"uppercase"') ?? false).map((h) => h.textContent);

describe("CurriculoPdf", () => {
  it("prints every section with its Portuguese title, contacts separated and linked", () => {
    render(<CurriculoPdf cv={full} idioma="pt" />);
    const doc = screen.getByTestId("document");
    expect(doc.getAttribute("data-title")).toBe("Ana Souza - Engenheira de Dados");
    expect(doc.getAttribute("data-author")).toBe("Ana Souza");
    expect(screen.getByTestId("page").getAttribute("data-size")).toBe("A4");
    expect(screen.getByText("Ana Souza", { exact: false }).textContent).toBe("Ana Souza ");
    expect(screen.getByText("Engenheira de Dados", { selector: "span" })).toBeTruthy();
    expect(screen.getByText("github.com/ana").closest("a")!.getAttribute("href")).toBe("https://github.com/ana");
    expect(screen.getByText("Recife, PE").closest("a")).toBeNull();
    expect(doc.textContent).toContain("Recife, PE  |  github.com/ana");
    expect(headings()).toEqual([
      "Resumo Profissional",
      "Competências Técnicas",
      "Experiência Profissional",
      "Projetos de Destaque",
      "Formação Acadêmica",
      "Certificações",
      "Idiomas",
    ]);
    expect(doc.textContent).toContain("Linguagens: Python, SQL");
    expect(doc.textContent).toContain("Engenheira de Dados — Itaú");
    expect(doc.textContent).toContain("2023 – atual | Remoto");
    expect(doc.textContent).toContain("•Reduzi custos•Migrei o Airflow");
    expect(doc.textContent).toContain("Bot: Robô de vagas");
    expect(doc.textContent).toContain("Ciência da Computação — UFPE (2018)");
    expect(doc.textContent).toContain("Técnico — IFPE");
    expect(doc.textContent).not.toContain("IFPE (");
    expect(doc.textContent).toContain("•AWS SAA");
    expect(doc.textContent).toContain("•Inglês avançado");
  });

  it("uses English titles, tighter spacing and leaves out empty sections", () => {
    const short: Curriculo = { ...full, subtitulo: "", resumo: "", competencias: [], experiencias: [], projetos: undefined, formacao: [], certificacoes: undefined, idiomas: undefined };
    render(<CurriculoPdf cv={short} idioma="en" densidade={2} />);
    expect(screen.queryByText("Engenheira de Dados")).toBeNull();
    expect(screen.queryAllByText((_, el) => el?.getAttribute("data-style")?.includes("uppercase") ?? false)).toHaveLength(0);
    const style = JSON.parse(screen.getByTestId("page").getAttribute("data-style")!);
    expect(style[1]).toEqual({ paddingVertical: 26, paddingHorizontal: 36, fontSize: 9.6, lineHeight: 1.22 });
  });

  it("prints English section titles and falls back to Portuguese for an unknown language", () => {
    const { unmount } = render(<CurriculoPdf cv={full} idioma="en" densidade={1} />);
    expect(headings()).toEqual(["Professional Summary", "Technical Skills", "Professional Experience", "Selected Projects", "Education", "Certifications", "Languages"]);
    unmount();
    render(<CurriculoPdf cv={full} idioma={"es" as "pt"} />);
    expect(headings()[0]).toBe("Resumo Profissional");
  });
});

describe("countPages", () => {
  it("counts page objects but not the page tree", async () => {
    expect(await countPages(fakePdf(3))).toBe(3);
    expect(await countPages(new Blob(["no pages here"]))).toBe(0);
  });
});

describe("shorten", () => {
  it("keeps no certifications when trimming a resume that had none", () => {
    expect(shorten({ ...full, certificacoes: undefined }, 4).certificacoes).toEqual([]);
    expect(shorten({ ...full, certificacoes: undefined }, 3).certificacoes).toBeUndefined();
  });
});

describe("gerarPdf", () => {
  const props = (call: number) => pdf.mock.calls[call][0].props as { cv: Curriculo; idioma: string; densidade: number };
  const long: Curriculo = { ...full, experiencias: [{ ...full.experiencias[0], topicos: ["a", "b", "c", "d", "e", "f"] }], certificacoes: ["x", "y", "z"] };

  beforeEach(() => {
    pdf.mockClear();
    pageCounts.length = 0;
  });

  it("returns the first one-page version, with safe glyphs and no placeholders", async () => {
    pageCounts.push(1);
    const cv: Curriculo = { ...full, resumo: "Antes → depois [PREENCHER]", contatos: [...full.contatos, { texto: "" }] };
    const blob = await gerarPdf(cv, "en");
    expect(await countPages(blob)).toBe(1);
    expect(pdf).toHaveBeenCalledTimes(1);
    expect(props(0)).toMatchObject({ idioma: "en", densidade: 0 });
    expect(props(0).cv.resumo).toBe("Antes -> depois");
    expect(props(0).cv.contatos).toHaveLength(2);
  });

  it("tightens the spacing before cutting content", async () => {
    pageCounts.push(2, 2, 1);
    await gerarPdf(long, "pt");
    expect(pdf.mock.calls.map((_, i) => props(i).densidade)).toEqual([0, 1, 2]);
    expect(props(2).cv.experiencias[0].topicos).toHaveLength(6);
  });

  it("then trims bullets, projects and certifications at the tightest spacing", async () => {
    pageCounts.push(2, 2, 2, 2, 2, 2, 1);
    await gerarPdf(long, "pt");
    expect(pdf).toHaveBeenCalledTimes(7);
    const trimmed = props(6);
    expect(trimmed.densidade).toBe(2);
    expect(trimmed.cv.experiencias[0].topicos).toEqual(["a", "b", "c"]);
    expect(trimmed.cv.projetos).toEqual([]);
    expect(trimmed.cv.certificacoes).toEqual(["x", "y", "z"]);
  });

  it("gives back the shortest version when even that needs two pages", async () => {
    pageCounts.push(2, 2, 2, 2, 2, 2, 2, 2);
    const blob = await gerarPdf(long, "pt");
    expect(pdf).toHaveBeenCalledTimes(8);
    expect(await countPages(blob)).toBe(2);
    expect(props(7).cv.experiencias[0].topicos).toEqual(["a", "b"]);
    expect(props(7).cv.certificacoes).toEqual(["x", "y"]);
  });
});
