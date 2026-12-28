/**
 * Edit, approve and measure a post: what the screens show and what the API answers (api/app/modules/content). The
 * rules (limits, the post_rules check, the allowed changes, the numbers) live there; here only shapes and labels.
 */
import type { Metric, Post, PostStatus, RuleResult, Transition } from "./types";

/** What the person sees for each status. */
export const STATUS_LABELS: Record<PostStatus, string> = {
  draft: "Rascunho",
  approved: "Aprovada",
  published: "Publicada",
  rejected: "Descartada",
};

export type Numbers = Pick<Metric, "post_id" | "measured_on" | "likes" | "comments" | "views">;
/** GET /posts: a post of the list, with its number of slides (0: not a carousel) and its last numbers. */
export type PostSummary = Pick<Post, "id" | "created_on" | "title" | "body" | "topic_label" | "image_path" | "status"> & {
  published_on: string | null;
  slides: number;
  latest: Numbers | null;
};
/** `rejected`: left out by the rules; `discarded`: by the person. */
export type PostList = { posts: PostSummary[]; total: number; rejected: number; discarded: number };

export type TextInput = { title: string; subtitle: string; body: string };
export type TextLimits = Record<keyof TextInput, number>;
export type MetricInput = { measured_on: string; likes: string; comments: string; views: string };
/** GET /posts/{id}: everything the post's screen shows. */
export type PostPage = {
  post: Post;
  image_size: { width: number; height: number } | null;
  moves: Transition[];
  metrics: Metric[];
  today: string;
  limits: TextLimits;
  carousel_style: string | null;
};

export type Fail = { ok: false; message: string };
export type TextAnswer = { ok: true; text: TextInput; results: RuleResult[]; imageReset: boolean } | Fail;
export type Answer = { ok: true } | Fail;

const plural = (n: number, one: string, many: string) => `${n.toLocaleString("pt-BR")} ${n === 1 ? one : many}`;

/** "12 curtidas · 3 comentários · 1.450 visualizações". */
export function metricSummary(m: Pick<Metric, "likes" | "comments" | "views">): string {
  return [plural(m.likes, "curtida", "curtidas"), plural(m.comments, "comentário", "comentários"), plural(m.views, "visualização", "visualizações")].join(
    " · ",
  );
}
