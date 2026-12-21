import type { SupabaseClient } from "@supabase/supabase-js";

/**
 * The technology dictionary the site reads raw text and jobs with: the catalog tables (areas and their ATS
 * keywords, technology synonyms, implied skills, case-sensitive terms; supabase/migrations/
 * 20261218100000_catalog_tables.sql), the same rows the backend matches jobs against
 * (api/app/modules/rules/catalog.py). Built the way the backend builds its vocabulary, so both name a technology
 * the same way. Loaded on the server, once per request, and passed to the engines that need it.
 */

/** One technology: its display name, the catalog area it belongs to ("" when none) and every surface form. */
export type Term = { nome: string; formas: string[]; area: string };

export type TechDictionary = {
  terms: Term[];
  /** catalog area id -> the area's label, the site's skills group for it */
  areaLabels: Record<string, string>;
  /** lowercase terms that only count written with the same capitalization ("Go", not "go") */
  caseSensitive: ReadonlySet<string>;
};

export type CatalogAreaRow = { id: string; position: number; label: string };
export type AreaKeywordRow = { area_id: string; position: number; keyword: string };
export type SynonymRow = { canonical: string; position: number; form: string };
export type ImplicationRow = { skill: string; implied: string };
export type CaseSensitiveRow = { term: string };
export type TechRows = {
  areas: CatalogAreaRow[];
  keywords: AreaKeywordRow[];
  synonyms: SynonymRow[];
  implications: ImplicationRow[];
  caseSensitive: CaseSensitiveRow[];
};

/** Lowercase, accent-free, single spaces: the backend's text.plain. */
export const plain = (s: string) =>
  s.normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase().replace(/\s+/g, " ").trim();

const byCodePoint = (a: string, b: string) => (a < b ? -1 : a > b ? 1 : 0);

export function buildTechDictionary(rows: TechRows): TechDictionary {
  // synonym groups, the canonical form first (position 1), keyed by every form: the backend's Vocabulary
  const groups = new Map<string, string[]>();
  for (const r of [...rows.synonyms].sort((a, b) => byCodePoint(a.canonical, b.canonical) || a.position - b.position))
    groups.set(r.canonical, [...(groups.get(r.canonical) ?? []), r.form]);
  const groupOf = new Map([...groups.values()].flatMap((g) => g.map((f) => [f, g] as const)));
  const key = (term: string) => groupOf.get(plain(term))?.[0] ?? plain(term);

  const terms = new Map<string, Term>();
  const add = (k: string, nome: string, area: string, form: string) => {
    const t = terms.get(k) ?? { nome, area, formas: [] };
    terms.set(k, t);
    if (!t.formas.some((f) => plain(f) === plain(form))) t.formas.push(form);
  };
  const areas = [...rows.areas].sort((a, b) => a.position - b.position);
  for (const area of areas)
    for (const r of rows.keywords.filter((k) => k.area_id === area.id).sort((a, b) => a.position - b.position))
      add(key(r.keyword), r.keyword, area.id, r.keyword);
  for (const group of groups.values()) for (const form of group) add(group[0], group[0], "", form);
  for (const r of rows.implications) if (!terms.has(r.skill)) add(r.skill, r.skill, "", r.skill);

  return {
    terms: [...terms.values()].sort((a, b) => byCodePoint(key(a.nome), key(b.nome))),
    areaLabels: Object.fromEntries(areas.map((a) => [a.id, a.label])),
    caseSensitive: new Set(rows.caseSensitive.map((r) => r.term)),
  };
}

/** Reads the five tables with the signed-in user's session (they are readable by any signed-in user). */
export async function loadTechDictionary(supabase: SupabaseClient): Promise<TechDictionary> {
  const [areas, keywords, synonyms, implications, caseSensitive] = await Promise.all([
    supabase.from("catalog_areas").select("id, position, label"),
    supabase.from("catalog_area_keywords").select("area_id, position, keyword"),
    supabase.from("technology_synonyms").select("canonical, position, form"),
    supabase.from("technology_implications").select("skill, implied"),
    supabase.from("technology_case_sensitive").select("term"),
  ]);
  const error = areas.error ?? keywords.error ?? synonyms.error ?? implications.error ?? caseSensitive.error;
  if (error) throw new Error(`technology dictionary: ${error.message}`);
  return buildTechDictionary({
    areas: areas.data as CatalogAreaRow[],
    keywords: keywords.data as AreaKeywordRow[],
    synonyms: synonyms.data as SynonymRow[],
    implications: implications.data as ImplicationRow[],
    caseSensitive: caseSensitive.data as CaseSensitiveRow[],
  });
}
