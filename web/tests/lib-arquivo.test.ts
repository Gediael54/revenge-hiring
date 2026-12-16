// @vitest-environment node
import { strToU8, zipSync } from "fflate";
import { afterEach, describe, expect, it, vi } from "vitest";
import { gerarPdf } from "@/components/CurriculoPdf";
import { textoDoArquivo, textoDocx } from "@/lib/arquivo";
import { normalizar } from "@/lib/curriculo";

const docx = (body: string) => zipSync({ "word/document.xml": strToU8(`<w:document><w:body>${body}</w:body></w:document>`) });

describe("textoDocx", () => {
  it("turns tabs into spaces and line breaks into new lines", () => {
    const xml = "<w:p><w:r><w:t>Python</w:t><w:tab/><w:t>SQL</w:t><w:br/><w:t>Airflow</w:t></w:r></w:p>";
    expect(textoDocx(docx(xml))).toBe("Python SQL\nAirflow");
  });
  it("decodes hexadecimal entities and keeps unknown named ones as written", () => {
    expect(textoDocx(docx("<w:p><w:r><w:t>caf&#xE9; &nbsp; &lt;b&gt;</w:t></w:r></w:p>"))).toBe("café &nbsp; <b>");
  });
  it("returns empty text for a document without paragraphs or runs", () => {
    expect(textoDocx(docx(""))).toBe("");
    expect(textoDocx(docx("<w:p><w:pPr/></w:p>"))).toBe("");
  });
});

describe("textoDoArquivo", () => {
  it("reads .md as plain text", async () => {
    expect(await textoDoArquivo("README.MD", strToU8("# Maria"))).toBe("# Maria");
  });
  it("refuses a name without a known extension, naming it", async () => {
    await expect(textoDoArquivo("curriculo", new Uint8Array())).rejects.toThrow("formato não suportado: curriculo");
  });
  it("reads the text of a real PDF, line by line", async () => {
    const cv = normalizar({
      nome: "Maria Exemplo",
      subtitulo: "Engenheira de Dados",
      resumo: "Pipelines com Python e Airflow.",
    });
    const pdf = new Uint8Array(await (await gerarPdf(cv, "pt")).arrayBuffer());
    const text = await textoDoArquivo("cv.pdf", pdf);
    expect(text).toMatch(/^Maria Exemplo\n/);
    expect(text).toContain("Pipelines com Python e Airflow.");
    expect(text).not.toMatch(/[ \t]\n|\n\n/);
  }, 60_000);
});

describe("textoDoArquivo with a stubbed PDF reader", () => {
  afterEach(() => {
    vi.doUnmock("pdfjs-dist/legacy/build/pdf.mjs");
    vi.resetModules();
  });

  it("reads at most 10 pages, skips non-text items and collapses blank lines", async () => {
    const getPage = vi.fn(async (n: number) => ({
      getTextContent: async () => ({
        items: [{ str: `Página ${n}  `, hasEOL: true }, { type: "beginMarkedContent" }, { str: "fim", hasEOL: false }],
      }),
    }));
    vi.resetModules();
    vi.doMock("pdfjs-dist/legacy/build/pdf.mjs", () => ({
      getDocument: () => ({ promise: Promise.resolve({ numPages: 12, getPage }) }),
    }));
    const { textoDoArquivo: read } = await import("@/lib/arquivo");
    const text = await read("longo.pdf", new Uint8Array());
    expect(getPage).toHaveBeenCalledTimes(10);
    expect(text.split("\n")).toHaveLength(20);
    expect(text.startsWith("Página 1\nfim\nPágina 2\nfim")).toBe(true);
    expect(text).not.toContain("Página 11");
  });
});
