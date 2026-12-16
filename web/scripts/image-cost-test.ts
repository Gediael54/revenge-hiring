/**
 * Cost and latency test of the image models for the LinkedIn posts (docs/research/image-cost-test.md).
 *
 *   cd web && ENV_FILE=.env.local npm run image-cost-test
 *
 * For 5 fixed topics and each candidate model: one background through the Vercel AI Gateway, then the final post
 * image (our title box on top). Saves everything under web/.image-cost-test/ (gitignored) with results.json.
 * CODE_ONLY=1 makes only the code-drawn images (no gateway call, no cost).
 * Auth: AI_GATEWAY_API_KEY or VERCEL_OIDC_TOKEN (from the environment or ENV_FILE; `vercel env pull` refreshes it).
 * Safety: at most 15 images; stops before a model whose list price is over US$ 0.10 and after any image whose
 * reported cost is over US$ 0.10.
 */
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { codeBackground } from "../lib/posts/background";
import { composePostImage } from "../lib/posts/compose";
import { GATEWAY_URL, generateBackground, imagePrompt } from "../lib/posts/gateway";
import type { ImageModel } from "../lib/posts/types";

const MAX_IMAGES = 15;
const MAX_COST = 0.1;
const OUT = join(process.cwd(), ".image-cost-test");

// the default prompt_template of image_settings (supabase/migrations/20261216140000_posts.sql)
const TEMPLATE =
  "Flat editorial illustration about {topic} in software and data work: abstract shapes, servers, flows and " +
  "charts as metaphors. Deep green, teal, warm yellow and cream palette. Calm, clean, lots of empty space in the " +
  "top half. Absolutely no text, no letters, no numbers, no logos, no watermarks, no people's faces.";

const TOPICS = [
  { key: "pipelines de dados", title: "O pipeline que ninguém via", subtitle: "Pedido em 42% das vagas recentes" },
  { key: "migração de banco de dados", title: "Migração sem dor: 3 lições", subtitle: "Pedido em 18% das vagas recentes" },
  { key: "integração de dados", title: "Integração de dados: o que aprendi", subtitle: "Pedido em 27% das vagas recentes" },
  { key: "API, fila, worker e banco", title: "Fila antes de escalar", subtitle: "Pedido em 33% das vagas recentes" },
  { key: "RAG com modelos de linguagem", title: "RAG na prática: começo simples", subtitle: "Pedido em 21% das vagas recentes" },
];

// the rows of image_models; no FLUX (bfl/) or Grok (spacexai/): their terms forbid removing the AI markings
const CANDIDATES: ImageModel[] = [
  { id: "bytedance/seedream-5.5", provider: "vercel_ai_gateway", price_usd: 0.02, request_params: { size: "1440x1800", watermark: false } },
  { id: "recraft/recraft-v4.1-flash-v2", provider: "vercel_ai_gateway", price_usd: 0.007, request_params: { size: "1024x1280" } },
  { id: "meta/muse-image-1.0", provider: "vercel_ai_gateway", price_usd: 0.01, request_params: { size: "1024x1280" } },
];

type Row = {
  model: string; topic: string; ok: boolean; latencyMs: number; listPrice: number | null; cost: number | null;
  costSource: string; generationId: string | null; error: string; background: string; final: string;
  headers: Record<string, string>; raw: Record<string, unknown>;
};

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

/** The list price of one image from the gateway's public model list (flat price or the first pixel tier). */
async function listPrices(): Promise<Record<string, number | null>> {
  const res = await fetch(`${GATEWAY_URL}/models`);
  const json = (await res.json()) as { data: { id: string; pricing?: { image?: string; image_dimension_quality_pricing?: { cost: string; max_pixels?: number }[] } }[] };
  const out: Record<string, number | null> = {};
  for (const m of json.data) {
    const tiers = m.pricing?.image_dimension_quality_pricing?.filter((t) => t.max_pixels);
    const tier = tiers?.length ? tiers[0].cost : undefined;
    const price = tier ?? m.pricing?.image;
    out[m.id] = price ? Number(price) : null;
  }
  return out;
}

/** Real cost as recorded by the gateway (GET /v1/generation), retried while the usage is being ingested. */
async function lookupCost(id: string, token: string): Promise<{ cost: number | null; body: unknown }> {
  for (let attempt = 0; attempt < 8; attempt++) {
    const res = await fetch(`${GATEWAY_URL}/generation?id=${encodeURIComponent(id)}`, { headers: { Authorization: `Bearer ${token}` } });
    if (res.ok) {
      const body = (await res.json()) as { data?: { total_cost?: number } } & { total_cost?: number };
      const cost = body.data?.total_cost ?? body.total_cost;
      return { cost: typeof cost === "number" ? cost : null, body };
    }
    if (res.status !== 404) return { cost: null, body: { status: res.status, text: (await res.text()).slice(0, 200) } };
    await sleep(2500);
  }
  return { cost: null, body: "not found after retries" };
}

async function main() {
  if (process.env.ENV_FILE) process.loadEnvFile(process.env.ENV_FILE);
  const token = process.env.AI_GATEWAY_API_KEY || process.env.VERCEL_OIDC_TOKEN;
  if (!token) throw new Error("no AI_GATEWAY_API_KEY or VERCEL_OIDC_TOKEN");
  mkdirSync(OUT, { recursive: true });
  const prices = await listPrices();
  const rows: Row[] = [];
  let made = 0;

  // the code background too, for comparison (no cost)
  for (const [i, t] of TOPICS.entries()) {
    const svg = codeBackground(i % 2 ? "chart" : "shapes", { topic_key: t.key, topic_label: "Airflow", stats: [
      { label: "Python", share: 0.62 }, { label: "SQL", share: 0.55 }, { label: "Airflow", share: 0.42 }, { label: "dbt", share: 0.2 },
    ] }, 1080, 1350);
    const png = await composePostImage({ bytes: new TextEncoder().encode(svg), mediaType: "image/svg+xml" },
      { title: t.title, subtitle: t.subtitle, topic: t.key }, 1080, 1350);
    writeFileSync(join(OUT, `code-${i + 1}.png`), png);
  }

  for (const model of process.env.CODE_ONLY ? [] : CANDIDATES) {
    const listPrice = prices[model.id] ?? null;
    if (listPrice !== null && listPrice > MAX_COST) {
      console.log(`skip ${model.id}: list price ${listPrice}`);
      continue;
    }
    for (const [i, t] of TOPICS.entries()) {
      if (made >= MAX_IMAGES) break;
      made++;
      const name = `${model.id.replace("/", "_")}-${i + 1}`;
      let headers: Record<string, string> = {};
      const recording: typeof fetch = async (input, init) => {
        const res = await fetch(input, init);
        if (String(input).endsWith("/images/generations")) headers = Object.fromEntries(res.headers.entries());
        return res;
      };
      const started = Date.now();
      const row: Row = { model: model.id, topic: t.key, ok: false, latencyMs: 0, listPrice, cost: null, costSource: "",
        generationId: null, error: "", background: "", final: "", headers: {}, raw: {} };
      try {
        const g = await generateBackground(model, imagePrompt(TEMPLATE, t.key), token, recording, 120_000);
        row.latencyMs = Date.now() - started;
        row.ok = true;
        row.generationId = g.generationId;
        row.raw = g.raw;
        const ext = g.mediaType.split("/")[1];
        row.background = `${name}-background.${ext}`;
        writeFileSync(join(OUT, row.background), g.bytes);
        const png = await composePostImage(g, { title: t.title, subtitle: t.subtitle, topic: t.key }, 1080, 1350);
        row.final = `${name}-final.png`;
        writeFileSync(join(OUT, row.final), png);
      } catch (e) {
        row.latencyMs = Date.now() - started;
        row.error = e instanceof Error ? e.message : String(e);
      }
      row.headers = Object.fromEntries(Object.entries(headers).filter(([k]) => /generation|cost|request-id|ai-gateway|x-vercel-id/i.test(k)));
      const id = row.generationId ?? headers["x-generation-id"] ?? null;
      if (row.ok && id) {
        const { cost, body } = await lookupCost(id, token);
        row.cost = cost;
        row.costSource = cost === null ? `lookup failed: ${JSON.stringify(body).slice(0, 200)}` : "GET /v1/generation";
      } else if (row.ok) row.costSource = "no generation id in the response";
      rows.push(row);
      console.log(`${model.id} | ${t.key} | ${row.ok ? "ok" : "FAIL " + row.error} | ${row.latencyMs} ms | cost ${row.cost} (${row.costSource})`);
      writeFileSync(join(OUT, "results.json"), JSON.stringify(rows, null, 2));
      if (/^gateway (401|402|403)\b/.test(row.error)) {
        console.log("stop: the gateway refused the account or the token (see the error above); nothing else is tried");
        return;
      }
      if (row.cost !== null && row.cost > MAX_COST) {
        console.log(`stop: ${model.id} cost ${row.cost} > ${MAX_COST}`);
        return;
      }
    }
  }
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
