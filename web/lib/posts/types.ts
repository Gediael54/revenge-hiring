/** Rows of the posts tables (supabase/migrations/20261216140000_posts.sql). */

export type RuleResult = { id: string; label: string; passed: boolean };
export type Stat = { label: string; share: number };

/** The story beats of a carousel, in the order the script tells them (src/vagas/content/carousel.py, KINDS). */
export type SlideKind = "cover" | "problem" | "turn" | "how" | "lesson" | "question";
export type Slide = { kind: SlideKind; caption: string; scene: string };
/** posts.carousel: the script Claude wrote for a carousel post. */
export type CarouselScript = { metaphor: string; slides: Slide[] };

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
  format: "single" | "carousel";
  carousel: CarouselScript | null;
  slide_paths: string[] | null;
  pdf_path: string | null;
  /** the title LinkedIn asks for a document post; null until the person edits it (the script's is used) */
  publication_title?: string | null;
  /** the carousel's image sets, one per style made (lib/posts/styles/sets.ts) */
  image_sets?: Record<string, unknown> | null;
  /** the style of the set shown */
  image_style?: string | null;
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
  /** the fixed style of every carousel illustration; {scene} is replaced by the slide's scene */
  carousel_style: string;
  /** the carousel's palette (lib/posts/theme.ts); missing or invalid colors fall back to the code defaults */
  carousel_theme?: unknown;
  /** AI scenes of a carousel set: tries before the code drawing */
  max_ai_attempts?: number;
};

/** An image as bytes with its type, the way the composer takes a background. */
export type Picture = { bytes: Uint8Array; mediaType: string };
