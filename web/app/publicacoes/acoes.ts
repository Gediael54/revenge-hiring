"use server";

import { revalidatePath } from "next/cache";
import { headers } from "next/headers";
import { ensurePostImage, type ImageOutcome } from "@/lib/posts/image";
import { supabaseCarouselStore, supabaseStore } from "@/lib/posts/store";
import { isStyle } from "@/lib/posts/styles/script";
import { cleanTitle, generateSet, redoSlide, type SetResult } from "@/lib/posts/styles/sets";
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

/** The publication title the person typed: the PDF's title and file name. */
export async function savePublicationTitle(id: number, title: string): Promise<{ ok: true; title: string } | { ok: false; message: string }> {
  const clean = cleanTitle(title);
  if (!clean) return { ok: false, message: "O título precisa ter de 1 a 120 caracteres." };
  try {
    await (await carouselDeps()).store.saveTitle(id, clean);
  } catch (e) {
    return { ok: false, message: e instanceof Error ? e.message : String(e) };
  }
  revalidatePath(`/publicacoes/${id}`);
  return { ok: true, title: clean };
}
