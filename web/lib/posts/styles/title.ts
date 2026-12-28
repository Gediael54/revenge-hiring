/** The publication title of a carousel (browser-safe: the post screen uses it for the PDF download). */

/** "Meu título: ação?" -> "Meu título - ação.pdf": the download name, accents kept, no characters a disk refuses. */
export function pdfName(title: string): string {
  const name = title.replace(/[\\/:*?"<>|]+/g, " - ").replace(/\s+-\s+(-\s+)*/g, " - ").replace(/\s+/g, " ").replace(/^[\s.-]+|[\s.-]+$/g, "");
  return `${name || "carrossel"}.pdf`;
}
