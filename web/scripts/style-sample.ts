/**
 * Renders the tip fixtures (tests/fixtures/tip-script-*.json) in every style with the code drawing, no AI, to look
 * at the slides: cd web && npm run style-sample [-- <fixture> <style>...]. Output in web/.carousel-sample/styles/.
 */
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { renderSlide } from "../lib/posts/styles/render";
import { parseScript, STYLES, type StyleId } from "../lib/posts/styles/script";

const FIXTURES: Record<string, string> = { "python-tenacity": "Python", "airflow-pools": "Airflow" };

const args = process.argv.slice(2);
const fixtures = args.filter((a) => a in FIXTURES);
const styles = args.filter((a): a is StyleId => (STYLES as readonly string[]).includes(a));
const out = join(process.cwd(), ".carousel-sample", "styles");
mkdirSync(out, { recursive: true });
for (const fx of fixtures.length ? fixtures : Object.keys(FIXTURES)) {
  const script = parseScript(JSON.parse(readFileSync(join(process.cwd(), `tests/fixtures/tip-script-${fx}.json`), "utf8")));
  for (const style of styles.length ? styles : STYLES) {
    for (let i = 0; i < script.slides.length; i++) {
      const t = Date.now();
      const r = renderSlide({ script, index: i, style, topic: FIXTURES[fx], postId: fx });
      const file = join(out, `${fx}-${style}-${i + 1}.png`);
      writeFileSync(file, r.png);
      console.log(`${file} ${Date.now() - t} ms`);
    }
  }
}
