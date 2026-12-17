/**
 * Background illustration from an image model through the Vercel AI Gateway (OpenAI-compatible
 * /v1/images/generations). Only the prompt built from the topic goes out: never a field of the profile.
 */
import type { ImageModel, Picture } from "./types";

export const GATEWAY_URL = "https://ai-gateway.vercel.sh/v1";

/** The prompt for the model: the template with the topic in it. The topic is cut to letters, digits and a few signs. */
export function imagePrompt(template: string, topic: string): string {
  const clean = topic.replace(/[^\p{L}\p{N} .+#/-]/gu, " ").replace(/\s+/g, " ").trim().slice(0, 60);
  return template.replaceAll("{topic}", clean || "software");
}

/** PNG, JPEG or WebP by their first bytes; null for anything else. */
export function sniff(bytes: Uint8Array): string | null {
  const b = (i: number) => bytes[i];
  if (b(0) === 0x89 && b(1) === 0x50 && b(2) === 0x4e && b(3) === 0x47) return "image/png";
  if (b(0) === 0xff && b(1) === 0xd8) return "image/jpeg";
  if (b(0) === 0x52 && b(1) === 0x49 && b(2) === 0x46 && b(3) === 0x46 && b(8) === 0x57 && b(9) === 0x45) return "image/webp";
  return null;
}

export type Generation = Picture & { generationId: string | null; raw: Record<string, unknown> };

/** Calls the gateway once. Throws with a short reason on any failure (the caller falls back to the code background). */
export async function generateBackground(
  model: ImageModel,
  prompt: string,
  token: string,
  fetcher: typeof fetch = fetch,
  timeoutMs = 60_000,
): Promise<Generation> {
  const res = await fetcher(`${GATEWAY_URL}/images/generations`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
    body: JSON.stringify({ ...model.request_params, model: model.id, prompt, n: 1, response_format: "b64_json" }),
    signal: AbortSignal.timeout(timeoutMs),
  });
  if (!res.ok) throw new Error(`gateway ${res.status}: ${(await res.text()).slice(0, 200)}`);
  const json = (await res.json()) as { id?: string; data?: { b64_json?: string; url?: string }[] } & Record<string, unknown>;
  const first = json.data?.[0];
  let bytes: Uint8Array;
  if (first?.b64_json) bytes = Uint8Array.from(Buffer.from(first.b64_json, "base64"));
  else if (first?.url) {
    const img = await fetcher(first.url, { signal: AbortSignal.timeout(timeoutMs) });
    if (!img.ok) throw new Error(`image download ${img.status}`);
    bytes = new Uint8Array(await img.arrayBuffer());
  } else throw new Error("gateway answered without an image");
  const mediaType = sniff(bytes);
  if (!mediaType) throw new Error("gateway image in an unknown format");
  const raw = Object.fromEntries(Object.entries(json).filter(([k]) => k !== "data"));
  return { bytes, mediaType, generationId: res.headers.get("x-generation-id") ?? json.id ?? null, raw };
}
