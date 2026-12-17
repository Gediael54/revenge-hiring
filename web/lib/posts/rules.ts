/**
 * LinkedIn best practices checked on a post's text: the site's port of src/vagas/content/rules.py, run when the
 * person edits a draft. Both read the same rows of the table post_rules (kind + params + label), and both are tested
 * on the same cases (tests/fixtures/post_rules/cases.json), so the robot and the site agree.
 *
 * Python semantics kept on purpose: lengths count code points (an emoji is one character, not two UTF-16 units),
 * `\w` and `\d` are Unicode, lines split like str.splitlines() and `plain` drops accents the way strip_accents does.
 */
import type { Post, RuleResult } from "./types";

/** Which kind of draft a rule checks (post_rules.applies_to). */
export type DraftKind = "single" | "story" | "tip";

/** A row of post_rules as the site reads it. */
export type PostRuleRow = {
  id: string;
  position: number;
  kind: string;
  params?: Record<string, unknown> | null;
  label: string;
  active?: boolean;
  applies_to?: string[];
};

export type PostRule = { id: string; kind: string; params: Record<string, unknown>; label: string };

const WORD = "[\\p{L}\\p{N}_]";
const HASHTAG = new RegExp(`(?<![\\p{L}\\p{N}_#])#[^\\s#]+`, "gu");
// a URL or a bare domain; ".net" and ".js" are left out on purpose ("ASP.NET", "Node.js" are not links). Python's
// `\b[\w-]+` is the same as "a word character, then word characters or hyphens".
const LINK = new RegExp(`https?://|www\\.|${WORD}(?:${WORD}|-)*\\.(?:com|io|dev|org|ly|me)(?:\\.br)?(?:/|(?!${WORD}))`, "iu");
const LINE_BREAK = /\r\n|[\n\r\v\f\x1c-\x1e\x85\u2028\u2029]/;

/** Characters as Python counts them (code points). */
const size = (s: string) => [...s].length;

/** Lowercase, accent-free, single spaces (vagas.engines.text.plain). */
export function plain(text: string): string {
  return text.normalize("NFKD").replace(/\p{Mn}/gu, "").toLowerCase().replace(/\s+/g, " ").trim();
}

const escape = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

/** Active rules in their order. With `draft`, only the rules whose applies_to lists it (none listed: every draft). */
export function loadRules(rows: PostRuleRow[], draft?: DraftKind): PostRule[] {
  return rows
    .filter((r) => r.active !== false && (draft === undefined || (r.applies_to ?? [draft]).includes(draft)))
    .sort((a, b) => a.position - b.position)
    .map((r) => ({ id: r.id, kind: r.kind, params: { ...(r.params ?? {}) }, label: r.label }));
}

function paragraphs(text: string): string[] {
  return text
    .split(/\n\s*\n/)
    .map((p) => p.trim())
    .filter(Boolean);
}

/** Paragraphs without the hashtag block. */
function prose(text: string): string[] {
  return paragraphs(text).filter((p) => p.replace(HASHTAG, "").trim() !== "");
}

const num = (v: unknown) => Number(v);

function passes(rule: PostRule, text: string, topic: string): boolean {
  const p = rule.params;
  const body = prose(text);
  switch (rule.kind) {
    case "hook_max_chars": {
      const lines = text
        .trim()
        .split(LINE_BREAK)
        .map((l) => l.trim())
        .filter(Boolean)
        .slice(0, num(p.lines ?? 2));
      return lines.length > 0 && size(lines.join("\n")) <= num(p.max);
    }
    case "max_chars":
      return size(text.trim()) <= num(p.max);
    case "mentions_topic":
      // in the prose: a hashtag alone does not make the post about the topic
      return new RegExp(`(?<![a-z0-9])${escape(plain(topic))}(?![a-z0-9])`).test(plain(body.join("\n")));
    case "paragraph_max_chars":
      return body.every((x) => size(x) <= num(p.max));
    case "number_or_lesson": {
      const plainBody = plain(body.join("\n"));
      const words = (p.lesson_words as string[] | undefined) ?? [];
      return /\p{Nd}/u.test(plainBody) || words.some((w) => plainBody.includes(plain(w)));
    }
    case "ends_with_question":
      return body.length > 0 && body[body.length - 1].trimEnd().endsWith("?");
    case "hashtag_count": {
      const count = text.match(HASHTAG)?.length ?? 0;
      return num(p.min) <= count && count <= num(p.max);
    }
    case "no_links":
      return !LINK.test(text);
    default:
      throw new Error(`unknown post rule kind: ${rule.kind}`);
  }
}

export function checkText(text: string, topic: string, rules: PostRule[]): RuleResult[] {
  return rules.map((r) => ({ id: r.id, label: r.label, passed: passes(r, text, topic) }));
}

/** The kind of draft a post is: a single image, the metaphor carousel ("story") or the tip carousel. */
export function draftKind(post: Pick<Post, "format" | "tip_id">): DraftKind {
  return post.format !== "carousel" ? "single" : post.tip_id ? "tip" : "story";
}

/**
 * The post's results after an edit: the text rules checked again, first (as the robot stores them), then the
 * results of the other checks (carousel_rules, tip_rules), which the text does not change, kept as they were.
 */
export function recheck(
  post: Pick<Post, "format" | "tip_id" | "topic_label" | "rule_results">,
  body: string,
  rows: PostRuleRow[],
): RuleResult[] {
  const textIds = new Set(rows.map((r) => r.id));
  const others = post.rule_results.filter((r) => !textIds.has(r.id));
  return [...checkText(body, post.topic_label, loadRules(rows, draftKind(post))), ...others];
}
