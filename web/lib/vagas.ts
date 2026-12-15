import { beneficiosDaVaga, type TipoBeneficio } from "./beneficios";
import { analisar, casa } from "./busca";
import type { Curriculo, Status, Vaga } from "./tipos";

export type Filtros = {
  texto: string;
  status: Status | "Ativas" | "Todas";
  tipo: string; // "" = qualquer
  frente: string;
  /** benefícios que a vaga precisa ter, todos (ids de lib/beneficios) */
  quero: TipoBeneficio[];
};

export const FILTROS_PADRAO: Filtros = {
  texto: "",
  status: "Ativas",
  tipo: "",
  frente: "",
  quero: [],
};

/** "Ativas" = tudo que ainda pede ação: esconde descartadas, encerradas e não aderentes. */
const INATIVAS: Status[] = ["Encerrada", "Descartada", "Não aderente", "Arquivada"];

export function filtrarVagas(vagas: Vaga[], f: Filtros): Vaga[] {
  const consulta = analisar(f.texto); // busca com operadores: AND, OR, -termo, "frase", campo:valor
  return vagas.filter((v) => {
    if (f.status === "Ativas" && INATIVAS.includes(v.status)) return false;
    if (f.status !== "Ativas" && f.status !== "Todas" && v.status !== f.status) return false;
    if (f.tipo && v.tipo !== f.tipo) return false;
    if (f.frente && v.frente !== f.frente) return false;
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
export function opcoes(vagas: Vaga[], campo: "tipo" | "frente"): string[] {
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
