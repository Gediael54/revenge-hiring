// @vitest-environment node
import { describe, expect, it, vi } from "vitest";
import {
  changeStatus,
  cleanMetric,
  cleanText,
  guarded,
  latestByPost,
  metricSummary,
  movesFrom,
  saveMetric,
  saveText,
  supabaseReviewStore,
  today,
  type ReviewStore,
} from "@/lib/posts/review";
import type { PostRuleRow } from "@/lib/posts/rules";
import type { Post, Transition } from "@/lib/posts/types";

const RULES: PostRuleRow[] = [
  { id: "q", position: 1, kind: "ends_with_question", label: "Pergunta", applies_to: ["single", "story"] },
  { id: "tags", position: 2, kind: "hashtag_count", params: { min: 1, max: 2 }, label: "Hashtags", applies_to: ["single", "story", "tip"] },
];

const TRANSITIONS: Transition[] = [
  { from_status: "approved", to_status: "published", position: 30, label: "Marcar como publicada" },
  { from_status: "draft", to_status: "rejected", position: 20, label: "Descartar" },
  { from_status: "draft", to_status: "approved", position: 10, label: "Aprovar" },
  { from_status: "approved", to_status: "draft", position: 40, label: "Voltar a editar" },
];

function post(fields: Partial<Post> = {}): Post {
  return {
    id: 7,
    perfil_id: "p",
    created_on: "2026-12-10",
    topic_key: "airflow",
    topic_label: "Airflow",
    reasons: [],
    stats: [],
    title: "Título",
    subtitle: "Sub",
    body: "Texto?\n\n#a",
    rule_results: [],
    status: "draft",
    image_path: "p/7-x.png",
    image_source: "code",
    image_model: "",
    image_error: "",
    image_width: null,
    image_height: null,
    image_claimed_at: null,
    format: "single",
    carousel: null,
    slide_paths: null,
    pdf_path: null,
    ...fields,
  };
}

function store(p: Post | null): ReviewStore & { update: ReturnType<typeof vi.fn>; saveMetric: ReturnType<typeof vi.fn> } {
  return {
    load: async () => p,
    ruleRows: async () => RULES,
    transitions: async () => TRANSITIONS,
    update: vi.fn(async () => {}),
    saveMetric: vi.fn(async () => {}),
    deleteMetric: async () => {},
  };
}

describe("text", () => {
  it("cleans line breaks and spaces and enforces the limits", () => {
    expect(cleanText({ title: "  Um\r\n título ", subtitle: " s ", body: "a\r\nb  " })).toEqual({ ok: true, text: { title: "Um título", subtitle: "s", body: "a\nb" } });
    expect(cleanText({ title: " ", subtitle: "", body: "b" })).toMatchObject({ ok: false, message: expect.stringContaining("título") });
    expect(cleanText({ title: "t".repeat(121), subtitle: "", body: "b" }).ok).toBe(false);
    expect(cleanText({ title: "t", subtitle: "s".repeat(121), body: "b" })).toMatchObject({ ok: false, message: expect.stringContaining("subtítulo") });
    expect(cleanText({ title: "t", subtitle: "", body: "" })).toMatchObject({ ok: false, message: expect.stringContaining("texto") });
    expect(cleanText({ title: "t", subtitle: "", body: "🚀".repeat(3000) }).ok).toBe(true);
    expect(cleanText({ title: "t", subtitle: "", body: "b".repeat(3001) }).ok).toBe(false);
  });

  it("saves a draft's text with the rules checked again", async () => {
    const s = store(post());
    const answer = await saveText(7, { title: "Título", subtitle: "Sub", body: "Sem pergunta\n\n#a #b #c" }, s);
    expect(answer).toEqual({
      ok: true,
      text: { title: "Título", subtitle: "Sub", body: "Sem pergunta\n\n#a #b #c" },
      results: [
        { id: "q", label: "Pergunta", passed: false },
        { id: "tags", label: "Hashtags", passed: false },
      ],
      imageReset: false,
    });
    expect(s.update).toHaveBeenCalledWith(7, { title: "Título", subtitle: "Sub", body: "Sem pergunta\n\n#a #b #c", rule_results: (answer as { results: unknown }).results });
  });

  it("a new title on a single post makes the image again; a carousel or a post without image keeps it", async () => {
    const single = store(post());
    expect(await saveText(7, { title: "Outro", subtitle: "Sub", body: "x?" }, single)).toMatchObject({ imageReset: true });
    expect(single.update.mock.calls[0][1]).toMatchObject({ image_path: null, image_claimed_at: null });
    const sub = store(post());
    expect(await saveText(7, { title: "Título", subtitle: "Outro", body: "x?" }, sub)).toMatchObject({ imageReset: true });
    const noImage = store(post({ image_path: null }));
    expect(await saveText(7, { title: "Outro", subtitle: "Sub", body: "x?" }, noImage)).toMatchObject({ imageReset: false });
    const carousel = store(post({ format: "carousel", tip_id: "t" }));
    expect(await saveText(7, { title: "Outro", subtitle: "Sub", body: "x?" }, carousel)).toMatchObject({ imageReset: false });
    expect(carousel.update.mock.calls[0][1]).not.toHaveProperty("image_path");
  });

  it("refuses a missing post, a post that is not a draft and a bad text", async () => {
    expect(await saveText(7, { title: "t", subtitle: "", body: "b" }, store(null))).toEqual({ ok: false, message: "Publicação não encontrada." });
    expect((await saveText(7, { title: "t", subtitle: "", body: "b" }, store(post({ status: "approved" })))).ok).toBe(false);
    const s = store(post());
    expect((await saveText(7, { title: "", subtitle: "", body: "b" }, s)).ok).toBe(false);
    expect(s.update).not.toHaveBeenCalled();
  });
});

describe("status", () => {
  it("lists the moves from a status in their order", () => {
    expect(movesFrom("draft", TRANSITIONS).map((t) => t.label)).toEqual(["Aprovar", "Descartar"]);
    expect(movesFrom("published", TRANSITIONS)).toEqual([]);
  });

  it("moves along the transitions; published takes a day between the draft's and today", async () => {
    const s = store(post());
    expect(await changeStatus(7, "approved", null, s, "2026-12-17")).toEqual({ ok: true });
    expect(s.update).toHaveBeenCalledWith(7, { status: "approved" });
    const approved = store(post({ status: "approved" }));
    expect(await changeStatus(7, "published", " 2026-12-12 ", approved, "2026-12-17")).toEqual({ ok: true });
    expect(approved.update).toHaveBeenCalledWith(7, { status: "published", published_on: "2026-12-12" });
    for (const day of [null, "", "2026-12-09", "2026-12-18", "2026-02-30", "17/12/2026"]) {
      expect(await changeStatus(7, "published", day, approved, "2026-12-17"), String(day)).toMatchObject({ ok: false });
    }
  });

  it("refuses a move that is not in post_transitions, and a missing post", async () => {
    expect(await changeStatus(7, "published", "2026-12-12", store(post()), "2026-12-17")).toEqual({
      ok: false,
      message: "Não dá para passar de “Rascunho” para “Publicada”.",
    });
    expect(await changeStatus(7, "approved", null, store(null))).toMatchObject({ ok: false });
  });
});

describe("metrics", () => {
  it("cleans whole numbers (a dot as thousands separator) and the day", () => {
    expect(cleanMetric({ measured_on: "2026-12-15", likes: "1.450", comments: 3, views: " 900 " }, "2026-12-12", "2026-12-17")).toEqual({
      ok: true,
      values: { measured_on: "2026-12-15", likes: 1450, comments: 3, views: 900 },
    });
    const bad = (input: Partial<Parameters<typeof cleanMetric>[0]>) =>
      cleanMetric({ measured_on: "2026-12-15", likes: 1, comments: 1, views: 1, ...input }, "2026-12-12", "2026-12-17").ok;
    expect(bad({ measured_on: "2026-12-11" })).toBe(false);
    expect(bad({ measured_on: "2026-12-18" })).toBe(false);
    expect(bad({ likes: "-1" })).toBe(false);
    expect(bad({ comments: "1,5" })).toBe(false);
    expect(bad({ views: "" })).toBe(false);
    expect(bad({ likes: "10000001" })).toBe(false);
    expect(bad({ views: "1000000000" })).toBe(true);
    expect(bad({ views: "1000000001" })).toBe(false);
  });

  it("saves only on a published post", async () => {
    const input = { measured_on: "2026-12-15", likes: "2", comments: "1", views: "30" };
    const published = store(post({ status: "published", published_on: "2026-12-12" }));
    expect(await saveMetric(7, input, published, "2026-12-17")).toEqual({ ok: true });
    expect(published.saveMetric).toHaveBeenCalledWith(7, { measured_on: "2026-12-15", likes: 2, comments: 1, views: 30 });
    expect(await saveMetric(7, input, store(post()), "2026-12-17")).toMatchObject({ ok: false });
    expect(await saveMetric(7, input, store(post({ status: "published", published_on: null })), "2026-12-17")).toMatchObject({ ok: false });
    expect(await saveMetric(7, input, store(null), "2026-12-17")).toMatchObject({ ok: false });
    expect(await saveMetric(7, { ...input, likes: "x" }, published, "2026-12-17")).toMatchObject({ ok: false });
  });

  it("summary of the latest measurement per post, singular and plural, pt-BR numbers", () => {
    const latest = latestByPost([
      { post_id: 1, measured_on: "2026-12-13", likes: 1, comments: 1, views: 1 },
      { post_id: 1, measured_on: "2026-12-15", likes: 12, comments: 0, views: 1450 },
      { post_id: 1, measured_on: "2026-12-14", likes: 5, comments: 0, views: 5 },
      { post_id: 2, measured_on: "2026-12-14", likes: 1, comments: 1, views: 1 },
    ]);
    expect(metricSummary(latest.get(1)!)).toBe("12 curtidas · 0 comentários · 1.450 visualizações");
    expect(metricSummary(latest.get(2)!)).toBe("1 curtida · 1 comentário · 1 visualização");
  });
});

describe("helpers", () => {
  it("today is Brazil's day", () => {
    expect(today(new Date("2026-12-18T02:00:00Z"))).toBe("2026-12-17");
    expect(today(new Date("2026-12-18T02:00:00Z"), "UTC")).toBe("2026-12-18");
    expect(today()).toMatch(/^\d{4}-\d{2}-\d{2}$/);
  });

  it("guarded turns an exception into a message", async () => {
    expect(await guarded(async () => ({ ok: true }))).toEqual({ ok: true });
    expect(await guarded(async () => Promise.reject(new Error("denied")))).toEqual({ ok: false, message: "Não consegui salvar: denied" });
    expect(await guarded(async () => Promise.reject("x"))).toEqual({ ok: false, message: "Não consegui salvar: x" });
  });
});

/** A chainable fake of the Supabase client parts the review store uses; records every call. */
function fakeClient(results: Record<string, { data?: unknown; error?: { message: string } | null }>) {
  const calls: unknown[][] = [];
  const chain = (table: string): Record<string, unknown> => {
    const q: Record<string, unknown> = {};
    for (const m of ["select", "update", "insert", "delete", "eq"]) {
      q[m] = (...a: unknown[]) => {
        calls.push([table, m, ...a]);
        if (m === "update" || m === "insert" || m === "delete") q.kind = m;
        return q;
      };
    }
    const result = () => results[`${table}.${q.kind ?? "select"}`] ?? { data: null, error: null };
    q.maybeSingle = async () => result();
    q.then = (resolve: (v: unknown) => void) => resolve(result());
    return q;
  };
  return { client: { from: (t: string) => chain(t) } as unknown as Parameters<typeof supabaseReviewStore>[0], calls };
}

describe("supabase review store", () => {
  it("reads and writes with the person's session", async () => {
    const { client, calls } = fakeClient({
      "posts.select": { data: { id: 7 } },
      "post_rules.select": { data: RULES },
      "post_transitions.select": { data: TRANSITIONS },
      "post_metrics.update": { data: [{ id: 1 }] },
    });
    const s = supabaseReviewStore(client);
    expect(await s.load(7)).toEqual({ id: 7 });
    expect(await s.ruleRows()).toBe(RULES);
    expect(await s.transitions()).toBe(TRANSITIONS);
    await s.update(7, { status: "approved" });
    expect(calls).toContainEqual(["posts", "update", { status: "approved" }]);
    await s.saveMetric(7, { measured_on: "2026-12-15", likes: 1, comments: 2, views: 3 });
    expect(calls).toContainEqual(["post_metrics", "update", { likes: 1, comments: 2, views: 3 }]);
    expect(calls.some((c) => c[1] === "insert")).toBe(false);
    await s.deleteMetric(7, 1);
    expect(calls).toContainEqual(["post_metrics", "eq", "id", 1]);
  });

  it("inserts a new day, and empty answers", async () => {
    const { client, calls } = fakeClient({});
    const s = supabaseReviewStore(client);
    expect(await s.load(7)).toBeNull();
    expect(await s.ruleRows()).toEqual([]);
    expect(await s.transitions()).toEqual([]);
    await s.saveMetric(7, { measured_on: "2026-12-15", likes: 1, comments: 2, views: 3 });
    expect(calls).toContainEqual(["post_metrics", "insert", { post_id: 7, measured_on: "2026-12-15", likes: 1, comments: 2, views: 3 }]);
  });

  it("turns Supabase errors into exceptions", async () => {
    const error = { message: "denied" };
    const s = supabaseReviewStore(
      fakeClient({
        "posts.select": { error },
        "post_rules.select": { error },
        "post_transitions.select": { error },
        "posts.update": { error },
        "post_metrics.update": { error },
        "post_metrics.delete": { error },
      }).client,
    );
    await expect(s.load(1)).rejects.toThrow("post: denied");
    await expect(s.ruleRows()).rejects.toThrow("post rules: denied");
    await expect(s.transitions()).rejects.toThrow("transitions: denied");
    await expect(s.update(1, {})).rejects.toThrow("save: denied");
    await expect(s.saveMetric(1, { measured_on: "d", likes: 0, comments: 0, views: 0 })).rejects.toThrow("metrics: denied");
    await expect(s.deleteMetric(1, 2)).rejects.toThrow("metrics: denied");
    const insertFails = supabaseReviewStore(fakeClient({ "post_metrics.insert": { error } }).client);
    await expect(insertFails.saveMetric(1, { measured_on: "d", likes: 0, comments: 0, views: 0 })).rejects.toThrow("metrics: denied");
  });
});
