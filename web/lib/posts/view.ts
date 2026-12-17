/** Helpers for the "Publicações do LinkedIn" screens. */
import { BUCKET } from "./image";

/** The public URL of an image in the post-images bucket (served by the Supabase CDN). */
export function imageUrl(path: string, base = process.env.NEXT_PUBLIC_SUPABASE_URL ?? ""): string {
  return `${base.replace(/\/$/, "")}/storage/v1/object/public/${BUCKET}/${path.split("/").map(encodeURIComponent).join("/")}`;
}

/** The first line with text: the hook shown in the list. */
export function firstLine(body: string): string {
  return body.split("\n").find((l) => l.trim())?.trim() ?? "";
}

// in its own module so client components can use it without pulling in the image code (next/og)
export { postDate } from "./day";

/** A safe file name for the downloads: "publicacao-2026-12-16-airflow.png" (or .pdf, .zip). */
export function downloadName(createdOn: string, topic: string, ext = "png"): string {
  const slug = topic
    .normalize("NFKD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");
  return `publicacao-${createdOn.slice(0, 10)}${slug ? `-${slug}` : ""}.${ext}`;
}

/** Where the Vercel Function gets its AI Gateway credential: the per-request OIDC header, then the env vars. */
export function gatewayToken(oidcHeader: string | null, env: Record<string, string | undefined> = process.env): string | undefined {
  return oidcHeader || env.AI_GATEWAY_API_KEY || env.VERCEL_OIDC_TOKEN || undefined;
}

/** The note under the list about drafts that failed the best-practice rules and are not shown. */
export function rejectedNote(n: number): string {
  return n === 1
    ? "1 rascunho não passou nas regras de boas práticas e ficou de fora."
    : `${n} rascunhos não passaram nas regras de boas práticas e ficaram de fora.`;
}

/** The note under the list about drafts the person discarded. */
export function discardedNote(n: number): string {
  return n === 1 ? "1 rascunho descartado por você." : `${n} rascunhos descartados por você.`;
}

/** "carrossel · 6": the chip of a carousel post in the list. */
export function carouselChip(slides: number): string {
  return `carrossel · ${slides}`;
}
