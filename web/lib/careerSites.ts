/** Career-site helpers: duplicate detection and a cheap "does this look like a jobs page?" check. */

export type KnownSite = { empresa: string; url: string; sistema: string };

function plain(text: string): string {
  return text.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
}

/** Host + path without protocol, "www.", query, hash or trailing slash. */
export function normalizeUrl(url: string): string {
  try {
    const u = new URL(url);
    return (u.host.replace(/^www\./, "") + u.pathname).replace(/\/+$/, "").toLowerCase();
  } catch {
    return url.trim().toLowerCase();
  }
}

/** Same page, or same company name, already in the list. */
export function findDuplicate(sites: KnownSite[], company: string, url: string): KnownSite | null {
  const key = normalizeUrl(url);
  const name = plain(company);
  return sites.find((s) => normalizeUrl(s.url) === key) ?? sites.find((s) => name && plain(s.empresa) === name) ?? null;
}

const JOB_SIGNS = /\b(vagas?|jobs?|careers?|carreiras?|oportunidades?|trabalhe conosco|join us|open positions?|candidat|apply|recrutamento)\b/i;

/** True when the page text mentions jobs. Pages built only by JavaScript may fail this even if valid. */
export function looksLikeJobsPage(html: string): boolean {
  const text = html.replace(/<script[\s\S]*?<\/script>|<style[\s\S]*?<\/style>/gi, " ").replace(/<[^>]+>/g, " ");
  return JOB_SIGNS.test(text);
}

/**
 * Blocks server-side requests to internal addresses (SSRF): localhost, private ranges, link-local (cloud
 * metadata), and non-http(s) schemes. Only literal hosts are checked; ALLOW_PRIVATE_URLS=1 turns it off for
 * local tests.
 */
export function isPublicUrl(url: string, allowPrivate = process.env.ALLOW_PRIVATE_URLS === "1"): boolean {
  let u: URL;
  try {
    u = new URL(url);
  } catch {
    return false;
  }
  if (u.protocol !== "http:" && u.protocol !== "https:") return false;
  if (allowPrivate) return true;
  const host = u.hostname.toLowerCase().replace(/^\[|\]$/g, "");
  if (host === "localhost" || host.endsWith(".localhost") || host.endsWith(".internal") || host.endsWith(".local")) return false;
  if (/^(127\.|10\.|0\.|169\.254\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)/.test(host)) return false;
  if (host === "::1" || host.startsWith("fc") || host.startsWith("fd") || host.startsWith("fe80")) return false;
  // decimal, hex and octal IP forms (2130706433, 0x7f000001) need no check of their own: the URL parser already
  // turns them into dotted IPv4, which the private ranges above block
  return true;
}

export type PageCheck = { ok: true; looksLikeJobs: boolean } | { ok: false; reason: string };

/** Opens the page from the server with a short timeout. */
export async function checkPage(url: string, f: typeof fetch = fetch): Promise<PageCheck> {
  if (!isPublicUrl(url)) return { ok: false, reason: "esse endereço não é permitido" };
  try {
    const r = await f(url, {
      redirect: "follow",
      signal: AbortSignal.timeout(8000),
      headers: { "User-Agent": "Mozilla/5.0 (compatible; RevengeHiring/1.0)" },
    });
    if (!r.ok) return { ok: false, reason: `a página respondeu com erro ${r.status}` };
    return { ok: true, looksLikeJobs: looksLikeJobsPage(await r.text()) };
  } catch {
    return { ok: false, reason: "a página não abriu (endereço errado ou fora do ar)" };
  }
}
