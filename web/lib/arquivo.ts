import { strFromU8, unzipSync } from "fflate";

/** Plain text of a resume file, one paragraph per line, so the document reader sees its sections. Server only. */
export async function textoDoArquivo(nome: string, bytes: Uint8Array): Promise<string> {
  const ext = nome.toLowerCase().split(".").pop() ?? "";
  if (ext === "docx") return textoDocx(bytes);
  if (ext === "pdf") return textoPdf(bytes);
  if (ext === "txt" || ext === "md") return new TextDecoder().decode(bytes);
  throw new Error(`formato não suportado: ${ext}`);
}

const ENTIDADES: Record<string, string> = { amp: "&", lt: "<", gt: ">", quot: '"', apos: "'" };
const desescapar = (s: string) =>
  s.replace(/&(#x?[0-9a-f]+|\w+);/gi, (m, e: string) =>
    e[0] === "#" ? String.fromCodePoint(e[1].toLowerCase() === "x" ? parseInt(e.slice(2), 16) : Number(e.slice(1))) : (ENTIDADES[e] ?? m),
  );

/** .docx is a zip; the text is in word/document.xml, one <w:p> per paragraph, the words in <w:t>. */
export function textoDocx(bytes: Uint8Array): string {
  const arquivos = unzipSync(bytes, { filter: (f) => f.name === "word/document.xml" });
  const xml = strFromU8(arquivos["word/document.xml"]);
  const linhas: string[] = [];
  for (const p of xml.match(/<w:p[ >][\s\S]*?<\/w:p>/g) ?? []) {
    const t = (p.match(/<w:t[^>]*>[^<]*<\/w:t>|<w:tab\/>|<w:br\/>/g) ?? [])
      .map((x) => (x === "<w:tab/>" ? " " : x === "<w:br/>" ? "\n" : x.replace(/<[^>]+>/g, "")))
      .join("");
    const linha = desescapar(t).trim();
    if (linha) linhas.push(linha);
  }
  return linhas.join("\n");
}

/** PDF text with pdfjs, a line break wherever the PDF ends a line. */
async function textoPdf(bytes: Uint8Array): Promise<string> {
  const pdfjs = await import("pdfjs-dist/legacy/build/pdf.mjs");
  const doc = await pdfjs.getDocument({ data: bytes, useSystemFonts: true }).promise;
  const paginas: string[] = [];
  for (let i = 1; i <= Math.min(doc.numPages, 10); i++) {
    const c = await (await doc.getPage(i)).getTextContent();
    paginas.push(c.items.map((it) => ("str" in it ? it.str + (it.hasEOL ? "\n" : "") : "")).join(""));
  }
  return paginas.join("\n").replace(/[ \t]+\n/g, "\n").replace(/\n{2,}/g, "\n");
}
