import { nivelBeneficios, type TipoBeneficio } from "./beneficios";
import { analisar, casa } from "./busca";
import type { Curriculo, Status, Vaga } from "./tipos";

export type Filtros = {
  texto: string;
  status: Status | "Ativas" | "Todas";
  tipo: string; // "" = qualquer
  frente: string;
  /** "" qualquer · "1" "2" "3" = nível mínimo · "0" = só as que não informam benefícios */
  beneficios: "" | "0" | "1" | "2" | "3";
  /** benefícios que a vaga precisa ter, todos (ids de lib/beneficios) */
  quero: TipoBeneficio[];
};

export const FILTROS_PADRAO: Filtros = {
  texto: "",
  status: "Ativas",
  tipo: "",
  frente: "",
  beneficios: "",
  quero: [],
};

/** "Ativas" = tudo que ainda pede ação: esconde descartadas, encerradas e não aderentes. */
const INATIVAS: Status[] = ["Encerrada", "Descartada", "Não aderente"];

export function filtrarVagas(vagas: Vaga[], f: Filtros): Vaga[] {
  const consulta = analisar(f.texto); // busca com operadores: AND, OR, -termo, "frase", campo:valor
  return vagas.filter((v) => {
    if (f.status === "Ativas" && INATIVAS.includes(v.status)) return false;
    if (f.status !== "Ativas" && f.status !== "Todas" && v.status !== f.status) return false;
    if (f.tipo && v.tipo !== f.tipo) return false;
    if (f.frente && v.frente !== f.frente) return false;
    if (f.beneficios || f.quero.length) {
      const { nivel, tem } = nivelBeneficios(v);
      if (f.beneficios && (f.beneficios === "0" ? nivel !== 0 : nivel < Number(f.beneficios))) return false;
      if (!f.quero.every((b) => tem.has(b))) return false;
    }
    return casa(consulta, v);
  });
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
