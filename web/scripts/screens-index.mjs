// Builds e2e-screens/index.html: every screenshot of the layout sweep, grouped by screen, smallest size first.
// Run with `npm run visual` (takes the pictures first).
import { readdirSync, writeFileSync } from "node:fs";

const dir = "e2e-screens";
const files = readdirSync(dir).filter((f) => f.endsWith(".png"));
const size = (f) => Number(/_(\d+)x\d+/.exec(f)?.[1] ?? 0);
const screen = (f) => f.replace(/_?\d+x\d+.*$/, "").replace(/_/g, " ").trim() || "/";
const groups = new Map();
for (const f of files.sort((a, b) => size(a) - size(b))) groups.set(screen(f), [...(groups.get(screen(f)) ?? []), f]);

const html = `<!doctype html><html lang="pt-BR"><meta charset="utf-8"><title>Telas do Revenge Hiring</title>
<style>body{font:14px system-ui;margin:24px;background:#f4f2ea}h2{margin:32px 0 8px}
.row{display:flex;gap:16px;overflow-x:auto;align-items:flex-start;padding-bottom:8px}
figure{margin:0;background:#fff;border:1px solid #ccc;padding:6px}figcaption{font-weight:600;margin-bottom:4px}
img{display:block;width:280px;height:auto}a:hover img{outline:3px solid #e9c46a}</style>
<h1>Telas em todos os tamanhos (${files.length} capturas)</h1>
${[...groups].map(([name, list]) => `<h2>${name}</h2><div class="row">${list
  .map((f) => `<figure><figcaption>${(/(\d+x\d+)/.exec(f) ?? ["", ""])[1]}</figcaption><a href="${f}" target="_blank"><img src="${f}" loading="lazy" alt="${f}"></a></figure>`)
  .join("")}</div>`).join("\n")}`;
writeFileSync(`${dir}/index.html`, html);
console.log(`${dir}/index.html: ${files.length} screenshots in ${groups.size} groups`);
