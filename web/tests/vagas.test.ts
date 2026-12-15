import { describe, expect, it } from "vitest";
import type { Vaga } from "@/lib/tipos";
import { contarPorStatus, curriculoEfetivo, dataBr, FILTROS_PADRAO, filtrarVagas, opcoes, sortJobs } from "@/lib/vagas";

function vaga(p: Partial<Vaga>): Vaga {
  return {
    id: 1, perfil_id: "p", coletada_em: "2026-12-15", url: "https://x", titulo: "Engenheiro de Dados",
    empresa: "Itaú", tipo: "Remoto", localizacao: "Brasil", senioridade: "Pleno", atividades: "", requisitos: "Python",
    beneficios: "", salario: "", plano_saude: "Sim", contrato: "CLT", frente: "Engenharia de Dados", origem: "Gupy",
    tipo_fonte: "", idioma: "pt", aderente: true, motivo: "", sobre_mim: "", curriculo: null, curriculo_editado: null,
    curriculo_link: null, status: "Nova", notas: "", ...p,
  };
}

const vagas = [
  vaga({ id: 1 }),
  vaga({ id: 2, titulo: "Backend Go", empresa: "Nubank", tipo: "Híbrido", frente: "Backend", plano_saude: "Não informado", status: "Candidatei" }),
  vaga({ id: 3, titulo: "Vendedor", status: "Não aderente" }),
  vaga({ id: 4, titulo: "Analista", status: "Descartada", frente: "" }),
];

describe("filtrarVagas", () => {
  it("Ativas esconde descartadas, encerradas e não aderentes", () => {
    expect(filtrarVagas(vagas, FILTROS_PADRAO).map((v) => v.id)).toEqual([1, 2]);
  });
  it("Todas mostra tudo; um status específico só ele", () => {
    expect(filtrarVagas(vagas, { ...FILTROS_PADRAO, status: "Todas" })).toHaveLength(4);
    expect(filtrarVagas(vagas, { ...FILTROS_PADRAO, status: "Não aderente" }).map((v) => v.id)).toEqual([3]);
  });
  it("texto ignora acento e caixa e exige todos os termos", () => {
    expect(filtrarVagas(vagas, { ...FILTROS_PADRAO, texto: "itau PYTHON" }).map((v) => v.id)).toEqual([1]);
    expect(filtrarVagas(vagas, { ...FILTROS_PADRAO, texto: "itaú cobol" })).toEqual([]);
  });
  it("modalidade, frente e plano de saúde", () => {
    expect(filtrarVagas(vagas, { ...FILTROS_PADRAO, tipo: "Híbrido" }).map((v) => v.id)).toEqual([2]);
    expect(filtrarVagas(vagas, { ...FILTROS_PADRAO, frente: "Backend" }).map((v) => v.id)).toEqual([2]);
    expect(filtrarVagas(vagas, { ...FILTROS_PADRAO, quero: ["saude"] }).map((v) => v.id)).toEqual([1]);
  });
});

describe("auxiliares", () => {
  it("opcoes devolve valores distintos ordenados, sem vazios", () => {
    expect(opcoes(vagas, "frente")).toEqual(["Backend", "Engenharia de Dados"]);
    expect(opcoes(vagas, "tipo")).toEqual(["Híbrido", "Remoto"]);
  });
  it("contarPorStatus", () => {
    expect(contarPorStatus(vagas)).toEqual({ Nova: 1, Candidatei: 1, "Não aderente": 1, Descartada: 1 });
  });
  it("curriculoEfetivo prefere o editado", () => {
    const a = { nome: "A" } as never;
    const b = { nome: "B" } as never;
    expect(curriculoEfetivo({ curriculo: a, curriculo_editado: null })).toBe(a);
    expect(curriculoEfetivo({ curriculo: a, curriculo_editado: b })).toBe(b);
    expect(curriculoEfetivo({ curriculo: null, curriculo_editado: null })).toBeNull();
  });
  it("dataBr não sofre com fuso horário", () => {
    expect(dataBr("2026-12-15")).toBe("15/12/2026");
    expect(dataBr("2026-12-01T23:30:00-03:00")).toBe("01/12/2026");
    expect(dataBr("lixo")).toBe("lixo");
  });
});

describe("sortJobs", () => {
  const a = vaga({ id: 1, coletada_em: "2026-12-10", empresa: "Zeta", titulo: "B", salario: "" });
  const b = vaga({ id: 2, coletada_em: "2026-12-15", empresa: "alfa", titulo: "a", salario: "R$ 9 mil", beneficios: "VR, odonto, PLR", plano_saude: "Não" });
  const c = vaga({ id: 3, coletada_em: "2026-12-15", empresa: "Beta", titulo: "C", salario: "Não informado" });
  it("orders by each option, ties by most recent", () => {
    expect(sortJobs([a, b, c], "recentes").map((v) => v.id)).toEqual([3, 2, 1]);
    expect(sortJobs([a, b, c], "antigas").map((v) => v.id)).toEqual([1, 2, 3]);
    expect(sortJobs([a, b, c], "empresa").map((v) => v.id)).toEqual([2, 3, 1]);
    expect(sortJobs([a, b, c], "titulo").map((v) => v.id)).toEqual([2, 1, 3]);
    expect(sortJobs([a, b, c], "beneficios")[0].id).toBe(2);
    expect(sortJobs([a, b, c], "salario").map((v) => v.id)).toEqual([2, 3, 1]);
  });
});
