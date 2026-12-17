/**
 * The scenes of the closed vocabulary (script.ts, SCENE_IDS), written once against the Style primitives: where the
 * objects go, their state, how they connect, which one is the key element and where the term chips attach. The
 * cover is each style's own drawing. Positions are fractions of the scene's area, so the same scene fits under a
 * one-line or a three-line caption.
 */
import type { Canvas } from "./canvas";
import { center, grow, inside, intersects, leader, union, type Pt, type Rect } from "./kit";
import type { SceneId, Term } from "./script";
import type { Ctx, Glyph, Icon, NodeSpec, NodeState, Placed, SceneOut, Style } from "./style";
import { fit, measure } from "./text";

const at = (r: Rect, u: number, v: number): Pt => [r.x + r.w * u, r.y + r.h * v];
/** The scale of a scene: 1 on the study's 952 x 720 board. */
export const scaleOf = (r: Rect) => Math.min(1.1, r.w / 952, r.h / 720);

type N = [id: string, u: number, v: number, state: NodeState, icon: Icon, n?: string, size?: number];

/** Draws the nodes (back to front), then puts the edges under them. */
function graph(st: Style, c: Ctx, r: Rect, list: N[], edges: [string, string, "go" | "back" | "dashed"][], base = 104, named = true): Record<string, Placed> {
  const labels = named ? (c.slide.labels ?? []) : [];
  const s = scaleOf(r);
  // the names under the objects need room at the bottom
  if (labels.length) r = { ...r, h: r.h - 46 * s };
  // the seed moves each object a little up or down (a redo of the slide gives another arrangement of the same
  // scene); never sideways, since the gap to the neighbours is the width a name has
  const jitter = () => (c.rnd() - 0.5) * 0.04;
  const specs: NodeSpec[] = list.map(([id, u, v, state, icon, n, size], i) => ({
    id,
    c: at(r, u, v + jitter()),
    size: base * s * (size ?? 1),
    state,
    icon,
    n,
    label: labels[i],
    maxW: 0,
  }));
  // how wide a node may grow: up to its neighbours in the same row, and inside the area (badges included)
  for (const a of specs) {
    const row = specs.filter((b) => b !== a && Math.abs(b.c[1] - a.c[1]) < a.size);
    const gap = Math.min(...row.map((b) => Math.abs(b.c[0] - a.c[0])), Infinity);
    a.maxW = Math.min(gap - 28, 2 * Math.min(a.c[0] - r.x, r.x + r.w - a.c[0]) - 40, 420 * s);
  }
  st.stage(c, specs, r);
  const mark = c.cv.art.length;
  const placed: Record<string, Placed> = {};
  for (const spec of [...specs].sort((a, b) => a.c[1] - b.c[1])) {
    placed[spec.id] = st.node(c, spec);
    c.cv.obstacles.push(placed[spec.id].box);
  }
  c.cv.art.splice(mark, 0, ...edges.map(([a, b, tone]) => st.edge(c, placed[a], placed[b], tone)));
  for (const [a, b, tone] of edges) {
    const [p, q] = [placed[a].box, placed[b].box];
    c.cv.lines.push(tone === "back" ? [[p.x + p.w / 2, p.y], [q.x + q.w / 2, q.y]] : [center(p), center(q)]);
  }
  return placed;
}

function glyph(st: Style, c: Ctx, g: Glyph, p: Pt, size: number): Rect {
  const box = st.glyph(c, g, p, size);
  c.cv.obstacles.push(box);
  return box;
}

const above = (p: Placed, d: number): Pt => [p.box.x + p.box.w / 2, p.box.y - d];

const SCENES: Record<Exclude<SceneId, "cover">, (st: Style, c: Ctx, r: Rect) => SceneOut> = {
  flow(st, c, r) {
    st.frame(c, r);
    const p = graph(
      st,
      c,
      grow(r, -26),
      [
        ["a", 0.16, 0.5, "done", "extract", "1"],
        ["b", 0.5, 0.2, "run", "clean", "2"],
        ["c", 0.5, 0.8, "run", "validate", "2"],
        ["d", 0.84, 0.5, "idle", "load", "3"],
      ],
      [
        ["a", "b", "go"],
        ["a", "c", "go"],
        ["b", "d", "go"],
        ["c", "d", "go"],
      ],
    );
    return { key: p.b.box, anchors: [p.c.anchor, p.d.anchor, p.a.anchor] };
  },
  manual(st, c, r) {
    const p = graph(
      st,
      c,
      r,
      [
        ["a", 0.13, 0.66, "idle", "doc", "1"],
        ["b", 0.38, 0.4, "idle", "doc", "2"],
        ["c", 0.62, 0.66, "run", "doc", "3"],
        ["d", 0.87, 0.4, "idle", "doc", "4"],
      ],
      [
        ["a", "b", "dashed"],
        ["b", "c", "dashed"],
        ["c", "d", "dashed"],
      ],
      92,
    );
    const s = scaleOf(r);
    const hand = glyph(st, c, "hand", above(p.c, 70 * s), 92 * s);
    glyph(st, c, "clock", at(r, 0.87, 0.1), 86 * s);
    return { key: union([p.c.box, hand]), anchors: [p.c.anchor, p.a.anchor, p.d.anchor] };
  },
  repeat(st, c, r) {
    const p = graph(
      st,
      c,
      r,
      [
        ["a", 0.2, 0.18, "bad", "copy", "1", 0.85],
        ["b", 0.2, 0.52, "bad", "copy", "2", 0.85],
        ["c", 0.2, 0.86, "bad", "copy", "3", 0.85],
        ["d", 0.74, 0.52, "idle", "load", undefined, 1.1],
      ],
      [
        ["a", "d", "dashed"],
        ["b", "d", "dashed"],
        ["c", "d", "dashed"],
      ],
    );
    return { key: p.b.box, anchors: [p.b.anchor, p.d.anchor, p.a.anchor] };
  },
  fix(st, c, r) {
    const p = graph(
      st,
      c,
      r,
      [
        ["a", 0.14, 0.18, "bad", "copy", undefined, 0.7],
        ["b", 0.14, 0.52, "bad", "copy", undefined, 0.7],
        ["c", 0.14, 0.86, "bad", "copy", undefined, 0.7],
        ["d", 0.66, 0.52, "done", "gear", undefined, 1.3],
      ],
      [
        ["a", "d", "go"],
        ["b", "d", "go"],
        ["c", "d", "go"],
      ],
    );
    const s = scaleOf(r);
    const ok = glyph(st, c, "check", [p.d.box.x + p.d.box.w - 10 * s, p.d.box.y + 10 * s], 84 * s);
    return { key: union([p.d.box, ok]), anchors: [p.d.anchor, p.b.anchor, p.a.anchor] };
  },
  retry(st, c, r) {
    const p = graph(
      st,
      c,
      r,
      [
        ["a", 0.15, 0.56, "bad", "extract", "1"],
        ["b", 0.5, 0.56, "run", "extract", "2"],
        ["c", 0.85, 0.56, "done", "extract", "3"],
      ],
      [
        ["a", "b", "go"],
        ["b", "c", "go"],
        ["b", "a", "back"],
      ],
    );
    const s = scaleOf(r);
    glyph(st, c, "cross", above(p.a, 58 * s), 72 * s);
    glyph(st, c, "clock", above(p.b, 58 * s), 72 * s);
    glyph(st, c, "check", above(p.c, 58 * s), 72 * s);
    return { key: p.c.box, anchors: [p.b.anchor, p.c.anchor, p.a.anchor] };
  },
  schedule(st, c, r) {
    const s = scaleOf(r);
    const clock = glyph(st, c, "clock", at(r, 0.5, 0.26), 250 * s);
    const p = graph(
      st,
      c,
      r,
      [
        ["a", 0.1, 0.8, "done", "clock", undefined, 0.6],
        ["b", 0.3, 0.8, "done", "clock", undefined, 0.6],
        ["c", 0.5, 0.8, "run", "clock", undefined, 0.6],
        ["d", 0.7, 0.8, "idle", "clock", undefined, 0.6],
        ["e", 0.9, 0.8, "idle", "clock", undefined, 0.6],
      ],
      [
        ["a", "b", "go"],
        ["b", "c", "go"],
        ["c", "d", "dashed"],
        ["d", "e", "dashed"],
      ],
      104,
      false,
    );
    return { key: clock, anchors: [p.c.anchor, [clock.x + clock.w, clock.y + clock.h / 2], p.a.anchor] };
  },
  checklist(st, c, r) {
    const s = scaleOf(r);
    const labels = c.slide.labels?.length ? c.slide.labels : null;
    const rows = labels ? labels.length : 3;
    const rowH = Math.min(118 * s, (r.h * 0.9) / rows);
    const w = r.w * (labels ? 0.6 : 0.5);
    const panel = { x: r.x, y: r.y + 8, w, h: rows * rowH + 56 * s };
    const inner = st.panel(c, panel, "plain", "");
    c.cv.obstacles.push(panel);
    const anchors: Pt[] = [];
    for (let i = 0; i < rows; i++) {
      const cy = inner.y + rowH * (i + 0.5);
      const g = glyph(st, c, "check", [inner.x + 34 * s, cy], 52 * s);
      const tx = g.x + g.w + 22 * s;
      if (labels) {
        const size = Math.max(28, Math.round(40 * s));
        c.cv.text({ text: labels[i], font: "sansMedium", size, floor: 24, x: tx, y: cy - size * 0.6, maxWidth: inner.x + inner.w - tx - 10, color: st.ink("plain"), role: "node" });
      } else st.bar(c, tx, cy - 9 * s, (inner.w - (tx - inner.x)) * (0.9 - 0.15 * (i % 2)), 18 * s);
      anchors.push([panel.x + panel.w, cy]);
    }
    return { key: panel, anchors };
  },
  code(st, c, r) {
    const code = c.slide.code!;
    const blocks = [
      ...(code.before ? [{ text: code.before, tone: "bad" as const, title: "Antes" }] : []),
      ...(code.after ? [{ text: code.after, tone: "good" as const, title: code.before ? "Depois" : "Código" }] : []),
    ];
    const s = scaleOf(r);
    const gap = 26 * s;
    // room for the term chips under the panels
    const legend = c.slide.terms.length ? c.slide.terms.length * 92 + 16 : 0;
    const head = 58;
    const pad = 22;
    const avail = r.h - legend - gap * (blocks.length - 1);
    const lines = blocks.map((b) => b.text.split("\n"));
    const total = lines.reduce((n, l) => n + l.length, 0);
    const longest = Math.max(...lines.flat().map((l) => l.length), 1);
    // one size for every block: the biggest that fits the width and the height, never under the floor
    const byW = (r.w - 2 * pad - 8) / (longest * 0.6);
    const byH = (avail - blocks.length * (head + 2 * pad)) / (total * 1.32);
    const size = Math.max(CODE_FLOOR, Math.min(30, Math.floor(Math.min(byW, byH))));
    const lh = size * 1.32;
    let y = r.y;
    const panels: Rect[] = [];
    const hits: Pt[] = [];
    blocks.forEach((b, i) => {
      const box = { x: r.x, y, w: r.w, h: head + 2 * pad + lines[i].length * lh };
      const inner = st.panel(c, box, b.tone, b.title);
      panels.push(box);
      lines[i].forEach((line, j) => {
        const ly = inner.y + pad + j * lh;
        const lead = line.match(/^ */)![0].length;
        for (const t of c.slide.terms) {
          const k = line.indexOf(t.term);
          if (k < 0) continue;
          const x0 = inner.x + measure("monoMedium", line.slice(0, k), size);
          const span = { x: x0 - 4, y: ly - 2, w: measure("monoMedium", t.term, size) + 8, h: lh };
          st.mark(c, span);
          // the leader starts on the panel's lower edge, under the marked term, so it crosses no code
          if (b.tone === "good" || !code.after) hits.push([span.x + span.w / 2, box.y + box.h]);
        }
        if (line.trim())
          c.cv.text({
            text: line.trimStart(),
            font: "monoMedium",
            size,
            x: inner.x + measure("monoMedium", " ".repeat(lead), size),
            y: ly,
            lineHeight: 1.32,
            color: st.ink(b.tone),
            role: "code",
          });
      });
      y += box.h + gap;
    });
    c.cv.obstacles.push(...panels);
    const key = panels[panels.length - 1];
    return { key, anchors: c.slide.terms.map((_, i) => hits[i] ?? [key.x + key.w - 30, key.y + key.h]) };
  },
  doc(st, c, r) {
    const s = scaleOf(r);
    const page = { x: r.x, y: r.y + 6, w: r.w * 0.62, h: Math.min(r.h - 12, 700 * s) };
    const inner = st.panel(c, page, "plain", "");
    c.cv.obstacles.push(page);
    const fg = st.ink("plain");
    let y = inner.y + 4;
    const tip = c.tip;
    if (tip) {
      // the address broken after its slashes, so a long one wraps inside the page
      const size = Math.max(18, Math.round(22 * s));
      for (const line of breakUrl(tip.doc_url, inner.w, size)) {
        const u = c.cv.text({ text: line, font: "monoMedium", size, x: inner.x, y, color: fg, role: "url" });
        y = u.box.y + u.box.h;
      }
      y += 22 * s;
    }
    const row = 40 * s;
    const rows = Math.max(4, Math.floor((inner.y + inner.h - y) / row));
    const hot = Math.min(rows - 2, Math.max(2, Math.floor(rows / 2)));
    let section: Rect = { x: inner.x, y, w: inner.w, h: row * 2 };
    for (let i = 0; i < rows; i++) {
      const ry = y + i * row;
      if (i === hot) {
        section = { x: inner.x - 10 * s, y: ry - 10 * s, w: inner.w + 20 * s, h: row * 2 };
        st.mark(c, section);
      }
      const head = i === 0 || i === hot;
      if (i === hot && tip?.doc_section) {
        const size = Math.max(26, Math.round(30 * s));
        c.cv.text({ text: tip.doc_section, font: "sans", size, floor: 22, x: inner.x, y: ry - 2 * s, maxWidth: inner.w, color: fg, role: "section" });
      } else st.bar(c, inner.x, ry + (head ? 2 : 8) * s, inner.w * (head ? 0.55 : 0.98 - ((i * 37) % 30) / 100), (head ? 22 : 12) * s);
    }
    return { key: section, anchors: [[section.x + section.w, section.y + section.h / 2], [page.x + page.w, page.y + 50 * s], [page.x + page.w, page.y + page.h - 50 * s]] };
  },
  question(st, c, r) {
    const bubble = { x: r.x + r.w * 0.16, y: r.y + 10, w: r.w * 0.68, h: r.h * 0.56 };
    st.bubble(c, bubble);
    c.cv.obstacles.push(bubble);
    const p = graph(
      st,
      c,
      r,
      [
        ["a", 0.3, 0.86, "idle", "load", undefined, 0.7],
        ["b", 0.5, 0.86, "run", "load", undefined, 0.7],
        ["c", 0.7, 0.86, "idle", "load", undefined, 0.7],
      ],
      [],
      104,
      false,
    );
    return { key: bubble, anchors: [[bubble.x + bubble.w, bubble.y + bubble.h * 0.7], p.c.anchor, p.a.anchor] };
  },
};

/** A URL in lines no wider than `width`, broken after "/" (or anywhere, for a segment longer than a line). */
export function breakUrl(url: string, width: number, size: number): string[] {
  const parts = url.match(/[^/]*\/+|[^/]+$/g)!;
  const lines: string[] = [];
  let line = "";
  for (let p of parts) {
    while (measure("monoMedium", line + p, size) > width) {
      if (line) {
        lines.push(line);
        line = "";
        continue;
      }
      const n = Math.max(1, Math.floor(width / (size * 0.6)));
      lines.push(p.slice(0, n));
      p = p.slice(n);
    }
    line += p;
  }
  if (line) lines.push(line);
  return lines;
}

/** The smallest code size the drawing uses (image_checks' text_fits floor for code). */
export const CODE_FLOOR = 20;

export function drawScene(st: Style, c: Ctx, id: SceneId, r: Rect): SceneOut {
  return id === "cover" ? st.cover(c, r) : SCENES[id](st, c, r);
}

/** True when the polyline passes through the rectangle (sampled every 6 px). */
export function crosses(line: Pt[], r: Rect): boolean {
  for (let i = 0; i < line.length - 1; i++) {
    const [x1, y1] = line[i];
    const [x2, y2] = line[i + 1];
    const n = Math.max(1, Math.ceil(Math.hypot(x2 - x1, y2 - y1) / 6));
    for (let k = 0; k <= n; k++) {
      const x = x1 + ((x2 - x1) * k) / n;
      const y = y1 + ((y2 - y1) * k) / n;
      if (x > r.x && x < r.x + r.w && y > r.y && y < r.y + r.h) return true;
    }
  }
  return false;
}

const inRect = ([x, y]: Pt, r: Rect) => x >= r.x && x <= r.x + r.w && y >= r.y && y <= r.y + r.h;

/**
 * Where a box of `size` goes near `anchor`: the first of a few spots around it, then the closest free spot on a
 * grid, inside `area`, clear of everything in `avoid`, off the scene's lines and with a leader that crosses no
 * object or text (the object the anchor is on excepted). The rules relax one by one when nothing fits; null when
 * even the boxes alone do not fit.
 */
export function placeNear(size: { w: number; h: number }, anchor: Pt, area: Rect, avoid: Rect[], lines: Pt[][] = [], turn = 0): Rect | null {
  const { w, h } = size;
  const [ax, ay] = anchor;
  const sides: Pt[] = [
    [ax + 56, ay + 30],
    [ax + 56, ay - h - 30],
    [ax - 56 - w, ay + 30],
    [ax - 56 - w, ay - h - 30],
    [ax - w / 2, ay + 64],
    [ax - w / 2, ay - h - 64],
  ];
  // the seed picks which side is tried first
  const near = [...sides.slice(turn % sides.length), ...sides.slice(0, turn % sides.length)];
  const grid: Pt[] = [];
  for (let y = area.y; y + h <= area.y + area.h; y += 16) for (let x = area.x; x + w <= area.x + area.w; x += 16) grid.push([x, y]);
  const d = ([x, y]: Pt) => Math.hypot(x + w / 2 - ax, y + h / 2 - ay);
  grid.sort((a, b) => d(a) - d(b));
  const others = avoid.filter((r) => !inRect(anchor, r));
  const free = (box: Rect) => inside(box, area) && !avoid.some((a) => intersects(grow(box, 10), a));
  const offLines = (box: Rect) => !lines.some((l) => crosses(l, grow(box, 6)));
  const clearLeader = (box: Rect) => !others.some((r) => crosses(leader(anchor, box), r));
  const spots = [...near, ...grid].map(([x, y]) => ({ x, y, w, h }));
  for (const rules of [[free, offLines, clearLeader], [free, clearLeader], [free]])
    for (const box of spots) if (rules.every((ok) => ok(box))) return box;
  return null;
}

/** Everything a new text box must keep away from. */
export const avoidOf = (cv: Canvas): Rect[] => [...cv.obstacles, ...(cv.key ? [cv.key] : []), ...cv.texts.map((t) => t.box)];

/**
 * The term chips of the slide, each near its anchor, their leaders under every chip. Returns how many found no free
 * spot (those are put at the area's bottom, where they collide: the slide is drawn again with room reserved).
 */
export function placeTerms(st: Style, c: Ctx, terms: Term[], anchors: Pt[], area: Rect): number {
  const mark = c.cv.art.length;
  const leaders: string[] = [];
  let lost = 0;
  terms.forEach((t, i) => {
    // a scene gives at least one anchor; terms beyond its anchors go to the first one
    const anchor = anchors[i] ?? anchors[0];
    // a wide chip first; a narrower one (its explanation on two lines) when the wide one finds no room
    let spot: Rect | null = null;
    let size = st.termSize(t, 460);
    for (const width of [460, 340, 260]) {
      size = st.termSize(t, width);
      spot = placeNear(size, anchor, area, avoidOf(c.cv), c.cv.lines, c.seed + i);
      if (spot) break;
    }
    if (!spot) lost++;
    const box = spot ?? { x: area.x, y: area.y + area.h - size.h, ...size };
    leaders.push(st.term(c, t, box, anchor));
    c.cv.lines.push(leader(anchor, box));
  });
  c.cv.art.splice(mark, 0, ...leaders);
  return lost;
}

/** Text that wraps within a width: how many lines and how tall, for sizing a chip before drawing it. */
export function block(font: Parameters<typeof fit>[0], text: string, size: number, floor: number, maxWidth: number, maxLines: number, lh: number) {
  const r = fit(font, text, size, floor, maxWidth, maxLines);
  return { size: r.size, lines: r.lines, w: Math.max(...r.lines.map((l) => measure(font, l, r.size))), h: r.lines.length * r.size * lh };
}
