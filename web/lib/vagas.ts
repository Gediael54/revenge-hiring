import { beneficiosDaVaga, type TipoBeneficio } from "./beneficios";
import { analisar, casa } from "./busca";
import { contractTypes, salaryBand, workMode } from "./jobFields";
import { tecnologiasEm, termosDoDicionario } from "./organizar";
import type { Curriculo, Status, Vaga } from "./tipos";

export type Filtros = {
  texto: string;
  status: Status | "Ativas" | "Todas";
  /** each list below is "any of the marked", except stack and quero, which the job must have all of */
  frente: string[];
  /** technologies the job must ask for, all of them (from stackDaVaga) */
  stack: string[];
  /** seniority levels, from niveis() */
  nivel: string[];
  /** work modes, from workMode() (lib/jobFields) */
  modalidade: string[];
  /** salary bands, from salaryBand() */
  salario: string[];
  /** contract types, from contractTypes() */
  contrato: string[];
  /** benefits the job must have, all of them (ids of lib/beneficios) */
  quero: TipoBeneficio[];
  /** companies picked in the filter; empresasModo says whether to show only them or hide them */
  empresas: string[];
  empresasModo: "so" | "sem";
  /** hiring platforms ("Gupy", "LinkedIn"…), from plataforma() */
  plataforma: string[];
  /** collected in the last N days ("" = any date); one of PUBLISHED */
  publicada: string;
};

export const FILTROS_PADRAO: Filtros = {
  texto: "",
  status: "Ativas",
  frente: [],
  stack: [],
  nivel: [],
  modalidade: [],
  salario: [],
  contrato: [],
  quero: [],
  empresas: [],
  empresasModo: "so",
  plataforma: [],
  publicada: "",
};

/** Hiring platform of a job: "Gupy (Itaú Unibanco)" -> "Gupy"; a company's own site or portal grouped as one. */
export function plataforma(v: Pick<Vaga, "origem">): string {
  const o = (v.origem ?? "").replace(/\s*\(.*\)\s*$/, "").trim();
  if (!o) return "Não informada";
  if (/^portal\b/i.test(o)) return "Portal da empresa";
  if (/^p[aá]gina de carreiras/i.test(o)) return "Página de carreiras";
  if (/^linkedin/i.test(o)) return "LinkedIn";
  return o;
}

export const NIVEIS = ["Estágio", "Júnior", "Pleno", "Sênior", "Especialista", "Liderança"] as const;
const REGRAS_NIVEL: [(typeof NIVEIS)[number], RegExp][] = [
  ["Estágio", /est[aá]gi|intern/i],
  ["Júnior", /j[uú]nior|\bjr\b|entry|associate/i],
  ["Pleno", /pleno|\bpl\b|mid|intermedi/i],
  ["Sênior", /s[eê]nior|\bsr\b/i],
  ["Especialista", /especialista|specialist|staff|principal|expert/i],
  ["Liderança", /lead|l[ií]der|head|coordena|gerente|manager/i],
];
/** Seniority levels a job states: "Sênior (Tech Lead)" -> Sênior and Liderança; nothing stated -> "Não informado". */
export function niveis(v: Pick<Vaga, "senioridade">): string[] {
  const achados = REGRAS_NIVEL.filter(([, r]) => r.test(v.senioridade ?? "")).map(([n]) => n);
  return achados.length ? achados : ["Não informado"];
}

/** Company name as shown in the filter: trimmed, empty as "Não informada". */
export const empresaDe = (v: Pick<Vaga, "empresa">) => (v.empresa ?? "").trim() || "Não informada";

const STACK = new Map<number, string[]>();
/** Technologies the job asks for (title and requirements), with the dictionary the resume engine uses. Cached. */
export function stackDaVaga(v: Pick<Vaga, "id" | "titulo" | "requisitos">): string[] {
  const pronto = STACK.get(v.id);
  if (pronto) return pronto;
  const achadas = tecnologiasEm(`${v.titulo ?? ""}. ${v.requisitos ?? ""}`, termosDoDicionario());
  STACK.set(v.id, achadas);
  return achadas;
}
const chaveStack = (t: string) => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

/** The options of a filter over the current jobs, with how many jobs each has, most common first. */
export function contagem(vagas: Vaga[], valores: (v: Vaga) => string[]): { valor: string; n: number }[] {
  const c = new Map<string, { valor: string; n: number }>();
  for (const v of vagas)
    for (const x of new Set(valores(v))) {
      const k = chaveStack(x);
      const atual = c.get(k) ?? { valor: x, n: 0 };
      atual.n++;
      c.set(k, atual);
    }
  return [...c.values()].sort((a, b) => b.n - a.n || a.valor.localeCompare(b.valor, "pt-BR"));
}

/** "Ativas" = tudo que ainda pede ação: esconde descartadas, encerradas e não aderentes. */
const INATIVAS: Status[] = ["Encerrada", "Descartada", "Não aderente", "Arquivada"];

/** The list filters of the jobs screen, in the order of the filter bar. */
export const FACETS = [
  { key: "frente", label: "Frente", values: (v: Vaga) => [v.track || "Não informada"] },
  { key: "stack", label: "Stack", values: (v: Vaga) => stackDaVaga(v), all: true },
  { key: "nivel", label: "Senioridade", values: niveis },
  { key: "modalidade", label: "Modalidade", values: (v: Vaga) => [workMode(v.tipo)] },
  { key: "salario", label: "Salário", values: (v: Vaga) => [salaryBand(v.salario)] },
  { key: "contrato", label: "Contrato", values: (v: Vaga) => contractTypes(v.contrato) },
  { key: "quero", label: "Benefícios", values: (v: Vaga) => beneficiosDaVaga(v), all: true },
  { key: "empresas", label: "Empresa", values: (v: Vaga) => [empresaDe(v)] },
  { key: "plataforma", label: "Plataforma", values: (v: Vaga) => [plataforma(v)] },
] as const;
export type FacetKey = (typeof FACETS)[number]["key"];

/** "Publicada": collected within the last N days. */
export const PUBLISHED = [
  { value: "", label: "Qualquer data" },
  { value: "1", label: "Últimas 24 horas" },
  { value: "3", label: "Últimos 3 dias" },
  { value: "7", label: "Última semana" },
  { value: "30", label: "Último mês" },
] as const;
const DAY = 86_400_000;

/**
 * Jobs that pass every filter. `skip` leaves one filter out: the count next to each option of a filter is taken
 * over the jobs that pass all the others.
 */
export function filtrarVagas(vagas: Vaga[], f: Filtros, { skip, now = Date.now() }: { skip?: FacetKey | "publicada"; now?: number } = {}): Vaga[] {
  const consulta = analisar(f.texto); // busca com operadores: AND, OR, -termo, "frase", campo:valor
  const facets = FACETS.filter((x) => x.key !== skip && f[x.key].length).map((x) => ({
    ...x,
    wanted: (f[x.key] as string[]).map(chaveStack),
  }));
  const since = f.publicada && skip !== "publicada" ? now - Number(f.publicada) * DAY : null;
  return vagas.filter((v) => {
    if (f.status === "Ativas" && INATIVAS.includes(v.status)) return false;
    if (f.status !== "Ativas" && f.status !== "Todas" && v.status !== f.status) return false;
    for (const x of facets) {
      const has = new Set(x.values(v).map(chaveStack));
      const hit = "all" in x ? x.wanted.every((w) => has.has(w)) : x.wanted.some((w) => has.has(w));
      // companies can be a list to hide instead of a list to keep
      if (x.key === "empresas" && f.empresasModo === "sem" ? hit : !hit) return false;
    }
    if (since !== null && Date.parse(v.coletada_em) < since) return false;
    return casa(consulta, v);
  });
}

/** How many jobs each option of a filter would show, with the other filters as they are. */
export function facetCounts(vagas: Vaga[], f: Filtros, key: FacetKey | "publicada", now = Date.now()): Map<string, number> {
  const rest = filtrarVagas(vagas, f, { skip: key, now });
  if (key === "publicada")
    return new Map(PUBLISHED.map((p) => [p.value, filtrarVagas(rest, { ...FILTROS_PADRAO, status: "Todas", publicada: p.value }, { now }).length]));
  const facet = FACETS.find((x) => x.key === key)!;
  return new Map(contagem(rest, facet.values).map((x) => [chaveStack(x.valor), x.n]));
}

/** Key under which facetCounts counts an option ("Python" and "python" are one). */
export const optionKey = chaveStack;

/** How many filter choices are on, for "Todos os filtros · N". */
export function activeCount(f: Filtros): number {
  return FACETS.reduce((n, x) => n + f[x.key].length, 0) + (f.publicada ? 1 : 0) + (f.texto ? 1 : 0) + (f.status !== "Ativas" ? 1 : 0);
}

export const ORDENS = {
  recentes: "Mais recentes",
  antigas: "Mais antigas",
  empresa: "Empresa (A–Z)",
  titulo: "Cargo (A–Z)",
  beneficios: "Mais benefícios",
  salario: "Salário informado primeiro",
} as const;
export type Ordem = keyof typeof ORDENS;

/** Sorts a copy of the list; ties keep the most recent first. */
export function sortJobs(vagas: Vaga[], ordem: Ordem): Vaga[] {
  const recent = (a: Vaga, b: Vaga) => b.coletada_em.localeCompare(a.coletada_em) || b.id - a.id;
  const text = (x: string, y: string) => x.localeCompare(y, "pt-BR", { sensitivity: "base" });
  const hasSalary = (v: Vaga) => (v.salario && v.salario !== "Não informado" ? 1 : 0);
  const comparators: Record<Ordem, (a: Vaga, b: Vaga) => number> = {
    recentes: recent,
    antigas: (a, b) => -recent(a, b),
    empresa: (a, b) => text(a.empresa, b.empresa) || recent(a, b),
    titulo: (a, b) => text(a.titulo, b.titulo) || recent(a, b),
    beneficios: (a, b) => beneficiosDaVaga(b).length - beneficiosDaVaga(a).length || recent(a, b),
    salario: (a, b) => hasSalary(b) - hasSalary(a) || recent(a, b),
  };
  return [...vagas].sort(comparators[ordem]);
}

export function contarPorStatus(vagas: Vaga[]): Record<string, number> {
  const c: Record<string, number> = {};
  for (const v of vagas) c[v.status] = (c[v.status] ?? 0) + 1;
  return c;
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
