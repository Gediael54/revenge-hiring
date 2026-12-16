// Direction 5, "sistema": the Revenge Hiring site identity + iso data blocks + diagram precision + ink annotations.
import { page, iso, isoBox, poly, isoPt, wobble, sketchArrow, sketchCircle, markerBand, rng } from "./lib.mjs";

const K = {
  forest: "#163b2b", leaf: "#1f5e3b", deep: "#0e271c", paper: "#f2f0e4", panel: "#fbfaf3",
  ink: "#1b2a1e", sun: "#e9c46a", river: "#2c7a74", soft: "#4f6152",
};

const css = (bg) => `
.slide{background:${bg}}
.chip{position:absolute;display:inline-flex;align-items:center;gap:12px;height:64px;padding:0 24px;border:3px solid ${K.ink};
  border-radius:6px;font:700 30px Inter;letter-spacing:.01em;color:${K.ink};background:${K.panel};box-shadow:5px 5px 0 ${K.ink}}
.chip .dot{width:14px;height:14px;border-radius:50%;background:${K.leaf}}
.count{background:${K.sun}}
.count{gap:3px}.count b{font-size:34px}.count span{font-weight:500;opacity:.7}
.mk{position:relative;white-space:nowrap;z-index:0}
.mk svg{position:absolute;z-index:-1;overflow:visible}
.tag{position:absolute;font:700 28px Mono;color:${K.ink};background:${K.panel};border:2.5px solid ${K.ink};border-radius:5px;
  padding:4px 14px;box-shadow:4px 4px 0 ${K.ink}}
.name{position:absolute;font:700 34px Mono;color:${K.ink};transform:translateX(-50%);letter-spacing:-.01em}
.note{position:absolute;font:500 32px Inter;font-style:italic;line-height:1.2}
`;

// marker underline (green slides) / highlighter (cream slides) placed behind a word
function mark(word, kind = "under", seed = 4) {
  const d = kind === "under" ? markerBand(0, 400, 0, 34, seed) : markerBand(0, 400, 0, 70, seed);
  const style = kind === "under"
    ? "left:-10px;bottom:-14px;width:calc(100% + 20px);height:34px"
    : "left:-10px;bottom:4px;width:calc(100% + 14px);height:60%";
  const vb = kind === "under" ? "-12 -22 424 44" : "-12 -40 424 80";
  return `<span class="mk">${word}<svg style="${style}" viewBox="${vb}" preserveAspectRatio="none"><path d="${d}" fill="${K.sun}"/></svg></span>`;
}

// paper-white data block with table rows on its front face; state colours the lid
function block(P, x, y, z, s, state = "idle", line = K.ink) {
  const col = {
    idle: { top: K.panel, left: "#dcd8c3", right: "#bfba9f" },
    run: { top: K.sun, left: "#d0a645", right: "#ad8630" },
    done: { top: "#4f9a6c", left: K.leaf, right: "#174a30" },
  }[state];
  const stroke = `stroke="${line}" stroke-width="3" stroke-linejoin="round"`;
  let g = isoBox(P, x, y, z, s, s, s, col, stroke);
  // table rows on the left (front) face
  for (let i = 1; i <= 3; i++) {
    const zz = z + s - i * (s / 4.2);
    const a = P(x + s * 0.18, y + s, zz), b = P(x + s * 0.82, y + s, zz);
    g += `<line x1="${a[0]}" y1="${a[1]}" x2="${b[0]}" y2="${b[1]}" stroke="${line}" stroke-opacity=".45" stroke-width="3" stroke-linecap="round"/>`;
  }
  return g;
}

// ---------------- capa ----------------
function baton(hand, tip, line) {
  // the recurring object: a slim cream baton with a yellow cork grip
  const dx = tip[0] - hand[0], dy = tip[1] - hand[1];
  const g = [hand[0] + dx * 0.2, hand[1] + dy * 0.2];
  return `<line x1="${hand[0]}" y1="${hand[1]}" x2="${tip[0]}" y2="${tip[1]}" stroke="${line}" stroke-width="15" stroke-linecap="round"/>` +
    `<line x1="${hand[0]}" y1="${hand[1]}" x2="${tip[0]}" y2="${tip[1]}" stroke="${K.panel}" stroke-width="8" stroke-linecap="round"/>` +
    `<line x1="${hand[0]}" y1="${hand[1]}" x2="${g[0]}" y2="${g[1]}" stroke="${line}" stroke-width="30" stroke-linecap="round"/>` +
    `<line x1="${hand[0]}" y1="${hand[1]}" x2="${g[0]}" y2="${g[1]}" stroke="${K.sun}" stroke-width="22" stroke-linecap="round"/>` +
    `<circle cx="${hand[0]}" cy="${hand[1]}" r="15" fill="${K.sun}" stroke="${line}" stroke-width="3.5"/>`;
}

function capa(bg = "green") {
  const green = bg === "green";
  const back = green ? K.forest : K.paper;
  const fg = green ? K.paper : K.ink;
  const line = K.ink;
  const P = iso(598, 262);
  const slab = green
    ? { top: "#2b6b47", left: "#1f5e3b", right: "#184c31" }
    : { top: "#e4e0cc", left: "#cfcab0", right: "#b8b295" };
  const sst = `stroke="${line}" stroke-width="3.5" stroke-linejoin="round"`;
  let art = "";
  const s = 74, gap = 40, depth = 116;
  const tiers = [
    { y: 0, h: 110, states: ["idle", "done", "idle", "idle"] },
    { y: depth, h: 66, states: ["done", "run", "idle", "done"] },
    { y: 2 * depth, h: 22, states: ["idle", "idle", "run", "idle"] },
  ];
  const len = 4 * s + 5 * gap;
  const centres = [];
  for (const t of tiers) {
    art += isoBox(P, 0, t.y, 0, len, depth, t.h, slab, sst);
    t.states.forEach((st, i) => {
      const bx = gap + i * (s + gap), by = t.y + (depth - s) / 2;
      art += block(P, bx, by, t.h, s, st, line);
      if (st === "run") centres.push(P(bx + s / 2, by + s / 2, t.h + s));
    });
  }
  // baton in front-left, swinging toward the orchestra
  const hand = [128, 735], tip = [350, 478];
  for (const r of centres) art += `<line x1="${tip[0]}" y1="${tip[1]}" x2="${r[0]}" y2="${r[1] - 6}" stroke="${green ? K.sun : K.ink}" stroke-width="4" stroke-dasharray="1 12" stroke-linecap="round"/>`;
  for (const r of centres) art += `<circle cx="${r[0]}" cy="${r[1] - 6}" r="7" fill="${K.sun}" stroke="${line}" stroke-width="3"/>`;
  art += baton(hand, tip, line);
  // hand-drawn layer: two motion arcs behind the tip
  const ink = green ? K.sun : K.ink;
  const arc = (r0, seed) => {
    const pts = [];
    const a0 = Math.atan2(tip[1] - hand[1], tip[0] - hand[0]);
    for (let i = 0; i <= 6; i++) { const a = a0 - 0.62 + i * 0.08; pts.push([hand[0] + Math.cos(a) * r0, hand[1] + Math.sin(a) * r0]); }
    return wobble(pts, seed, 1.4, 26);
  };
  art += `<path d="${arc(250, 11)}" fill="none" stroke="${ink}" stroke-width="5" stroke-linecap="round"/>`;
  art += `<path d="${arc(300, 12)}" fill="none" stroke="${ink}" stroke-width="5" stroke-linecap="round" stroke-dasharray="40 14"/>`;

  const cue = sketchArrow(0, 18, 86, 14, 0.12, 9, 1.2, 18);
  const body = `<div class="slide">
<svg class="layer" viewBox="0 0 1080 1350">${art}</svg>
<div class="chip" style="left:64px;top:64px"><i class="dot"></i>Airflow</div>
<div class="chip count" style="right:70px;top:64px"><b>1</b><span>/8</span></div>
<h1 class="abs" style="left:64px;right:64px;top:850px;font:700 100px/1.02 Fraunces;color:${fg};letter-spacing:-.025em">
O Airflow é o ${mark("maestro", "under", 4)} da orquestra de dados</h1>
<div class="abs" style="left:64px;bottom:72px;display:flex;align-items:center;gap:18px;font:700 32px Inter;color:${fg}">
Deslize para ver a história<svg width="100" height="36" viewBox="0 0 100 36" style="overflow:visible"><path d="${cue}" fill="none" stroke="${green ? K.sun : K.ink}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/></svg></div>
</div>`;
  return page(body, css(back) + (green ? `.chip{box-shadow:5px 5px 0 ${K.deep}}` : ""));
}

// ---------------- fluxo ----------------
function fluxo(bg = "cream") {
  const green = bg === "green";
  const back = green ? K.forest : K.paper;
  const fg = green ? K.paper : K.ink;
  const line = K.ink;
  const s = 104;
  const ox = 210, oy = 830;
  const P = iso(ox, oy);
  const W2 = (u, v) => [u + v - s / 2, -u + v - s / 2]; // screen-right u, screen-down v -> world corner of a centred block
  const nodes = [
    { id: "extract", u: 0, v: 0, st: "done", n: "1" },
    { id: "clean", u: 190, v: -180, st: "run", n: "2" },
    { id: "validate", u: 190, v: 180, st: "run", n: "2" },
    { id: "load", u: 380, v: 0, st: "idle", n: "3" },
  ];
  const F = Object.fromEntries(nodes.map((nd) => {
    const [x, y] = W2(nd.u, nd.v);
    return [nd.id, { x, y, c: P(x + s / 2, y + s / 2, 0) }];
  }));
  let art = "", html = "";
  // DAG frame: precise dashed rounded rect behind the graph
  const fx = 64, fy = 440, fw = 952, fh = 730;
  art += `<rect x="${fx}" y="${fy}" width="${fw}" height="${fh}" rx="18" fill="${green ? "#1a4532" : "#e9e6d6"}" stroke="${fg}" stroke-opacity=".6" stroke-width="3" stroke-dasharray="16 11"/>`;
  html += `<div class="tag" style="left:${fx + 34}px;top:${fy - 24}px;background:${K.sun}">DAG</div>`;
  // edges (crisp, ground level, centre to centre trimmed)
  const edge = (a, b) => {
    const A = [F[a].c[0], F[a].c[1] - s * 0.5], B = [F[b].c[0], F[b].c[1] - s * 0.5];
    const dx = B[0] - A[0], dy = B[1] - A[1], L = Math.hypot(dx, dy);
    const ux = dx / L, uy = dy / L;
    const a0 = [A[0] + ux * 112, A[1] + uy * 112], h = [B[0] - ux * 112, B[1] - uy * 112];
    const l = [h[0] - ux * 24 - uy * 13, h[1] - uy * 24 + ux * 13], r = [h[0] - ux * 24 + uy * 13, h[1] - uy * 24 - ux * 13];
    return `<line x1="${a0[0]}" y1="${a0[1]}" x2="${h[0] - ux * 10}" y2="${h[1] - uy * 10}" stroke="${fg}" stroke-width="5" stroke-linecap="round"/>` +
      `<polygon points="${isoPt(h)} ${isoPt(l)} ${isoPt(r)}" fill="${fg}" stroke="${fg}" stroke-width="3" stroke-linejoin="round"/>`;
  };
  art += edge("extract", "clean") + edge("extract", "validate") + edge("clean", "load") + edge("validate", "load");
  for (const nd of [...nodes].sort((a, b) => F[a.id].c[1] - F[b.id].c[1])) {
    const f = F[nd.id];
    art += `<ellipse cx="${f.c[0] + 14}" cy="${f.c[1] + 10}" rx="${s * 0.95}" ry="${s * 0.32}" fill="${line}" opacity=".12"/>`;
    art += block(P, f.x, f.y, 0, s, nd.st, line);
  }
  for (const nd of nodes) {
    const c = F[nd.id].c;
    const bx = c[0] - s * 0.866 - 4, by = c[1] - s * 1.5 + 4;
    art += `<circle cx="${bx + 4}" cy="${by + 4}" r="27" fill="${line}"/>`;
    art += `<circle cx="${bx}" cy="${by}" r="27" fill="${nd.st === "idle" ? K.panel : K.sun}" stroke="${line}" stroke-width="3"/>`;
    art += `<text x="${bx}" y="${by + 11}" text-anchor="middle" font-family="Inter" font-weight="700" font-size="30" fill="${line}">${nd.n}</text>`;
    html += `<div class="name" style="left:${c[0]}px;top:${c[1] + 62}px;color:${fg}">${nd.id}</div>`;
  }
  // "task" chip with a leader line to validate's right face
  const v = F.validate;
  const tA = P(v.x + s, v.y + s * 0.5, s * 0.55);
  art += `<polyline points="${tA[0]},${tA[1]} ${tA[0] + 70},${tA[1] + 70} ${tA[0] + 120},${tA[1] + 70}" fill="none" stroke="${fg}" stroke-width="3"/><circle cx="${tA[0]}" cy="${tA[1]}" r="7" fill="${fg}" stroke="${line}" stroke-width="2"/>`;
  html += `<div class="tag" style="left:${tA[0] + 120}px;top:${tA[1] + 46}px">task</div>`;
  // hand-drawn note above load, arrow to the clean badge
  const ink = green ? K.sun : K.ink;
  const cb = [F.clean.c[0] - s * 0.866 - 4, F.clean.c[1] - s * 1.5 + 4];
  const nx = 690, ny = 505;
  html += `<div class="note" style="left:${nx}px;top:${ny}px;color:${fg};transform:rotate(-3deg)">os dois <b style="font-style:normal">2</b> rodam<br>em paralelo</div>`;
  art += `<path d="${sketchArrow(nx - 14, ny + 30, cb[0] + 44, cb[1] - 18, 0.28, 31, 1.4, 20)}" fill="none" stroke="${ink}" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>`;

  const body = `<div class="slide">
<svg class="layer" viewBox="0 0 1080 1350">${art}</svg>
<div class="chip" style="left:64px;top:64px"><i class="dot"></i>Airflow</div>
<div class="chip count" style="right:70px;top:64px"><b>4</b><span>/8</span></div>
<h2 class="abs" style="left:64px;right:70px;top:190px;font:700 66px/1.1 Fraunces;color:${fg};letter-spacing:-.02em">
A partitura é o ${mark("DAG", green ? "under" : "hi", 8)}: cada tarefa sabe quem vem antes.</h2>
${html}
</div>`;
  return page(body, css(back) + (green ? `.chip{box-shadow:5px 5px 0 ${K.deep}}` : ""));
}

export const slides = {
  capa: capa("green"),
  fluxo: fluxo("cream"),
  "capa-cream": capa("cream"),
  "fluxo-green": fluxo("green"),
};
