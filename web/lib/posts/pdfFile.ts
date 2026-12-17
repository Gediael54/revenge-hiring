/** The carousel as one PDF (LinkedIn's document post): one page per slide, the publication title as metadata. Runs in the browser too. */
import { PDFDocument } from "pdf-lib";

/**
 * The PDF LinkedIn takes as a document post: one page per slide, the page the size of the slide. No producer or
 * date metadata (the person publishes it as theirs); the title is the publication title.
 */
export async function carouselPdf(pngs: Uint8Array[], width: number, height: number, title: string): Promise<Uint8Array> {
  const pdf = await PDFDocument.create({ updateMetadata: false });
  pdf.setTitle(title);
  for (const png of pngs) {
    const image = await pdf.embedPng(png);
    pdf.addPage([width, height]).drawImage(image, { x: 0, y: 0, width, height });
  }
  return pdf.save();
}
