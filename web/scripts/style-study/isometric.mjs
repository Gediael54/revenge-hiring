// Direction 2, "isometric": a data factory in true 30° isometric, light from top-left, restrained slate + blue + one orange.
import { page, iso, isoBox, poly, isoPt } from "./lib.mjs";

const C = { bg1: "#eef1f6", bg2: "#d9e0ea", ink: "#1c2436", sub: "#55607a", blue: "#3b6cf6", orange: "#ff8a3d" };
const SLATE = { top: "#ffffff", left: "#d3dbe7", right: "#b3bfd1" };
const FLOOR = { top: "#d3dbe7", left: "#c5cedc", right: "#aab5c7" };
const BLUE = { top: "#7aa0ff", left: "#3b6cf6", right: "#2b52c4" };
const ORANGE = { top: "#ffb27d", left: "#ff8a3d", right: "#d9682a" };
const BELT = { top: "#3a4560", left: "#2a3248", right: "#1f2638" };

const css = `
.slide{background:linear-gradient(170deg,${C.bg1},${C.bg2})}
.chip{position:absolute;font:700 28px Inter;color:${C.ink};background:#fff;border-radius:999px;padding:12px 24px;box-shadow:0 6px 18px -8px rgba(28,36,54,.4)}
.name{position:absolute;font:700 30px Mono;color:${C.ink};transform:translate(-50%,0)}
.term{position:absolute;font:700 26px Mono;color:#fff;background:${C.ink};border-radius:8px;padding:6px 14px}
`;

// a station: box + a screen on the left face + LEDs on the right face
function station(P, x, y, w, d, h, top) {
  let g = isoBox(P, x, y, 0, w, d, h, { ...SLATE, top: top || SLATE.top });
  const a = P(x + w * 0.15, y + d, h * 0.82), b = P(x + w * 0.85, y + d, h * 0.82), c = P(x + w * 0.85, y + d, h * 0.4), e = P(x + w * 0.15, y + d, h * 0.4);
  g += poly([a, b, c, e], "#2a3248");
  const ln = (t, col) => { const p = P(x + w * (0.22 + t), y + d, h * 0.72), q = P(x + w * (0.22 + t + 0.3), y + d, h * 0.72 - 0); return `<line x1="${p[0]}" y1="${p[1] + 0}" x2="${q[0]}" y2="${q[1]}" stroke="${col}" stroke-width="5" stroke-linecap="round"/>`; };
  g += ln(0, "#7aa0ff") + `<g transform="translate(0,14)">${ln(0.1, "#56607a")}</g>`;
  for (let i = 0; i < 3; i++) { const p = P(x + w, y + d * (0.25 + i * 0.18), h * 0.75); g += `<circle cx="${p[0]}" cy="${p[1]}" r="5" fill="${i === 0 ? "#3ddc97" : "#7e8aa3"}"/>`; }
  return g;
}
function cylinder(P, cx, cy, r, h, col) {
  const c0 = P(cx, cy, 0), c1 = P(cx, cy, h);
  const rx = r * 1.2247, ry = r * 0.7071;
  let g = `<path d="M${c0[0] - rx},${c1[1]} V${c0[1]} A${rx},${ry} 0 0 0 ${c0[0] + rx},${c0[1]} V${c1[1]} Z" fill="${col.left}"/>`;
  g += `<path d="M${c0[0]},${c0[1] + ry} A${rx},${ry} 0 0 0 ${c0[0] + rx},${c0[1]} V${c1[1]} H${c0[0]} Z" fill="${col.right}" opacity=".55"/>`;
  for (const t of [0.35, 0.68]) { const yy = c0[1] - h * t; g += `<path d="M${c0[0] - rx},${yy} A${rx},${ry} 0 0 0 ${c0[0] + rx},${yy}" fill="none" stroke="${col.right}" stroke-width="4"/>`; }
  g += `<ellipse cx="${c1[0]}" cy="${c1[1]}" rx="${rx}" ry="${ry}" fill="${col.top}"/>`;
  return g;
}
function belt(P, x1, y1, x2, y2, wd = 34) {
  const xa = Math.min(x1, x2), ya = Math.min(y1, y2);
  const w = Math.abs(x2 - x1) || wd, d = Math.abs(y2 - y1) || wd;
  let g = isoBox(P, xa - (x1 === x2 ? wd / 2 : 0), ya - (y1 === y2 ? wd / 2 : 0), 0, w, d, 10, BELT);
  const n = Math.floor(Math.max(w, d) / 22);
  for (let i = 1; i < n; i++) {
    const t = i / n;
    const [p, q] = x1 === x2
      ? [P(x1 - wd / 2 + 4, ya + d * t, 10), P(x1 + wd / 2 - 4, ya + d * t, 10)]
      : [P(xa + w * t, y1 - wd / 2 + 4, 10), P(xa + w * t, y1 + wd / 2 - 4, 10)];
    g += `<line x1="${p[0]}" y1="${p[1]}" x2="${q[0]}" y2="${q[1]}" stroke="#56607a" stroke-width="2"/>`;
  }
  return g;
}
const packet = (P, x, y, col = BLUE) => isoBox(P, x - 11, y - 11, 10, 22, 22, 22, col);

function capa() {
  const P = iso(540, 480);
  let g = isoBox(P, -210, -210, -26, 420, 420, 26, FLOOR);
  const racks = [[-170, 100, 120], [-55, 100, 150], [100, 100, 170], [100, -55, 150], [100, -170, 120]];
  const tower = [-120, -120, 110];
  // belts from each rack to the tower
  g += belt(P, -135, 100, -135, -10) + belt(P, -20, 100, -20, -10) + belt(P, 100, -20, -10, -20) + belt(P, 100, -135, -10, -135);
  const items = [];
  racks.forEach(([x, y, h], i) => items.push({ k: x + y, s: station(P, x, y, 70, 70, h, i === 2 ? ORANGE.top : SLATE.top) }));
  const [tx, ty, tw] = tower;
  items.push({ k: tx + ty, s: isoBox(P, tx, ty, 0, tw, tw, 200, SLATE) + isoBox(P, tx + 10, ty + 10, 200, tw - 20, tw - 20, 22, BLUE) });
  for (const [x, y, c] of [[-135, 40, BLUE], [-20, 20, ORANGE], [40, -20, BLUE], [30, -135, BLUE]]) items.push({ k: x + y + 1, s: packet(P, x, y, c) });
  items.sort((a, b) => a.k - b.k).forEach((it) => (g += it.s));
  const a0 = P(tx + tw / 2, ty + tw / 2, 222), tip = P(tx + tw / 2, ty + tw / 2, 300);
  g += `<line x1="${a0[0]}" y1="${a0[1]}" x2="${tip[0]}" y2="${tip[1]}" stroke="${C.ink}" stroke-width="6" stroke-linecap="round"/><circle cx="${tip[0]}" cy="${tip[1]}" r="12" fill="${C.orange}"/>`;
  let beams = "";
  racks.forEach(([x, y, h]) => { const r = P(x + 35, y + 35, h); beams += `<line x1="${tip[0]}" y1="${tip[1]}" x2="${r[0]}" y2="${r[1]}" stroke="${C.blue}" stroke-width="3" stroke-dasharray="3 10" stroke-linecap="round"/><circle cx="${r[0]}" cy="${r[1]}" r="6" fill="${C.blue}"/>`; });
  const body = `<div class="slide">
<svg class="layer" viewBox="0 0 1080 1350">${g}${beams}</svg>
<div class="chip" style="left:64px;top:64px">Airflow</div>
<div class="chip" style="right:64px;top:64px;font-family:Mono">1/8</div>
<h1 class="abs" style="left:64px;right:64px;top:870px;font:700 88px/1.05 Inter;letter-spacing:-.035em;color:${C.ink}">O Airflow é o <span style="color:${C.blue}">maestro</span> da orquestra de dados</h1>
<div class="abs" style="left:64px;bottom:72px;font:700 30px Inter;color:${C.sub}">Deslize para ver a história →</div>
</div>`;
  return page(body, css);
}

function fluxo() {
  const P = iso(380, 600);
  let g = isoBox(P, -110, -200, -24, 610, 400, 24, FLOOR);
  g += belt(P, 30, 0, 120, 0) + belt(P, 120, -110, 120, 110) + belt(P, 120, -110, 200, -110) + belt(P, 120, 110, 200, 110)
    + belt(P, 290, -110, 360, -110) + belt(P, 290, 110, 360, 110) + belt(P, 360, -110, 360, 110) + belt(P, 360, 0, 400, 0);
  const st = [
    { id: "extract", x: -60, y: -45, c: SLATE.top },
    { id: "clean", x: 200, y: -155, c: BLUE.top },
    { id: "validate", x: 200, y: 65, c: BLUE.top },
  ];
  const items = st.map((q) => ({ k: q.x + q.y, s: station(P, q.x, q.y, 90, 90, 90, q.c) }));
  items.push({ k: 430, s: cylinder(P, 450, 0, 50, 110, { top: "#ffb27d", left: "#ff8a3d", right: "#b9501a" }) });
  for (const [x, y, c] of [[80, 0, BLUE], [120, 60, BLUE], [330, -110, ORANGE], [360, 50, ORANGE]]) items.push({ k: x + y + 1, s: packet(P, x, y, c) });
  items.sort((a, b) => a.k - b.k).forEach((it) => (g += it.s));
  let html = "", over = "";
  // label chips: [name, anchor world (x,y,z), chip offset dx, dy, number]
  const lab = [["extract", -15, 0, 90, -40, -150, 1], ["clean", 245, -110, 90, 0, -150, 2], ["validate", 245, 110, 90, -290, 110, 2], ["load", 450, 0, 110, 40, -150, 3]];
  for (const [id, x, y, z, dx, dy, n] of lab) {
    const a = P(x, y, z);
    const cx = a[0] + dx, cy = a[1] + dy;
    over += `<polyline points="${a[0]},${a[1]} ${a[0]},${cy + 26} ${cx + 30},${cy + 26}" fill="none" stroke="${C.ink}" stroke-width="3"/><circle cx="${a[0]}" cy="${a[1]}" r="6" fill="${C.ink}"/>`;
    html += `<div class="term" style="left:${cx}px;top:${cy}px;display:flex;gap:12px;align-items:center;padding:6px 16px 6px 6px;background:#fff;color:${C.ink};box-shadow:0 6px 16px -8px rgba(28,36,54,.5)"><b style="width:40px;height:40px;border-radius:50%;display:grid;place-items:center;background:${n === 2 ? C.blue : C.ink};color:#fff;font:700 24px Inter">${n}</b>${id}</div>`;
  }
  const tk = P(290, 110, 45);
  over += `<polyline points="${tk[0]},${tk[1]} ${tk[0]},${tk[1] + 130} ${tk[0] + 40},${tk[1] + 130}" fill="none" stroke="${C.blue}" stroke-width="3"/><circle cx="${tk[0]}" cy="${tk[1]}" r="6" fill="${C.blue}"/>`;
  html += `<div class="term" style="left:${tk[0] + 40}px;top:${tk[1] + 108}px;background:${C.blue}">task</div>`;
  html += `<div class="abs" style="left:64px;top:1080px;display:flex;gap:18px;align-items:center;font:500 30px Inter;color:${C.sub}"><span class="term" style="position:static;background:${C.blue}">DAG</span>a fábrica inteira, com a ordem das esteiras</div>`;
  const body = `<div class="slide">
<svg class="layer" viewBox="0 0 1080 1350">${g}${over}</svg>
<div class="chip" style="left:64px;top:64px">Airflow</div>
<div class="chip" style="right:64px;top:64px;font-family:Mono">4/8</div>
<h2 class="abs" style="left:64px;right:64px;top:180px;font:700 60px/1.12 Inter;letter-spacing:-.03em;color:${C.ink}">A partitura é o <span style="color:${C.blue}">DAG</span>: cada tarefa sabe quem vem antes.</h2>
${html}
</div>`;
  return page(body, css);
}

export const slides = { capa: capa(), fluxo: fluxo() };
