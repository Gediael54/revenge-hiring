/** The technologies and areas as the API gives and takes them (api/app/modules/rules/catalog_editing.py), and as the
 * screen edits them: each list is a text with one item per line. */
type AreaBase = { id: string; label: string; description: string; track_group: string; resume_label_pt: string; resume_label_en: string };
type AreaLists<T> = { titles: T; keywords: T; search_terms: T };

export type CatalogArea = AreaBase & AreaLists<string[]>;
export type Catalog = { areas: CatalogArea[]; synonyms: string[][]; implications: { skill: string; implied: string[] }[]; case_sensitive: string[] };
export type CatalogSet = { version: string; draft: Catalog; groups: string[] };
export type CatalogCheck = {
  compared: number;
  changed: number;
  changes: { title: string; company: string; before: string; after: string; gained: string[]; lost: string[] }[];
};

export type AreaForm = AreaBase & AreaLists<string>;
export type CatalogForm = { areas: AreaForm[]; synonyms: string; implications: string; case_sensitive: string };

const text = (lines: string[]) => lines.join("\n");
const lines = (value: string) => value.split("\n").filter((line) => line.trim());
const names = (line: string) => line.split(",").map((name) => name.trim()).filter(Boolean);

export const toForm = (c: Catalog): CatalogForm => ({
  areas: c.areas.map((a) => ({ ...a, titles: text(a.titles), keywords: text(a.keywords), search_terms: text(a.search_terms) })),
  synonyms: text(c.synonyms.map((group) => group.join(", "))),
  implications: text(c.implications.map((i) => `${i.skill}: ${i.implied.join(", ")}`)),
  case_sensitive: text(c.case_sensitive),
});

export const toCatalog = (f: CatalogForm): Catalog => ({
  areas: f.areas.map((a) => ({ ...a, titles: lines(a.titles), keywords: lines(a.keywords), search_terms: lines(a.search_terms) })),
  synonyms: lines(f.synonyms).map(names),
  // "github actions: ci/cd"; without the colon nothing is implied, and the API says which line is incomplete
  implications: lines(f.implications).map((line) => {
    const [skill, ...implied] = line.split(":");
    return { skill: skill.trim(), implied: names(implied.join(":")) };
  }),
  case_sensitive: lines(f.case_sensitive),
});

export const count = (value: string) => lines(value).length;

export const editArea = (f: CatalogForm, id: string, change: Partial<AreaForm>): CatalogForm => ({
  ...f,
  areas: f.areas.map((a) => (a.id === id ? { ...a, ...change } : a)),
});
export const removeArea = (f: CatalogForm, id: string): CatalogForm => ({ ...f, areas: f.areas.filter((a) => a.id !== id) });

/** A new area starts in the first group, with its own name in the resume. */
export function addArea(f: CatalogForm, label: string, track_group: string): CatalogForm {
  let n = f.areas.length + 1;
  while (f.areas.some((a) => a.id === `area_${n}`)) n++;
  const area = { id: `area_${n}`, label, description: "", track_group, resume_label_pt: label, resume_label_en: label, titles: "", keywords: "", search_terms: "" };
  return { ...f, areas: [...f.areas, area] };
}
