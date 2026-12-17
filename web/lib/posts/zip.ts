/** "Baixar imagens" of a carousel: the slides fetched from the CDN and put in one ZIP (stored, PNGs do not shrink). */
import { zipSync } from "fflate";

export async function slidesZip(urls: string[], fetcher: typeof fetch = fetch): Promise<Uint8Array> {
  const files: Record<string, Uint8Array> = {};
  await Promise.all(
    urls.map(async (url, i) => {
      const res = await fetcher(url);
      if (!res.ok) throw new Error(`slide ${i + 1}: ${res.status}`);
      files[`slide-${String(i + 1).padStart(2, "0")}.png`] = new Uint8Array(await res.arrayBuffer());
    }),
  );
  return zipSync(files, { level: 0 });
}
