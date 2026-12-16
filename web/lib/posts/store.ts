/** PostStore over Supabase, with the signed-in person's session: RLS lets them touch only their own posts. */
import type { SupabaseClient } from "@supabase/supabase-js";
import { BUCKET, type PostStore } from "./image";
import type { ImageModel, ImageSettings, Post } from "./types";

/** One year: each image is written once under a new name, so it never changes. */
export const CACHE_SECONDS = "31536000";

export function supabaseStore(db: SupabaseClient): PostStore {
  const fail = (what: string, error: { message: string } | null) => {
    if (error) throw new Error(`${what}: ${error.message}`);
  };
  return {
    async load(id) {
      const { data, error } = await db.from("posts").select("*").eq("id", id).maybeSingle();
      fail("post", error);
      return (data as Post | null) ?? null;
    },
    async claim(id, now, staleBefore) {
      const { data, error } = await db
        .from("posts")
        .update({ image_claimed_at: now })
        .eq("id", id)
        .is("image_path", null)
        .or(`image_claimed_at.is.null,image_claimed_at.lt.${staleBefore}`)
        .select("id");
      fail("claim", error);
      return (data ?? []).length > 0;
    },
    async settings() {
      const { data, error } = await db.from("image_settings").select("*, model:image_models(*)").single();
      fail("image settings", error);
      const { model, ...settings } = data as ImageSettings & { model: ImageModel };
      return { settings, model };
    },
    async upload(path, bytes, contentType = "image/png") {
      const { error } = await db.storage
        .from(BUCKET)
        .upload(path, bytes, { contentType, cacheControl: CACHE_SECONDS, upsert: false });
      fail("upload", error);
    },
    async save(id, fields) {
      const { error } = await db.from("posts").update(fields).eq("id", id);
      fail("save", error);
    },
  };
}
