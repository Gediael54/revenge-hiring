"use server";

import { revalidatePath } from "next/cache";
import { headers } from "next/headers";
import { ensurePostImage, type ImageOutcome } from "@/lib/posts/image";
import { supabaseStore } from "@/lib/posts/store";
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
