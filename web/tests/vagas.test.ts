import { describe, expect, it } from "vitest";
import type { Vaga } from "@/lib/tipos";
import { labeled } from "./support/apiJob";
import { activeCount, contarPorStatus, curriculoEfetivo, dataBr, facetCounts, FILTROS_PADRAO, filtrarVagas, sortJobs } from "@/lib/vagas";

// as GET /jobs answers it: with the labels the API computes
function vaga(p: Partial<Vaga>): Vaga {
  return labeled({
    id: 1, perfil_id: "p", coletada_em: "2026-12-15", url: "https://x", titulo: "Engenheiro de Dados",
    empresa: "Itaú", tipo: "Remoto", localizacao: "Brasil", senioridade: "Pleno", atividades: "", requisitos: "Python",
    beneficios: "", salario: "", plano_saude: "Sim", contrato: "CLT", frente: "Engenharia de Dados", track: "Engenharia de Dados", origem: "Gupy",
    tipo_fonte: "", idioma: "pt", aderente: true, motivo: "", sobre_mim: "", curriculo: null, curriculo_editado: null,
    curriculo_link: null, status: "Nova", notas: "", ...p,
  });
}

const vagas = [
  vaga({ id: 1 }),
  vaga({ id: 2, titulo: "Backend Go", empresa: "Nubank", tipo: "Híbrido", frente: "Backend", track: "Backend", plano_saude: "Não informado", status: "Candidatei" }),
  vaga({ id: 3, titulo: "Vendedor", status: "Não aderente" }),
  vaga({ id: 4, titulo: "Analista", status: "Descartada", frente: "", track: "Outras áreas" }),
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
  it("work mode, track and health plan", () => {
    expect(filtrarVagas(vagas, { ...FILTROS_PADRAO, modalidade: ["Híbrido"] }).map((v) => v.id)).toEqual([2]);
    expect(filtrarVagas(vagas, { ...FILTROS_PADRAO, frente: ["Backend"] }).map((v) => v.id)).toEqual([2]);
    expect(filtrarVagas(vagas, { ...FILTROS_PADRAO, quero: ["saude"] }).map((v) => v.id)).toEqual([1]);
  });
  it("a list filter keeps the jobs with any of the marked options", () => {
    expect(filtrarVagas(vagas, { ...FILTROS_PADRAO, modalidade: ["Híbrido", "Remoto"] }).map((v) => v.id)).toEqual([1, 2]);
    expect(filtrarVagas(vagas, { ...FILTROS_PADRAO, status: "Todas", frente: ["Outras áreas"] }).map((v) => v.id)).toEqual([4]);
  });
  it("work mode, contract and salary band, as the API labels them", () => {
    const raw = [
      vaga({ id: 1, tipo: "100% Remoto (CLT)", contrato: "CLT ou PJ", salario: "R$ 9.000 a R$ 12.000" }),
      vaga({ id: 2, tipo: "", contrato: "", salario: "" }),
    ];
    const ids = (f: Partial<typeof FILTROS_PADRAO>) => filtrarVagas(raw, { ...FILTROS_PADRAO, ...f }).map((v) => v.id);
    expect(ids({ modalidade: ["Remoto"] })).toEqual([1]);
    expect(ids({ modalidade: ["Não informado"] })).toEqual([2]);
    expect(ids({ contrato: ["PJ"] })).toEqual([1]);
    expect(ids({ contrato: ["Não informado"] })).toEqual([2]);
    expect(ids({ salario: ["R$ 10 a 15 mil"] })).toEqual([1]);
    expect(ids({ salario: ["Não informado"] })).toEqual([2]);
  });
  it("published within the last N days", () => {
    const now = Date.parse("2026-12-16T12:00:00Z");
    const recent = [vaga({ id: 1, coletada_em: "2026-12-16T08:00:00Z" }), vaga({ id: 2, coletada_em: "2026-12-12T08:00:00Z" })];
    expect(filtrarVagas(recent, { ...FILTROS_PADRAO, publicada: "1" }, { now }).map((v) => v.id)).toEqual([1]);
    expect(filtrarVagas(recent, { ...FILTROS_PADRAO, publicada: "7" }, { now }).map((v) => v.id)).toEqual([1, 2]);
    expect(filtrarVagas(recent, { ...FILTROS_PADRAO, publicada: "1" }, { now, skip: "publicada" })).toHaveLength(2);
    expect(filtrarVagas([vaga({ coletada_em: "2020-01-01" })], { ...FILTROS_PADRAO, publicada: "30" })).toEqual([]); // "now" is today
  });
});

describe("facetCounts and activeCount", () => {
  it("counts each option over the jobs that pass the other filters", () => {
    const f = { ...FILTROS_PADRAO, modalidade: ["Híbrido"], frente: ["Engenharia de Dados"] };
    // the work mode list ignores its own choice: Remoto 1 (job 1), Híbrido 0 (job 2 is Backend)
    expect([...facetCounts(vagas, f, "modalidade")]).toEqual([["remoto", 1]]);
    expect([...facetCounts(vagas, f, "frente")]).toEqual([["backend", 1]]);
  });
  it("counts the dates", () => {
    const now = Date.parse("2026-12-16T12:00:00Z");
    const counts = facetCounts([vaga({ id: 1, coletada_em: "2026-12-16T08:00:00Z" }), vaga({ id: 2, coletada_em: "2026-11-01" })], { ...FILTROS_PADRAO, publicada: "1" }, "publicada", now);
    expect([...counts]).toEqual([["", 2], ["1", 1], ["3", 1], ["7", 1], ["30", 1]]);
    expect(facetCounts([], FILTROS_PADRAO, "publicada").get("")).toBe(0);
  });
  it("counts every choice that is on", () => {
    expect(activeCount(FILTROS_PADRAO)).toBe(0);
    expect(activeCount({ ...FILTROS_PADRAO, texto: "go", status: "Todas", stack: ["Go", "Kafka"], publicada: "3" })).toBe(5);
  });
});

describe("auxiliares", () => {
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
