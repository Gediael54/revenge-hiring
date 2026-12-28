/**
 * What the image makers read and write: the rows through the API (api/app/modules/content/drawing.py), the files in
 * Supabase Storage with the signed-in person's session (its policies let them write only in their profile's folder;
 * a set of slides is too big to pass through the API).
 */
import type { SupabaseClient } from "@supabase/supabase-js";
import { callApi, type ApiResult } from "@/lib/api";
import { BUCKET, type PostStore } from "./image";
import type { CarouselStore } from "./styles/sets";
import type { ImageModel, ImageSettings, Post } from "./types";

/** One year: each image is written once under a new name, so it never changes. */
export const CACHE_SECONDS = "31536000";

type Drawing = { post: Post; settings: ImageSettings; model: ImageModel; checks: unknown[] };

function answer<T>(what: string, r: ApiResult<T>): T {
  if (r.erro !== undefined) throw new Error(`${what}: ${r.erro}`);
  return r.data;
}

/** For one request: what `load` reads is what `settings` and `checks` answer from. */
export function postStore(storage: SupabaseClient["storage"]): PostStore & CarouselStore {
  const files = storage.from(BUCKET);
  let drawing: Drawing | null = null;
  return {
    async load(id) {
      const r = await callApi<Drawing>(`/posts/${id}/drawing`);
      if (r.erro !== undefined && r.status === 404) return null;
      drawing = answer("post", r);
      return drawing.post;
    },
    settings: async () => ({ settings: drawing!.settings, model: drawing!.model }),
    checks: async () => drawing!.checks,
    async claim(id) {
      return answer("claim", await callApi<{ claimed: boolean }>(`/posts/${id}/image/claim`, {})).claimed;
    },
    async save(id, fields) {
      answer("save", await callApi(`/posts/${id}/image`, fields, "PUT"));
    },
    async saveSets(id, sets, style) {
      answer("save sets", await callApi(`/posts/${id}/image-sets`, { sets, style }, "PUT"));
    },
    async upload(path, bytes, contentType = "image/png") {
      const { error } = await files.upload(path, bytes, { contentType, cacheControl: CACHE_SECONDS, upsert: false });
      if (error) throw new Error(`upload: ${error.message}`);
    },
    async download(path) {
      const { data, error } = await files.download(path);
      if (error) throw new Error(`download: ${error.message}`);
      return new Uint8Array(await data.arrayBuffer());
    },
  };
}
