import { beneficiosDaVaga, type TipoBeneficio } from "./beneficios";
import { analisar, casa } from "./busca";
import { frenteDaVaga } from "./frentes";
import { tecnologiasEm, termosDoDicionario } from "./organizar";
import type { Curriculo, Status, Vaga } from "./tipos";

export type Filtros = {
  texto: string;
  status: Status | "Ativas" | "Todas";
  tipo: string; // "" = qualquer
  frente: string;
  /** benefícios que a vaga precisa ter, todos (ids de lib/beneficios) */
  quero: TipoBeneficio[];
  /** hiring platform ("Gupy", "LinkedIn"…), from plataforma() */
  plataforma: string;
  /** seniority level, from niveis() */
  nivel: string;
  /** technologies the job must ask for, all of them (from stackDaVaga) */
  stack: string[];
  /** companies picked in the filter; empresasModo says whether to show only them or hide them */
  empresas: string[];
  empresasModo: "so" | "sem";
};

export const FILTROS_PADRAO: Filtros = {
  texto: "",
  status: "Ativas",
  tipo: "",
  frente: "",
  quero: [],
  plataforma: "",
  nivel: "",
  stack: [],
  empresas: [],
  empresasModo: "so",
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

export function filtrarVagas(vagas: Vaga[], f: Filtros): Vaga[] {
  const consulta = analisar(f.texto); // busca com operadores: AND, OR, -termo, "frase", campo:valor
  return vagas.filter((v) => {
    if (f.status === "Ativas" && INATIVAS.includes(v.status)) return false;
    if (f.status !== "Ativas" && f.status !== "Todas" && v.status !== f.status) return false;
    if (f.tipo && v.tipo !== f.tipo) return false;
    if (f.frente && frenteDaVaga(v) !== f.frente) return false;
    if (f.empresas.length) {
      const marcada = f.empresas.includes(empresaDe(v));
      if (f.empresasModo === "so" ? !marcada : marcada) return false;
    }
    if (f.plataforma && plataforma(v) !== f.plataforma) return false;
    if (f.nivel && !niveis(v).includes(f.nivel)) return false;
    if (f.stack.length) {
      const tem = new Set(stackDaVaga(v).map(chaveStack));
      if (!f.stack.every((t) => tem.has(chaveStack(t)))) return false;
    }
    if (f.quero.length) {
      const tem = beneficiosDaVaga(v);
      if (!f.quero.every((b) => tem.includes(b))) return false;
    }
    return casa(consulta, v);
  });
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

/** Valores distintos de um campo, para montar os seletores de filtro. */
export function opcoes(vagas: Vaga[], campo: "tipo"): string[] {
  return [...new Set(vagas.map((v) => v[campo]).filter(Boolean))].sort((a, b) =>
    a.localeCompare(b, "pt-BR"),
  );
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
