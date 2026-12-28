/** The track rules as the API gives and takes them (api/app/modules/rules/editing.py), and the edits of the screen. */
export type Track = { id: string; label: string; is_fallback: boolean };
export type TitleRule = { track_id: string; kind: "title" | "generic"; exclusive: boolean; pattern: string };
export type Neighbor = { track_id: string; neighbor_id: string; closeness: "serves" | "related" };
export type Promotion = { from_track_id: string; to_track_id: string; pattern: string };
export type TrackRulesDraft = {
  tracks: Track[];
  rules: TitleRule[];
  neighbors: Neighbor[];
  promotions: Promotion[];
  tech_role_pattern: string;
  related_penalty: number;
};
export type TrackRuleSet = { version: string; draft: TrackRulesDraft };
export type TrackRulesCheck = {
  compared: number;
  changed: number;
  changes: { title: string; company: string; before: string; after: string }[];
  title_track: string | null;
};

const replaceAt = <T>(list: T[], at: number, change: Partial<T>) => list.map((x, i) => (i === at ? { ...x, ...change } : x));
const without = <T>(list: T[], at: number) => list.filter((_, i) => i !== at);

export const editRule = (d: TrackRulesDraft, at: number, change: Partial<TitleRule>): TrackRulesDraft => ({ ...d, rules: replaceAt(d.rules, at, change) });
export const removeRule = (d: TrackRulesDraft, at: number): TrackRulesDraft => ({ ...d, rules: without(d.rules, at) });

/** Moves a rule one place; the first rule that matches a title wins. */
export function moveRule(d: TrackRulesDraft, at: number, step: -1 | 1): TrackRulesDraft {
  const rules = [...d.rules];
  [rules[at], rules[at + step]] = [rules[at + step], rules[at]];
  return { ...d, rules };
}

/** A new, empty rule is the last one tried before the "generic" rules, which stay at the end. */
export function addRule(d: TrackRulesDraft, track_id: string): TrackRulesDraft {
  const generic = d.rules.findIndex((r) => r.kind === "generic");
  const at = generic < 0 ? d.rules.length : generic;
  return { ...d, rules: [...d.rules.slice(0, at), { track_id, kind: "title", exclusive: false, pattern: "" }, ...d.rules.slice(at)] };
}

export const renameTrack = (d: TrackRulesDraft, id: string, label: string): TrackRulesDraft => ({
  ...d,
  tracks: d.tracks.map((t) => (t.id === id ? { ...t, label } : t)),
});

export function addTrack(d: TrackRulesDraft, label: string): TrackRulesDraft {
  let n = d.tracks.length + 1;
  while (d.tracks.some((t) => t.id === `track_${n}`)) n++;
  return { ...d, tracks: [...d.tracks, { id: `track_${n}`, label, is_fallback: false }] };
}

/** An area leaves with everything that names it. */
export const removeTrack = (d: TrackRulesDraft, id: string): TrackRulesDraft => ({
  ...d,
  tracks: d.tracks.filter((t) => t.id !== id),
  rules: d.rules.filter((r) => r.track_id !== id),
  neighbors: d.neighbors.filter((n) => n.track_id !== id && n.neighbor_id !== id),
  promotions: d.promotions.filter((p) => p.from_track_id !== id && p.to_track_id !== id),
});

export const closenessOf = (d: TrackRulesDraft, track_id: string, neighbor_id: string) =>
  d.neighbors.find((n) => n.track_id === track_id && n.neighbor_id === neighbor_id)?.closeness;

const NEXT = { none: "serves", serves: "related", related: undefined } as const;

/** One click goes around: not linked, serves, near, not linked. */
export function cycleNeighbor(d: TrackRulesDraft, track_id: string, neighbor_id: string): TrackRulesDraft {
  const closeness = NEXT[closenessOf(d, track_id, neighbor_id) ?? "none"];
  const others = d.neighbors.filter((n) => n.track_id !== track_id || n.neighbor_id !== neighbor_id);
  return { ...d, neighbors: closeness ? [...others, { track_id, neighbor_id, closeness }] : others };
}

export const editPromotion = (d: TrackRulesDraft, at: number, pattern: string): TrackRulesDraft => ({ ...d, promotions: replaceAt(d.promotions, at, { pattern }) });
export const removePromotion = (d: TrackRulesDraft, at: number): TrackRulesDraft => ({ ...d, promotions: without(d.promotions, at) });
export const addPromotion = (d: TrackRulesDraft, from_track_id: string, to_track_id: string): TrackRulesDraft => ({
  ...d,
  promotions: [...d.promotions, { from_track_id, to_track_id, pattern: "" }],
});
