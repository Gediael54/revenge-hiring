import { strToU8, zipSync } from "fflate";
import { describe, expect, it } from "vitest";
import { textoDoArquivo } from "@/lib/arquivo";

describe("textoDoArquivo", () => {
  it("reads a .docx: one paragraph per line, entities decoded", async () => {
    const xml =
      '<w:document><w:body><w:p><w:r><w:t>Maria </w:t></w:r><w:r><w:t xml:space="preserve">Exemplo</w:t></w:r></w:p>' +
      "<w:p></w:p><w:p><w:r><w:t>P&amp;D &#8212; Dados</w:t></w:r></w:p></w:body></w:document>";
    const docx = zipSync({ "word/document.xml": strToU8(xml), "[Content_Types].xml": strToU8("<x/>") });
    expect(await textoDoArquivo("cv.DOCX", docx)).toBe("Maria Exemplo\nP&D — Dados");
  });
  it("reads .txt and refuses unknown formats", async () => {
    expect(await textoDoArquivo("notas.txt", strToU8("olá"))).toBe("olá");
    await expect(textoDoArquivo("foto.png", new Uint8Array())).rejects.toThrow();
  });
});
