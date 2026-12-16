/** Rows of the posts tables (supabase/migrations/20261216140000_posts.sql). */

export type RuleResult = { id: string; label: string; passed: boolean };
export type Stat = { label: string; share: number };

export type Post = {
  id: number;
  perfil_id: string;
  created_on: string;
  topic_key: string;
  topic_label: string;
  reasons: string[];
  stats: Stat[];
  title: string;
  subtitle: string;
  body: string;
  rule_results: RuleResult[];
  status: "draft" | "rejected";
  image_path: string | null;
  image_source: "ai" | "code" | null;
  image_model: string;
  image_error: string;
  image_width: number | null;
  image_height: number | null;
  image_claimed_at: string | null;
};

export type ImageModel = { id: string; provider: "vercel_ai_gateway"; price_usd: number; request_params: Record<string, unknown> };

export type ImageSettings = {
  source: "ai" | "code";
  model_id: string;
  width: number;
  height: number;
  price_cap_usd: number;
  prompt_template: string;
  code_style: "shapes" | "chart";
};

/** An image as bytes with its type, the way the composer takes a background. */
export type Picture = { bytes: Uint8Array; mediaType: string };
