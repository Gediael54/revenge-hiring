/**
 * Renders a sample carousel with the code-drawn scenes (no AI call, no Claude call), to look at the slides.
 *
 *   cd web && npm run carousel-sample              # Airflow (tests/fixtures/carousel-airflow.json)
 *   cd web && npm run carousel-sample -- dbt       # any tests/fixtures/carousel-<topic>.json
 *   cd web && npm run carousel-sample -- airflow --stress   # every caption at the longest the rules allow
 *
 * Output in web/.carousel-sample/<topic>[-stress]/ (gitignored): slide-1.png ... slide-N.png, the scenes as SVG and
 * carousel.pdf. The code theme (lib/posts/theme.ts) is used; the database theme has the same values by default.
 */
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { carouselPdf, codeScenes, COVER_HINT, LABELS, slideCards } from "../lib/posts/carousel";
import { composeSlide } from "../lib/posts/compose";
import type { CarouselScript } from "../lib/posts/types";

const WIDTH = 1080;
const HEIGHT = 1350;
/** 95 characters, 14 words: the longest caption carousel_rules accepts. */
const LONGEST = "Quando a carga atrasa, o time inteiro espera, e ninguém sabe dizer qual etapa quebrou à noite.";

async function main() {
  const args = process.argv.slice(2);
  const topic = args.find((a) => !a.startsWith("--")) ?? "airflow";
  const stress = args.includes("--stress");
  const label = topic === "dbt" ? "dbt" : topic.charAt(0).toUpperCase() + topic.slice(1);
  const script = JSON.parse(readFileSync(join(process.cwd(), `tests/fixtures/carousel-${topic}.json`), "utf8")) as CarouselScript;
  const out = join(process.cwd(), ".carousel-sample", stress ? `${topic}-stress` : topic);
  mkdirSync(out, { recursive: true });
  const scenes = codeScenes(topic, script.slides, WIDTH, HEIGHT);
  const cards = slideCards(script.slides);
  const pngs: Uint8Array[] = [];
  for (const [i, s] of script.slides.entries()) {
    const started = Date.now();
    const caption = stress ? (i === 0 ? LONGEST.slice(0, 90) : LONGEST) : s.caption;
    const png = await composeSlide(
      scenes[i],
      { caption, topic: label, label: LABELS[s.kind], index: i + 1, total: script.slides.length, cover: i === 0, hint: i === 0 ? COVER_HINT : "" },
      WIDTH,
      HEIGHT,
      cards[i],
    );
    writeFileSync(join(out, `slide-${i + 1}.png`), png);
    writeFileSync(join(out, `scene-${i + 1}.svg`), scenes[i].bytes);
    console.log(`slide ${i + 1} (${s.kind}): ${png.length} bytes, ${Date.now() - started} ms`);
    pngs.push(png);
  }
  const pdf = await carouselPdf(pngs, WIDTH, HEIGHT, script.metaphor);
  writeFileSync(join(out, "carousel.pdf"), pdf);
  console.log(`carousel.pdf: ${pdf.length} bytes, ${pngs.length} pages -> ${out}`);
}

void main();
