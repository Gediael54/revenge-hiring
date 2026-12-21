import type { SupabaseClient } from "@supabase/supabase-js";
import { tecnologiasEm } from "./organizar";
import type { TechDictionary } from "./technologies";
import type { Vaga } from "./tipos";

/**
 * Job tracks: which area a job title belongs to, by deterministic rules (no AI).
 * The rules are data, in the tables tracks, track_rules, track_neighbors, track_promotions and track_settings
 * (supabase/migrations/20261215230000_track_rules.sql). The robot runs the same algorithm over the same rows in
 * api/app/modules/rules/tracks.py, so the site and the match decision agree.
 */

export type TrackRow = { id: string; label: string; catalog_area: string | null; is_fallback: boolean };
export type TrackRuleRow = { track_id: string; position: number; kind: "title" | "generic"; exclusive: boolean; pattern: string };
export type TrackPromotionRow = { from_track_id: string; to_track_id: string; pattern: string };
export type TrackSettingRow = { key: string; value: string };
export type TrackRows = { tracks: TrackRow[]; rules: TrackRuleRow[]; promotions: TrackPromotionRow[]; settings: TrackSettingRow[] };

type Rule = { track: string; pattern: RegExp; exclusive: boolean };

export type TrackRules = {
  /** every track label, in rule order, the fallback last: the options of the track filter */
  labels: string[];
  titleRules: Rule[];
  genericRules: Rule[];
  promotions: { from: string; to: string; pattern: RegExp }[];
  techRole: RegExp;
  fallback: string;
  areaTrack: Map<string, string>; // catalog area -> track label
};

const NEVER = /(?!x)x/;

export function buildTrackRules(rows: TrackRows): TrackRules {
  const label = new Map(rows.tracks.map((t) => [t.id, t.label]));
  const name = (id: string) => label.get(id) ?? id;
  const ordered = [...rows.rules].sort((a, b) => a.position - b.position);
  const rule = (r: TrackRuleRow): Rule => ({ track: name(r.track_id), pattern: new RegExp(r.pattern), exclusive: r.exclusive });
  const fallback = rows.tracks.find((t) => t.is_fallback)?.label ?? "";
  const tech = rows.settings.find((s) => s.key === "tech_role_pattern")?.value;
  return {
    labels: [...new Set([...ordered.map((r) => name(r.track_id)), ...rows.tracks.map((t) => t.label)])]
      .filter((l) => l !== fallback)
      .concat(fallback ? [fallback] : []),
    titleRules: ordered.filter((r) => r.kind === "title").map(rule),
    genericRules: ordered.filter((r) => r.kind === "generic").map(rule),
    promotions: rows.promotions.map((p) => ({ from: name(p.from_track_id), to: name(p.to_track_id), pattern: new RegExp(p.pattern) })),
    techRole: tech ? new RegExp(tech) : NEVER,
    fallback,
    areaTrack: new Map(rows.tracks.filter((t) => t.catalog_area).map((t) => [t.catalog_area!, t.label])),
  };
}

function plain(s: string): string {
  return s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
}

/** [whole title, title without its notes in parentheses or brackets], lowercase and without accents. */
function normalize(title: string): [string, string] {
  const whole = plain(title).replace(/\((a|o|as|os)\)/g, "").replace(/\s+/g, " ");
  return [whole, whole.replace(/\([^)]*\)|\[[^\]]*\]/g, " ")];
}

/** Track by the title rules only; undefined when no rule matches. The title without its notes decides first. */
export function titleTrack(title: string, rules: TrackRules): string | undefined {
  const [whole, core] = normalize(title);
  // an exclusive (non-tech) rule does not win when the title also names a tech role
  const usable = rules.techRole.test(whole) ? rules.titleRules.filter((r) => !r.exclusive) : rules.titleRules;
  let track = usable.find((r) => r.pattern.test(core))?.track ?? usable.find((r) => r.pattern.test(whole))?.track;
  for (const p of rules.promotions) if (track === p.from && p.pattern.test(core)) track = p.to;
  return track;
}

const TERM_AREAS = new WeakMap<TechDictionary, Map<string, string>>();
/** dictionary term name -> its catalog area, built once per dictionary */
function termArea(dictionary: TechDictionary): Map<string, string> {
  let areas = TERM_AREAS.get(dictionary);
  if (!areas) TERM_AREAS.set(dictionary, (areas = new Map(dictionary.terms.map((t) => [plain(t.nome), t.area]))));
  return areas;
}

/** The job's track: title rules; for a vague title, the catalog area most of its stack belongs to (2 terms or
 * more); then the generic title rules; otherwise the fallback track. */
export function jobTrack(job: Pick<Vaga, "titulo" | "requisitos">, rules: TrackRules, dictionary: TechDictionary): string {
  const byTitle = titleTrack(job.titulo ?? "", rules);
  if (byTitle) return byTitle;
  const votes = new Map<string, number>();
  const areas = termArea(dictionary);
  for (const term of tecnologiasEm(`${job.titulo ?? ""}. ${job.requisitos ?? ""}`, dictionary)) {
    const track = rules.areaTrack.get(areas.get(plain(term)) ?? "");
    if (track) votes.set(track, (votes.get(track) ?? 0) + 1);
  }
  const [best] = [...votes.entries()].sort((a, b) => b[1] - a[1]);
  if (best && best[1] >= 2) return best[0];
  const [whole] = normalize(job.titulo ?? "");
  return rules.genericRules.find((r) => r.pattern.test(whole))?.track ?? rules.fallback;
}

/** Reads the five tables with the signed-in user's session (they are readable by any signed-in user). */
export async function loadTrackRules(supabase: SupabaseClient): Promise<TrackRules> {
  const [tracks, rules, promotions, settings] = await Promise.all([
    supabase.from("tracks").select("id, label, catalog_area, is_fallback"),
    supabase.from("track_rules").select("track_id, position, kind, exclusive, pattern"),
    supabase.from("track_promotions").select("from_track_id, to_track_id, pattern"),
    supabase.from("track_settings").select("key, value"),
  ]);
  const error = tracks.error ?? rules.error ?? promotions.error ?? settings.error;
  if (error) throw new Error(`track rules: ${error.message}`);
  return buildTrackRules({
    tracks: tracks.data as TrackRow[],
    rules: rules.data as TrackRuleRow[],
    promotions: promotions.data as TrackPromotionRow[],
    settings: settings.data as TrackSettingRow[],
  });
}
