/**
 * Edit, approve and measure a post (plan step 6): the work behind the server actions of /publicacoes/[id]. Runs with
 * the person's session; the database has the last word (migration 20261217130000_posts_edit_approve.sql: owner only,
 * text only while a draft, status only along post_transitions, numbers only on a published post).
 */
import type { SupabaseClient } from "@supabase/supabase-js";
import { recheck, type PostRuleRow } from "./rules";
import type { Metric, Post, PostStatus, RuleResult, Transition } from "./types";

export const LIMITS = { title: 120, subtitle: 120, body: 3000, count: 10_000_000, views: 1_000_000_000 } as const;

/** What the person sees for each status. */
export const STATUS_LABELS: Record<PostStatus, string> = {
  draft: "Rascunho",
  approved: "Aprovada",
  published: "Publicada",
  rejected: "Descartada",
};

export type TextInput = { title: string; subtitle: string; body: string };
export type MetricInput = { measured_on: string; likes: string | number; comments: string | number; views: string | number };
export type MetricValues = { measured_on: string; likes: number; comments: number; views: number };

export type Fail = { ok: false; message: string };
export type TextAnswer = { ok: true; text: TextInput; results: RuleResult[]; imageReset: boolean } | Fail;
export type Answer = { ok: true } | Fail;

export type ReviewStore = {
  load(id: number): Promise<Post | null>;
  ruleRows(): Promise<PostRuleRow[]>;
  transitions(): Promise<Transition[]>;
  update(id: number, fields: Partial<Post>): Promise<void>;
  /** one row per post and day: the same day is corrected, another day is added */
  saveMetric(postId: number, values: MetricValues): Promise<void>;
  deleteMetric(postId: number, metricId: number): Promise<void>;
};

const chars = (s: string) => [...s].length;
const fail = (message: string): Fail => ({ ok: false, message });

/** "YYYY-MM-DD" in Brazil's time zone: never after the database's UTC day, so a day accepted here is accepted there. */
export function today(now = new Date(), timeZone = "America/Sao_Paulo"): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone, year: "numeric", month: "2-digit", day: "2-digit" }).format(now);
}

const ISO_DAY = /^\d{4}-\d{2}-\d{2}$/;
function validDay(day: string): boolean {
  if (!ISO_DAY.test(day)) return false;
  const d = new Date(`${day}T00:00:00Z`);
  return !Number.isNaN(d.getTime()) && d.toISOString().slice(0, 10) === day;
}

/** Trimmed text with the limits of the table (title 1-120, body 1-3000 characters as LinkedIn counts them). */
export function cleanText(input: TextInput): { ok: true; text: TextInput } | Fail {
  const unix = (s: string) => s.replace(/\r\n?/g, "\n");
  const title = unix(input.title).replace(/\s+/g, " ").trim();
  const subtitle = unix(input.subtitle).replace(/\s+/g, " ").trim();
  const body = unix(input.body).trim();
  if (!title || chars(title) > LIMITS.title) return fail(`O título precisa ter de 1 a ${LIMITS.title} caracteres.`);
  if (chars(subtitle) > LIMITS.subtitle) return fail(`O subtítulo pode ter até ${LIMITS.subtitle} caracteres.`);
  if (!body || chars(body) > LIMITS.body) return fail(`O texto precisa ter de 1 a ${LIMITS.body} caracteres (limite do LinkedIn).`);
  return { ok: true, text: { title, subtitle, body } };
}

/** The draft's new text, checked again against post_rules. A single post whose title or subtitle changed gets a new
 * image the next time it is opened (the title is drawn on the image). */
export async function saveText(id: number, input: TextInput, store: ReviewStore): Promise<TextAnswer> {
  const post = await store.load(id);
  if (!post) return fail("Publicação não encontrada.");
  if (post.status !== "draft") return fail("Só um rascunho pode ser editado. Volte a publicação para rascunho antes.");
  const clean = cleanText(input);
  if (!clean.ok) return clean;
  const { text } = clean;
  const results = recheck(post, text.body, await store.ruleRows());
  const imageReset = post.format === "single" && !!post.image_path && (text.title !== post.title || text.subtitle !== post.subtitle);
  await store.update(id, { ...text, rule_results: results, ...(imageReset ? { image_path: null, image_claimed_at: null } : {}) });
  return { ok: true, text, results, imageReset };
}

/** The status changes offered from `status`, in their order. */
export function movesFrom(status: PostStatus, transitions: Transition[]): Transition[] {
  return transitions.filter((t) => t.from_status === status).sort((a, b) => a.position - b.position);
}

/** Moves the post along post_transitions; "published" asks for the day it was published. */
export async function changeStatus(
  id: number,
  to: PostStatus,
  publishedOn: string | null,
  store: ReviewStore,
  now = today(),
): Promise<Answer> {
  const post = await store.load(id);
  if (!post) return fail("Publicação não encontrada.");
  if (!movesFrom(post.status, await store.transitions()).some((t) => t.to_status === to)) {
    return fail(`Não dá para passar de “${STATUS_LABELS[post.status]}” para “${STATUS_LABELS[to]}”.`);
  }
  const fields: Partial<Post> = { status: to };
  if (to === "published") {
    const day = (publishedOn ?? "").trim();
    if (!validDay(day) || day < post.created_on.slice(0, 10) || day > now) {
      return fail(`Informe o dia em que publicou, entre ${post.created_on.slice(0, 10)} e ${now}.`);
    }
    fields.published_on = day;
  }
  await store.update(id, fields);
  return { ok: true };
}

/** Whole numbers from 0 to the limit; the day between the publication and today. */
export function cleanMetric(input: MetricInput, publishedOn: string, now = today()): { ok: true; values: MetricValues } | Fail {
  const day = String(input.measured_on).trim();
  if (!validDay(day) || day < publishedOn || day > now) return fail(`O dia da medição precisa estar entre ${publishedOn} e ${now}.`);
  const values: MetricValues = { measured_on: day, likes: 0, comments: 0, views: 0 };
  const names = { likes: "curtidas", comments: "comentários", views: "visualizações" } as const;
  for (const key of ["likes", "comments", "views"] as const) {
    const raw = String(input[key]).trim().replace(/\./g, "");
    const n = Number(raw);
    const max = key === "views" ? LIMITS.views : LIMITS.count;
    if (!/^\d+$/.test(raw) || n > max) return fail(`Informe ${names[key]} como um número inteiro de 0 a ${max.toLocaleString("pt-BR")}.`);
    values[key] = n;
  }
  return { ok: true, values };
}

export async function saveMetric(id: number, input: MetricInput, store: ReviewStore, now = today()): Promise<Answer> {
  const post = await store.load(id);
  if (!post) return fail("Publicação não encontrada.");
  if (post.status !== "published" || !post.published_on) return fail("Marque a publicação como publicada antes de informar os números.");
  const clean = cleanMetric(input, post.published_on, now);
  if (!clean.ok) return clean;
  await store.saveMetric(id, clean.values);
  return { ok: true };
}

/** The latest measurement of each post (the list's summary). */
export function latestByPost(rows: Pick<Metric, "post_id" | "measured_on" | "likes" | "comments" | "views">[]) {
  const latest = new Map<number, (typeof rows)[number]>();
  for (const r of rows) {
    const seen = latest.get(r.post_id);
    if (!seen || r.measured_on > seen.measured_on) latest.set(r.post_id, r);
  }
  return latest;
}

const plural = (n: number, one: string, many: string) => `${n.toLocaleString("pt-BR")} ${n === 1 ? one : many}`;

/** "12 curtidas · 3 comentários · 1.450 visualizações". */
export function metricSummary(m: Pick<Metric, "likes" | "comments" | "views">): string {
  return [plural(m.likes, "curtida", "curtidas"), plural(m.comments, "comentário", "comentários"), plural(m.views, "visualização", "visualizações")].join(
    " · ",
  );
}

/** ReviewStore over Supabase, with the signed-in person's session. */
export function supabaseReviewStore(db: SupabaseClient): ReviewStore {
  const check = (what: string, error: { message: string } | null) => {
    if (error) throw new Error(`${what}: ${error.message}`);
  };
  return {
    async load(id) {
      const { data, error } = await db.from("posts").select("*").eq("id", id).maybeSingle();
      check("post", error);
      return (data as Post | null) ?? null;
    },
    async ruleRows() {
      const { data, error } = await db.from("post_rules").select("id, position, kind, params, label, active, applies_to");
      check("post rules", error);
      return (data ?? []) as PostRuleRow[];
    },
    async transitions() {
      const { data, error } = await db.from("post_transitions").select("from_status, to_status, position, label");
      check("transitions", error);
      return (data ?? []) as Transition[];
    },
    async update(id, fields) {
      const { error } = await db.from("posts").update(fields).eq("id", id);
      check("save", error);
    },
    async saveMetric(postId, values) {
      const { measured_on, ...numbers } = values;
      const { data, error } = await db.from("post_metrics").update(numbers).eq("post_id", postId).eq("measured_on", measured_on).select("id");
      check("metrics", error);
      if ((data ?? []).length) return;
      const { error: insertError } = await db.from("post_metrics").insert({ post_id: postId, ...values });
      check("metrics", insertError);
    },
    async deleteMetric(postId, metricId) {
      const { error } = await db.from("post_metrics").delete().eq("post_id", postId).eq("id", metricId);
      check("metrics", error);
    },
  };
}

/** Server-action wrapper: a database refusal becomes a message on the screen instead of an error page. */
export async function guarded<T extends { ok: boolean }>(work: () => Promise<T>): Promise<T | Fail> {
  try {
    return await work();
  } catch (e) {
    return fail(`Não consegui salvar: ${e instanceof Error ? e.message : String(e)}`);
  }
}
