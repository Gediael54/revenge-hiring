// Direction 3, "sketch": notebook zine — off-white paper, wobbly ink, two marker colours.
import { page, wobble, sketchRect, sketchCircle, sketchArrow, markerBand, rng, markSpan } from "./lib.mjs";

const C = { paper: "#fbf8f1", ink: "#22201c", rule: "#dfe6ee", orange: "#ff7a3d", blue: "#8ec5ff" };
const css = `
.slide{background:${C.paper};background-image:linear-gradient(${C.rule} 2px,transparent 2px);background-size:100% 54px;background-position:0 30px}
.hand{font-family:Inter;font-weight:700;color:${C.ink}}
.lbl{position:absolute;font:700 34px Mono;color:${C.ink};transform:translate(-50%,-50%)}
.note{position:absolute;font:500 32px/1.2 Inter;font-style:italic;color:${C.ink}}
`;
const stroke = (d, w = 4, c = C.ink, extra = "") => `<path d="${d}" fill="none" stroke="${c}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round" ${extra}/>`;
const band = (x1, x2, y, h, c, seed) => `<path d="${markerBand(x1, x2, y, h, seed)}" fill="${c}" opacity=".85"/>`;

function capa() {
  let s = "";
  // a hand-drawn score: five staff lines with task boxes as notes, linked by arrows
  for (let i = 0; i < 5; i++) s += stroke(wobble([[60, 330 + i * 34], [1020, 330 + i * 34]], 40 + i, 1.6, 60), 2.5, "#8b857a");
  const notes = [[150, 345], [330, 300], [330, 430], [520, 365], [700, 300], [700, 430], [880, 365]];
  const fills = [C.blue, C.orange, null, C.blue, null, C.orange, C.blue];
  notes.forEach(([x, y], i) => {
    if (fills[i]) s += `<path d="${sketchRect(x - 44, y - 30, 88, 60, 60 + i, 1.2)}" fill="${fills[i]}" opacity=".9"/>`;
    s += stroke(sketchRect(x - 44, y - 30, 88, 60, 70 + i, 1.4), 4);
    s += stroke(wobble([[x + 44, y], [x + 44, y - 130 + (i % 2) * 20]], 90 + i, 1, 30), 4);
  });
  const edges = [[0, 1], [0, 2], [1, 3], [2, 3], [3, 4], [3, 5], [4, 6], [5, 6]];
  for (const [a, b] of edges) {
    const [x1, y1] = notes[a], [x2, y2] = notes[b];
    s += stroke(sketchArrow(x1 + 50, y1 + (y2 - y1) * 0.15, x2 - 54, y2 - (y2 - y1) * 0.15, 0.08, 100 + a * 9 + b, 1, 16), 3.5);
  }
  // annotation
  s += stroke(sketchArrow(830, 575, 735, 478, -0.3, 5, 1.4, 20), 4, C.ink);
  // title underline
  const body = `<div class="slide">
<svg class="layer" viewBox="0 0 1080 1350">${s}
${stroke(sketchRect(60, 60, 200, 68, 3, 1.4), 4)}${stroke(sketchCircle(968, 94, 62, 46, 4, 2.2), 4)}</svg>
<div class="hand abs" style="left:96px;top:76px;font-size:32px">Airflow</div>
<div class="abs" style="left:928px;top:72px;font:700 36px Mono;color:${C.ink}">1/8</div>
<div class="note" style="left:770px;top:570px;transform:rotate(-4deg)">cada caixinha<br>é uma tarefa</div>
<h1 class="abs" style="left:64px;right:70px;top:760px;font:700 96px/1.04 Fraunces;color:${C.ink};letter-spacing:-.02em">O Airflow é o ${markSpan("maestro", C.orange, "under", 9)} da orquestra de dados</h1>
<div class="abs" style="left:64px;bottom:80px;font:700 34px Inter;color:${C.ink};display:flex;gap:18px;align-items:center">Deslize para ver a história
<svg width="120" height="40" style="overflow:visible">${stroke(sketchArrow(0, 22, 100, 16, 0.15, 12, 1.5, 20), 4.5, C.orange)}</svg></div>
</div>`;
  return page(body, css);
}

function fluxo() {
  let s = "";
  const B = { extract: [70, 610, 250, 120], clean: [420, 470, 230, 110], validate: [420, 820, 260, 110], load: [790, 640, 220, 120] };
  const fill = { extract: C.blue, clean: C.orange, validate: C.orange, load: C.blue };
  let i = 0;
  for (const [k, [x, y, w, h]] of Object.entries(B)) {
    s += `<path d="${sketchRect(x + 8, y + 8, w, h, 20 + i, 1)}" fill="${fill[k]}" opacity=".9"/>`;
    s += stroke(sketchRect(x, y, w, h, 30 + i, 1.6), 4.5);
    i++;
  }
  const mid = (k, side) => { const [x, y, w, h] = B[k]; return [side === "r" ? x + w + 12 : x - 14, y + h / 2]; };
  const link = (a, b, seed) => { const p = mid(a, "r"), q = mid(b, "l"); return stroke(sketchArrow(p[0], p[1], q[0], q[1], (q[1] - p[1]) > 0 ? -0.12 : 0.12, seed, 1.3, 22), 4.5); };
  s += link("extract", "clean", 1) + link("extract", "validate", 2) + link("clean", "load", 3) + link("validate", "load", 4);
  // numbered circles
  const num = [[B.extract, "1"], [B.clean, "2"], [B.validate, "2"], [B.load, "3"]];
  // DAG: a loose hand-drawn cloud around everything
  s += stroke(sketchCircle(540, 740, 480, 320, 77, 5, 1.06), 3.5, C.ink, 'stroke-dasharray="2 12"');
  // annotations
  s += stroke(sketchArrow(820, 1150, 690, 940, 0.25, 51, 1.6, 22), 4);
  s += stroke(sketchArrow(240, 1120, 310, 1010, -0.25, 52, 1.6, 22), 4);
  // parallel brace
  s += stroke(sketchArrow(545, 680, 545, 606, 0, 61, 0.8, 16), 4) + stroke(sketchArrow(545, 745, 545, 812, 0, 62, 0.8, 16), 4);
  // title highlight under DAG
  const body = `<div class="slide">
<svg class="layer" viewBox="0 0 1080 1350">${s}
${stroke(sketchRect(60, 60, 200, 68, 3, 1.4), 4)}${stroke(sketchCircle(968, 94, 62, 46, 4, 2.2), 4)}
${num.map(([[x, y], n], j) => `<circle cx="${x}" cy="${y}" r="26" fill="${C.paper}"/>` + stroke(sketchCircle(x, y, 26, 26, 200 + j, 1.2), 4)).join("")}</svg>
<div class="hand abs" style="left:96px;top:76px;font-size:32px">Airflow</div>
<div class="abs" style="left:928px;top:72px;font:700 36px Mono;color:${C.ink}">4/8</div>
${num.map(([[x, y], n]) => `<div class="abs" style="left:${x - 10}px;top:${y - 22}px;font:700 32px Inter">${n}</div>`).join("")}
<h2 class="abs" style="left:64px;right:70px;top:200px;font:700 64px/1.1 Fraunces;color:${C.ink};letter-spacing:-.015em">A partitura é o ${markSpan("DAG", C.orange, "hi", 14, .85)}: cada tarefa sabe quem vem antes.</h2>
${Object.entries(B).map(([k, [x, y, w, h]]) => `<div class="lbl" style="left:${x + w / 2}px;top:${y + h / 2}px">${k}</div>`).join("")}
<div class="note" style="left:470px;top:690px;transform:rotate(-3deg)">rodam juntas</div>
<div class="note" style="left:780px;top:1160px;transform:rotate(-3deg)">isso é uma <b style="font-style:normal;font-family:Mono">task</b></div>
<div class="note" style="left:90px;top:1130px;transform:rotate(2deg)">o desenho todo<br>= o <b style="font-style:normal;font-family:Mono">DAG</b></div>
</div>`;
  return page(body, css);
}

export const slides = { capa: capa(), fluxo: fluxo() };
