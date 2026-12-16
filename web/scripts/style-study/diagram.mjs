// Direction 4, "diagram": ByteByteGo-like — light canvas, numbered steps, rounded nodes with icons, crisp arrows.
import { page, icon } from "./lib.mjs";

const C = { bg: "#f7f8fb", ink: "#0f172a", sub: "#475569", line: "#94a3b8", grid: "#e6e9f0",
  blue: "#2563eb", violet: "#7c3aed", teal: "#0d9488", amber: "#d97706" };

const css = `
.slide{background:${C.bg};background-image:radial-gradient(${C.grid} 2px,transparent 2px);background-size:36px 36px;background-position:18px 18px}
.eyebrow{position:absolute;left:72px;top:72px;display:flex;gap:16px;align-items:center;font:700 28px Inter;color:${C.blue};letter-spacing:.08em;text-transform:uppercase}
.eyebrow i{width:40px;height:4px;background:${C.blue};border-radius:2px}
.counter{position:absolute;right:72px;top:64px;font:700 30px Mono;color:${C.sub};background:#fff;border:2px solid ${C.grid};border-radius:999px;padding:8px 22px}
.node{position:absolute;display:flex;align-items:center;gap:20px;background:#fff;border:2.5px solid ${C.ink};border-radius:22px;padding:18px 26px 18px 18px;
  box-shadow:0 10px 0 -2px ${C.grid}, 0 18px 30px -18px rgba(15,23,42,.35);font:700 36px Mono;color:${C.ink}}
.ic{width:72px;height:72px;border-radius:16px;display:grid;place-items:center}
.step{position:absolute;width:52px;height:52px;border-radius:50%;background:${C.ink};color:#fff;font:700 28px Inter;display:grid;place-items:center;border:4px solid ${C.bg}}
.term{position:absolute;font:700 26px Mono;color:${C.blue};background:#e8efff;border-radius:10px;padding:6px 14px}
`;

const nodeHtml = (x, y, label, ic, col, n) => `
<div class="node" style="left:${x}px;top:${y}px"><span class="ic" style="background:${col}1f"><svg width="48" height="48">${icon(ic, 0, 0, 48, col, 2.2)}</svg></span>${label}</div>
${n ? `<div class="step" style="left:${x - 22}px;top:${y - 26}px">${n}</div>` : ""}`;

function capa() {
  // a scheduler node fanning out to tasks: the conductor, as a diagram
  const hub = [540, 500];
  const outs = [[342, 330], [342, 670], [738, 330], [738, 670]];
  let svg = `<defs><marker id="a" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="${C.ink}"/></marker></defs>`;
  for (const [x, y] of outs) {
    const mx = (hub[0] + x) / 2;
    svg += `<path d="M${hub[0]},${hub[1]} C${mx},${hub[1]} ${mx},${y} ${x + (x < hub[0] ? 8 : -8)},${y}" fill="none" stroke="${C.ink}" stroke-width="3.5" marker-end="url(#a)"/>`;
  }
  const nd = [["extract", "extract", C.blue], ["clean", "clean", C.violet], ["validate", "validate", C.teal], ["load", "load", C.amber]];
  const hubX = (y) => y;
  const body = `<div class="slide">
<div class="eyebrow"><i></i>Airflow</div><div class="counter">1/8</div>
<svg class="layer" viewBox="0 0 1080 1350">${svg}</svg>
<div class="node" style="left:${hub[0] - 175}px;top:${hub[1] - 62}px;background:${C.ink};color:#fff;border-color:${C.ink}"><span class="ic" style="background:#ffffff1f"><svg width="48" height="48">${icon("baton", 0, 0, 48, "#fbbf24", 2.4)}</svg></span>scheduler</div>
${outs.map(([x, y], i) => `<div class="node" style="left:${x < 540 ? 72 : 738}px;width:270px;top:${y - 44}px;padding:14px 22px 14px 14px;font-size:30px"><span class="ic" style="width:56px;height:56px;background:${nd[i][2]}1f"><svg width="36" height="36">${icon(nd[i][1], 0, 0, 36, nd[i][2], 2.4)}</svg></span>${nd[i][0]}</div>`).join("")}
<h1 class="abs" style="left:72px;right:72px;top:820px;font:700 92px/1.04 Inter;letter-spacing:-.035em;color:${C.ink}">O Airflow é o <span style="color:${C.blue}">maestro</span> da orquestra de dados</h1>
<div class="abs" style="left:72px;bottom:72px;font:500 32px Inter;color:${C.sub};display:flex;gap:14px;align-items:center">Deslize para ver a história <b style="color:${C.ink};font-size:40px">→</b></div>
</div>`;
  return page(body, css);
}

function fluxo() {
  const N = { extract: [96, 650], clean: [436, 480], validate: [436, 820], load: [776, 650] };
  const w = { extract: 255, clean: 230, validate: 270, load: 210 };
  let svg = `<defs><marker id="a" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="${C.ink}"/></marker></defs>`;
  const midY = (k) => N[k][1] + 54;
  // orthogonal connectors
  const ortho = (a, b) => {
    const x1 = N[a][0] + w[a], y1 = midY(a), x2 = N[b][0] - 8, y2 = midY(b), mx = (x1 + x2) / 2;
    return `<path d="M${x1},${y1} H${mx - 20} Q${mx},${y1} ${mx},${y1 + Math.sign(y2 - y1) * 20} V${y2 - Math.sign(y2 - y1) * 20} Q${mx},${y2} ${mx + 20},${y2} H${x2}" fill="none" stroke="${C.ink}" stroke-width="3.5" marker-end="url(#a)"/>`;
  };
  svg += ortho("extract", "clean") + ortho("extract", "validate") + ortho("clean", "load") + ortho("validate", "load");
  // DAG bracket
  svg += `<rect x="60" y="380" width="960" height="600" rx="28" fill="none" stroke="${C.line}" stroke-width="2.5" stroke-dasharray="10 9"/>`;
  // parallel lane band
  svg += `<rect x="405" y="420" width="350" height="530" rx="22" fill="${C.violet}" fill-opacity=".05"/>`;
  const body = `<div class="slide">
<div class="eyebrow"><i></i>Airflow · como funciona</div><div class="counter">4/8</div>
<h2 class="abs" style="left:72px;right:72px;top:170px;font:700 62px/1.12 Inter;letter-spacing:-.03em;color:${C.ink}">A partitura é o <span style="color:${C.blue}">DAG</span>: cada tarefa sabe quem vem antes.</h2>
<svg class="layer" viewBox="0 0 1080 1350">${svg}</svg>
<div class="term" style="left:90px;top:358px">DAG</div>
<div class="abs" style="left:436px;top:432px;font:700 22px Inter;color:${C.violet};letter-spacing:.06em">EM PARALELO</div>
${nodeHtml(...N.extract, "extract", "extract", C.blue, 1)}
${nodeHtml(...N.clean, "clean", "clean", C.violet, 2)}
${nodeHtml(...N.validate, "validate", "validate", C.teal, 2)}
${nodeHtml(...N.load, "load", "load", C.amber, 3)}
<div class="term" style="left:640px;top:995px">task</div>
<svg class="layer" viewBox="0 0 1080 1350"><path d="M660,995 V935" stroke="${C.blue}" stroke-width="3"/><circle cx="660" cy="931" r="6" fill="${C.blue}"/></svg>
<div class="abs" style="left:72px;right:72px;top:1110px;display:grid;grid-template-columns:repeat(3,1fr);gap:28px;font:500 30px/1.3 Inter;color:${C.sub}">
<div><b style="color:${C.ink}">1 ·</b> extrai os dados da origem</div><div><b style="color:${C.ink}">2 ·</b> limpa e valida ao mesmo tempo</div><div><b style="color:${C.ink}">3 ·</b> carrega só depois dos dois</div></div>
</div>`;
  return page(body, css);
}

export const slides = { capa: capa(), fluxo: fluxo() };
