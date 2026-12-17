/**
 * The image re-check (docs/carousel-engine.md, "Image re-check"): every slide is checked after it is drawn, from
 * the layout the renderer returned (exact geometry) and its pixels; the set is checked as a whole. Limits are rows of
 * image_checks (supabase/migrations/20261216200000_image_checks.sql); DEFAULT_CHECKS holds the same rows as the
 * fallback when the table cannot be read.
 */
import { grow, inside, intersects, type Rect } from "./kit";
import { pngSize } from "./png";
import type { Layout, Rendered } from "./render";
import { KIND_SCENES, type Script, type ScriptSlide } from "./script";
import { SAFE, type Role, type TextItem } from "./canvas";

export const CHECK_KINDS = ["size", "text_fits", "no_overlap", "legibility", "accents", "palette", "consistency"] as const;
export type CheckKind = (typeof CHECK_KINDS)[number];
export type ImageCheck = { id: string; kind: CheckKind; params: Record<string, unknown>; label: string; position?: number; active?: boolean };
export type CheckResult = { id: string; label: string; passed: boolean; slide: number | null; detail: string };

export const DEFAULT_CHECKS: ImageCheck[] = [
  { id: "size", position: 10, kind: "size", params: { width: 1080, height: 1350, pdf_max_bytes: 100 * 1024 * 1024 }, label: "Tamanho 1080 x 1350 e PDF dentro do limite" },
  {
    id: "text_fits",
    position: 20,
    kind: "text_fits",
    params: { safe_margin: SAFE, floors: { title: 48, caption: 40, chip: 22, note: 22, node: 22, code: 20, url: 18, section: 22 } },
    label: "Texto dentro da margem e da caixa",
  },
  { id: "no_overlap", position: 30, kind: "no_overlap", params: {}, label: "Nada escrito por cima de nada" },
  { id: "legibility", position: 40, kind: "legibility", params: { body: 4.5, large: 3, large_px: 24, max_fail_share: 0.05 }, label: "Contraste do texto com o fundo" },
  { id: "accents", position: 50, kind: "accents", params: {}, label: "Texto igual ao roteiro, com acentos" },
  { id: "palette", position: 60, kind: "palette", params: { min_share: 0.55, tolerance: 60 }, label: "Cena da IA na paleta do estilo" },
  { id: "consistency", position: 70, kind: "consistency", params: {}, label: "Mesmo estilo em todos os quadros" },
];

/** The rows of the table, active only and in order; anything unreadable gives the defaults. */
export function checksOf(rows: unknown): ImageCheck[] {
  if (!Array.isArray(rows) || !rows.length) return DEFAULT_CHECKS;
  return (rows as ImageCheck[])
    .filter((r) => r.active !== false && (CHECK_KINDS as readonly string[]).includes(r.kind))
    .sort((a, b) => (a.position ?? 0) - (b.position ?? 0));
}

const num = (p: Record<string, unknown>, k: string, d: number) => (typeof p[k] === "number" ? (p[k] as number) : d);

// ---------------------------------------------------------------- legibility

const lin = (v: number) => {
  const c = v / 255;
  return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
};
const lum = (r: number, g: number, b: number) => 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b);
export const hexLum = (hex: string) => lum(parseInt(hex.slice(1, 3), 16), parseInt(hex.slice(3, 5), 16), parseInt(hex.slice(5, 7), 16));
/** WCAG contrast ratio of two relative luminances. */
export const ratio = (a: number, b: number) => (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);

/** The share of a text's glyph pixels whose background is below the contrast it needs. */
export function failShare(t: TextItem, under: Uint8Array, mask: Uint8Array, width: number, height: number, need: number): number {
  const fg = hexLum(t.color);
  let n = 0;
  let bad = 0;
  const x0 = Math.max(0, Math.floor(t.box.x));
  const y0 = Math.max(0, Math.floor(t.box.y));
  const x1 = Math.min(width, Math.ceil(t.box.x + t.box.w));
  const y1 = Math.min(height, Math.ceil(t.box.y + t.box.h));
  for (let y = y0; y < y1; y++)
    for (let x = x0; x < x1; x++) {
      const i = (y * width + x) * 4;
      if (mask[i + 3] < 128) continue;
      n++;
      if (ratio(fg, lum(under[i], under[i + 1], under[i + 2])) < need) bad++;
    }
  return n ? bad / n : 0;
}

// ---------------------------------------------------------------- what the script says must be drawn

const multiset = (xs: string[]) => [...xs].sort().join("\u0000");

/** Each role's strings as drawn on the slide must be the script's strings, exactly. */
export function accentProblems(layout: Layout, slide: ScriptSlide, script: Script): string[] {
  const out: string[] = [];
  const by = (role: Role) => layout.texts.filter((t) => t.role === role);
  for (const t of layout.texts) {
    if (t.missing.length) out.push(`sem glifo para "${t.missing.join("")}"`);
    if (t.lines.join(" ") !== t.text.replace(/\s+/g, " ").trim()) out.push(`"${t.text}" quebrado com perda`);
  }
  const caption = [...by("title"), ...by("caption")].map((t) => t.text);
  if (caption.length !== 1 || caption[0] !== slide.caption) out.push("legenda diferente do roteiro");
  if (multiset(by("chip").map((t) => t.text)) !== multiset(slide.terms.map((t) => t.term))) out.push("termos diferentes do roteiro");
  if (multiset(by("note").map((t) => t.text)) !== multiset(slide.terms.map((t) => t.label))) out.push("explicações diferentes do roteiro");
  const labels = new Set(slide.labels ?? []);
  if (by("node").some((t) => !labels.has(t.text))) out.push("nome de objeto fora do roteiro");
  if (layout.source === "code" && slide.scene_id === "code") {
    const want = [slide.code?.before, slide.code?.after].flatMap((b) => (b ?? "").split("\n")).map((l) => l.trim()).filter(Boolean);
    if (by("code").map((t) => t.text).join("\n") !== want.join("\n")) out.push("código diferente do roteiro");
  }
  const url = by("url").map((t) => t.text).join("");
  if (url && url !== script.tip?.doc_url) out.push("endereço da documentação diferente");
  if (by("section").some((t) => t.text !== script.tip?.doc_section)) out.push("seção da documentação diferente");
  return out;
}

// ---------------------------------------------------------------- one slide

/** Roles that are part of a scene object (inside or on it by design), not laid over it. */
const OF_OBJECT: Role[] = ["node", "badge", "code", "url", "section", "heading"];

function overlapProblems(layout: Layout): string[] {
  const out: string[] = [];
  const shrink = (r: Rect) => grow(r, -1);
  layout.texts.forEach((a, i) => {
    if (!OF_OBJECT.includes(a.role) && intersects(shrink(a.box), layout.key)) out.push(`"${a.text}" sobre o elemento principal`);
    layout.texts.slice(i + 1).forEach((b) => {
      if (intersects(shrink(a.box), shrink(b.box))) out.push(`"${a.text}" sobre "${b.text}"`);
    });
  });
  return out;
}

function fitProblems(layout: Layout, p: Record<string, unknown>): string[] {
  const m = num(p, "safe_margin", SAFE);
  const safe = { x: m, y: m, w: layout.width - 2 * m, h: layout.height - 2 * m };
  const floors = (p.floors ?? {}) as Record<string, number>;
  const out: string[] = [];
  for (const t of layout.texts) {
    if (!inside(t.box, safe)) out.push(`"${t.text}" fora da margem`);
    if (t.widths.some((w) => w > t.maxWidth + 0.5) || t.lines.length > t.maxLines) out.push(`"${t.text}" não cabe na caixa`);
    if (t.size < Math.max(t.floor, floors[t.role] ?? 0)) out.push(`"${t.text}" menor que ${floors[t.role] ?? t.floor} px`);
  }
  return out;
}

function legibilityProblems(r: Rendered, p: Record<string, unknown>): string[] {
  const { width, height } = r.layout;
  const largePx = num(p, "large_px", 24);
  const maxFail = num(p, "max_fail_share", 0.05);
  return r.layout.texts.flatMap((t) => {
    const need = t.size >= largePx ? num(p, "large", 3) : num(p, "body", 4.5);
    const share = failShare(t, r.under, r.mask, width, height, need);
    return share > maxFail ? [`"${t.text}" com pouco contraste (${Math.round(share * 100)}% abaixo de ${need}:1)`] : [];
  });
}

/** Every per-slide check on one drawn slide. */
export function checkSlide(rules: ImageCheck[], r: Rendered, script: Script): CheckResult[] {
  const slide = script.slides[r.layout.index];
  return rules
    .filter((rule) => rule.kind !== "consistency")
    .map((rule) => {
      const p = rule.params;
      let problems: string[];
      if (rule.kind === "size") {
        const s = pngSize(r.png);
        const w = num(p, "width", 1080);
        const h = num(p, "height", 1350);
        problems = s && s.width === w && s.height === h && r.layout.width === w && r.layout.height === h ? [] : [`imagem fora de ${w} x ${h}`];
      } else if (rule.kind === "text_fits") problems = fitProblems(r.layout, p);
      else if (rule.kind === "no_overlap") problems = overlapProblems(r.layout);
      else if (rule.kind === "legibility") problems = legibilityProblems(r, p);
      else if (rule.kind === "accents") problems = accentProblems(r.layout, slide, script);
      else problems = r.layout.source === "ai" && (r.layout.paletteShare ?? 0) < num(p, "min_share", 0.55) ? ["cena da IA fora da paleta"] : [];
      return { id: rule.id, label: rule.label, passed: !problems.length, slide: r.layout.index + 1, detail: problems.slice(0, 3).join("; ") };
    });
}

// ---------------------------------------------------------------- the set

export type SlideSummary = Pick<Layout, "style" | "paletteVersion" | "sceneId" | "kind">;

/** Same style and palette everywhere, one image per script slide, each the scene its kind allows; the PDF fits. */
export function checkSet(rules: ImageCheck[], slides: SlideSummary[], script: Script, pdf: { pages: number; bytes: number }): CheckResult[] {
  return rules
    .filter((rule) => rule.kind === "consistency" || rule.kind === "size")
    .map((rule) => {
      const problems: string[] = [];
      if (rule.kind === "size") {
        if (pdf.pages !== script.slides.length) problems.push("PDF com páginas a mais ou a menos");
        if (pdf.bytes > num(rule.params, "pdf_max_bytes", 100 * 1024 * 1024)) problems.push("PDF grande demais");
      } else {
        if (new Set(slides.map((s) => `${s.style}/${s.paletteVersion}`)).size > 1) problems.push("quadros de estilos diferentes");
        if (slides.length !== script.slides.length) problems.push("número de quadros diferente do roteiro");
        slides.forEach((s, i) => {
          const want = script.slides[i];
          if (!want || s.sceneId !== want.scene_id || !KIND_SCENES[want.kind].includes(s.sceneId)) problems.push(`quadro ${i + 1} com a cena errada`);
        });
      }
      return { id: `${rule.id}_set`, label: rule.label, passed: !problems.length, slide: null, detail: problems.join("; ") };
    });
}
