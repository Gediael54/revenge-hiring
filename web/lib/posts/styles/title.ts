/** The publication title of a carousel (browser-safe: the post screen uses it for the PDF download). */
import { LIMITS } from "./script";

/** The publication title as the person typed it: trimmed, one line, within the limit. */
export function cleanTitle(raw: string): string | null {
  const t = raw.replace(/\s+/g, " ").trim();
  return t && t.length <= LIMITS.titleMax ? t : null;
}

/** "Meu título: ação?" -> "Meu título - ação.pdf": the download name, accents kept, no characters a disk refuses. */
export function pdfName(title: string): string {
  const name = title.replace(/[\\/:*?"<>|]+/g, " - ").replace(/\s+-\s+(-\s+)*/g, " - ").replace(/\s+/g, " ").replace(/^[\s.-]+|[\s.-]+$/g, "");
  return `${name || "carrossel"}.pdf`;
}
