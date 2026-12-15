import type { Curriculo, Status, Vaga } from "./tipos";

export type Filtros = {
  texto: string;
  status: Status | "Ativas" | "Todas";
  tipo: string; // "" = qualquer
  frente: string;
  planoSaude: "" | "Sim" | "Não" | "Não informado";
};

export const FILTROS_PADRAO: Filtros = {
  texto: "",
  status: "Ativas",
  tipo: "",
  frente: "",
  planoSaude: "",
};

/** "Ativas" = tudo que ainda pede ação: esconde descartadas, encerradas e não aderentes. */
const INATIVAS: Status[] = ["Encerrada", "Descartada", "Não aderente"];

function semAcento(texto: string): string {
  return texto.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
}

export function filtrarVagas(vagas: Vaga[], f: Filtros): Vaga[] {
  const termos = semAcento(f.texto).split(/\s+/).filter(Boolean);
  return vagas.filter((v) => {
    if (f.status === "Ativas" && INATIVAS.includes(v.status)) return false;
    if (f.status !== "Ativas" && f.status !== "Todas" && v.status !== f.status) return false;
    if (f.tipo && v.tipo !== f.tipo) return false;
    if (f.frente && v.frente !== f.frente) return false;
    if (f.planoSaude && v.plano_saude !== f.planoSaude) return false;
    if (termos.length) {
      const alvo = semAcento(
        [v.titulo, v.empresa, v.localizacao, v.requisitos, v.origem, v.senioridade].join(" "),
      );
      if (!termos.every((t) => alvo.includes(t))) return false;
    }
    return true;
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
