// Usage: node render.mjs sistema isometric sketch diagram  -> writes estilo-<style>-<slide>.png
import { createRequire } from "node:module";
const require = createRequire(new URL("../../package.json", import.meta.url));
const { chromium } = require("playwright");
const OUT = process.env.STYLE_OUT ?? new URL("../../.style-study", import.meta.url).pathname;
import { mkdirSync } from "node:fs";
mkdirSync(OUT, { recursive: true });

const names = process.argv.slice(2);
const browser = await chromium.launch();
const ctx = await browser.newContext({ viewport: { width: 1080, height: 1350 }, deviceScaleFactor: 1 });
const pg = await ctx.newPage();
for (const name of names) {
  const mod = await import(`./${name}.mjs?t=${Date.now()}`);
  for (const [slug, html] of Object.entries(mod.slides)) {
    await pg.setContent(html, { waitUntil: "load" });
    await pg.evaluate(() => document.fonts.ready);
    const file = `${OUT}/estilo-${name}-${slug}.png`;
    await pg.screenshot({ path: file, clip: { x: 0, y: 0, width: 1080, height: 1350 } });
    console.log(file);
  }
}
await browser.close();
