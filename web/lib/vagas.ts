import type { Curriculo, FacetKey, Status, Vaga } from "./tipos";

/**
 * What is marked on the jobs screen. The API filters, sorts, counts and pages (GET /jobs); here are only the
 * choices, their names on the screen and how they are sent.
 */
export type JobFilters = Record<Exclude<FacetKey, "published">, string[]> & {
  text: string;
  /** "active": every status that still asks for something (the API knows which) */
  status: Status | "active";
  /** the marked companies are the only ones shown, or the ones hidden */
  company_mode: "only" | "hide";
  /** collected in the last N days; "0": any date */
  published: string;
};

export const NO_FILTERS: JobFilters = {
  text: "",
  status: "active",
  track: [],
  stack: [],
  level: [],
  work_mode: [],
  salary_band: [],
  contract: [],
  benefit: [],
  company: [],
  company_mode: "only",
  platform: [],
  published: "0",
};

/** The list filters, in the order of the filter bar. */
export const FACETS = [
  { key: "track", label: "Frente" },
  { key: "stack", label: "Stack" },
  { key: "level", label: "Senioridade" },
  { key: "work_mode", label: "Modalidade" },
  { key: "salary_band", label: "Salário" },
  { key: "contract", label: "Contrato" },
  { key: "benefit", label: "Benefícios" },
  { key: "company", label: "Empresa" },
  { key: "platform", label: "Plataforma" },
] as const;

export const SORTS = {
  recent: "Mais recentes",
  oldest: "Mais antigas",
  company: "Empresa (A–Z)",
  title: "Cargo (A–Z)",
  benefits: "Mais benefícios",
  salary: "Salário informado primeiro",
} as const;
export type Sort = keyof typeof SORTS;

const PUBLISHED: Record<string, string> = { "0": "Qualquer data", "1": "Últimas 24 horas", "7": "Última semana", "30": "Último mês" };
/** The API sends each window of "Publicada" in days. */
export const publishedLabel = (days: string) => PUBLISHED[days] ?? `Últimos ${days} dias`;

/** The query string of GET /jobs; what is at its default is left out. `limit`: 0 for the first page. */
export function listQuery(f: JobFilters, sort: Sort = "recent", limit = 0): string {
  const q = new URLSearchParams();
  if (f.text.trim()) q.set("q", f.text.trim());
  if (f.status !== "active") q.set("status", f.status);
  for (const { key } of FACETS) for (const v of f[key]) q.append(key, v);
  if (f.company.length && f.company_mode === "hide") q.set("company_mode", "hide");
  if (f.published !== "0") q.set("published", f.published);
  if (sort !== "recent") q.set("sort", sort);
  if (limit) q.set("limit", String(limit));
  return q.toString();
}

/** How many filter choices are on, for "Todos os filtros · N". */
export function activeCount(f: JobFilters): number {
  return FACETS.reduce((n, x) => n + f[x.key].length, 0) + (f.published !== "0" ? 1 : 0) + (f.text ? 1 : 0) + (f.status !== "active" ? 1 : 0);
}

/** O currículo que vale: o editado pela pessoa, senão o gerado pelo robô. */
export function curriculoEfetivo(v: Pick<Vaga, "curriculo" | "curriculo_editado">): Curriculo | null {
  return v.curriculo_editado ?? v.curriculo;
}

/** "2026-12-15" -> "15/12/2026" sem passar por fuso horário. */
export function dataBr(iso: string): string {
  const [a, m, d] = iso.slice(0, 10).split("-");
  return a && m && d ? `${d}/${m}/${a}` : iso;
}
