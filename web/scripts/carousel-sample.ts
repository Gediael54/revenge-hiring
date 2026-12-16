/**
 * Renders one sample carousel with the code-drawn scenes (no AI call, no Claude call), to look at the slides.
 *
 *   cd web && npm run carousel-sample
 *
 * Script: tests/fixtures/carousel-airflow.json (hand-written, topic Airflow). Output in web/.carousel-sample/
 * (gitignored): slide-1.png ... slide-N.png and carousel.pdf.
 */
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { carouselPdf, codeScenes, COVER_HINT, LABELS } from "../lib/posts/carousel";
import { composeSlide } from "../lib/posts/compose";
import type { CarouselScript } from "../lib/posts/types";

const OUT = join(process.cwd(), ".carousel-sample");
const WIDTH = 1080;
const HEIGHT = 1350;

async function main() {
  const script = JSON.parse(readFileSync(join(process.cwd(), "tests/fixtures/carousel-airflow.json"), "utf8")) as CarouselScript;
  mkdirSync(OUT, { recursive: true });
  const scenes = codeScenes("airflow", script.slides, WIDTH, HEIGHT);
  const pngs: Uint8Array[] = [];
  for (const [i, s] of script.slides.entries()) {
    const started = Date.now();
    const png = await composeSlide(
      scenes[i],
      { caption: s.caption, topic: "Airflow", label: LABELS[s.kind], index: i + 1, total: script.slides.length, cover: i === 0, hint: i === 0 ? COVER_HINT : "" },
      WIDTH,
      HEIGHT,
    );
    writeFileSync(join(OUT, `slide-${i + 1}.png`), png);
    writeFileSync(join(OUT, `scene-${i + 1}.svg`), scenes[i].bytes);
    console.log(`slide ${i + 1} (${s.kind}): ${png.length} bytes, ${Date.now() - started} ms`);
    pngs.push(png);
  }
  const pdf = await carouselPdf(pngs, WIDTH, HEIGHT, script.metaphor);
  writeFileSync(join(OUT, "carousel.pdf"), pdf);
  console.log(`carousel.pdf: ${pdf.length} bytes, ${pngs.length} pages -> ${OUT}`);
}

void main();
