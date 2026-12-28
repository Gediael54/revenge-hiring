"use server";

import { revalidatePath } from "next/cache";
import { headers } from "next/headers";
import { callApi, type ApiResult } from "@/lib/api";
import { ensurePostImage, type ImageOutcome } from "@/lib/posts/image";
import { supabaseCarouselStore, supabaseStore } from "@/lib/posts/store";
import { isStyle } from "@/lib/posts/styles/script";
import { generateSet, redoSlide, type SetResult } from "@/lib/posts/styles/sets";
import type { Answer, Fail, MetricInput, TextAnswer, TextInput } from "@/lib/posts/review";
import type { PostStatus, RuleResult } from "@/lib/posts/types";
import { gatewayToken } from "@/lib/posts/view";
import { supabaseServidor } from "@/lib/supabase/server";

/** Makes the post's image the first time it is opened (with the person's session: RLS limits it to their posts). */
export async function makePostImage(id: number): Promise<ImageOutcome> {
  const supabase = await supabaseServidor();
  const h = await headers();
  const outcome = await ensurePostImage(id, { store: supabaseStore(supabase), token: gatewayToken(h.get("x-vercel-oidc-token")) });
  if (outcome.status === "ready") revalidatePath("/publicacoes");
  return outcome;
}

async function carouselDeps() {
  const supabase = await supabaseServidor();
  const h = await headers();
  return { store: supabaseCarouselStore(supabase), token: gatewayToken(h.get("x-vercel-oidc-token")) };
}

/** "Gerar imagens": the carousel's set in the chosen style (a new set each time, under its own names). */
export async function makeCarouselSet(id: number, style: string): Promise<SetResult> {
  if (!isStyle(style)) return { status: "error", message: "design desconhecido" };
  const result = await generateSet(id, style, await carouselDeps());
  revalidatePath(`/publicacoes/${id}`);
  return result;
}

/** "Refazer este quadro": one slide of the set drawn again, the set checked again. */
export async function redoCarouselSlide(id: number, style: string, index: number): Promise<SetResult> {
  if (!isStyle(style)) return { status: "error", message: "design desconhecido" };
  const result = await redoSlide(id, style, index, await carouselDeps());
  revalidatePath(`/publicacoes/${id}`);
  return result;
}

function refresh(id: number) {
  revalidatePath(`/publicacoes/${id}`);
  revalidatePath("/publicacoes");
}

const refusal = (r: ApiResult<unknown>): Fail => ({ ok: false, message: r.erro! });

/** The publication title the person typed: the PDF's title and file name (PUT /posts/{id}/title). */
export async function savePublicationTitle(id: number, title: string): Promise<{ ok: true; title: string } | Fail> {
  const r = await callApi<{ title: string }>(`/posts/${id}/title`, { title }, "PUT");
  if (r.erro !== undefined) return refusal(r);
  revalidatePath(`/publicacoes/${id}`);
  return { ok: true, title: r.data.title };
}

/** The best practices on a text being typed (POST /posts/{id}/check); nothing is saved. */
export async function checkPostText(id: number, body: string): Promise<RuleResult[] | null> {
  const r = await callApi<{ results: RuleResult[] }>(`/posts/${id}/check`, { body });
  return r.data?.results ?? null;
}

/** "Salvar texto": the draft's title, subtitle and body, checked again (PUT /posts/{id}/text). */
export async function savePostText(id: number, input: TextInput): Promise<TextAnswer> {
  const r = await callApi<{ text: TextInput; results: RuleResult[]; image_reset: boolean }>(`/posts/${id}/text`, input, "PUT");
  if (r.erro !== undefined) return refusal(r);
  refresh(id);
  return { ok: true, text: r.data.text, results: r.data.results, imageReset: r.data.image_reset };
}

async function change(id: number, request: Promise<ApiResult<unknown>>): Promise<Answer> {
  const r = await request;
  if (r.erro !== undefined) return refusal(r);
  refresh(id);
  return { ok: true };
}

/** "Aprovar", "Descartar", "Marcar como publicada", "Voltar a editar" (PATCH /posts/{id}/status). */
export async function movePost(id: number, to: PostStatus, publishedOn: string | null): Promise<Answer> {
  return change(id, callApi(`/posts/${id}/status`, { to, published_on: publishedOn ?? "" }, "PATCH"));
}

/** "Salvar números": likes, comments and views of a day, typed in by the person (PUT /posts/{id}/metrics). */
export async function savePostMetric(id: number, input: MetricInput): Promise<Answer> {
  return change(id, callApi(`/posts/${id}/metrics`, input, "PUT"));
}

/** "Apagar" a measurement typed in by mistake. */
export async function deletePostMetric(id: number, metricId: number): Promise<Answer> {
  return change(id, callApi(`/posts/${id}/metrics/${metricId}`, undefined, "DELETE"));
}
