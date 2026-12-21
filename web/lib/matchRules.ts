/**
 * How the site names the match engine's rules. Data, not logic: it mirrors RULE_LABELS in
 * api/app/modules/matching/decision.py (a test keeps the two in step).
 */
export const RULE_LABELS: Record<string, string> = {
  closed: "vaga encerrada",
  abroad: "exige morar fora",
  affirmative: "vaga afirmativa",
  work_mode: "modalidade",
  city: "cidade",
  salary: "salário",
  unwanted_title: "título que você não quer",
  unwanted_track: "frente que você não quer",
  track: "frente",
  score: "nota baixa",
  match: "aderente",
  related_track: "função próxima",
};

const SHORT = 60;

/** A long text cut at a word, with "…", for a chip. */
export function shorten(text: string, max = SHORT): string {
  const t = text.trim().replace(/\s+/g, " ");
  if (t.length <= max) return t;
  const cut = t.slice(0, max);
  const space = cut.lastIndexOf(" ");
  return `${(space > max / 2 ? cut.slice(0, space) : cut).replace(/[\s,;:.]+$/, "")}…`;
}

type Decided = { match_rule?: string | null; motivo?: string | null };

/**
 * Why a job was discarded, as a chip text: the engine rule's label, or, when Claude decided (no rule), its own
 * reason shortened. Empty when there is nothing to say.
 */
export function discardChip(v: Decided): string {
  const rule = v.match_rule ?? "";
  if (rule) return RULE_LABELS[rule] ?? rule;
  return v.motivo ? shorten(v.motivo) : "";
}

/** A job that matched only because its track is near the wanted ones ("função próxima"). */
export const isRelatedTrack = (v: Decided) => v.match_rule === "related_track";
