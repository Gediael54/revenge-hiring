import { describe, expect, it } from "vitest";
import type { Vaga } from "@/lib/tipos";
import { contagem, FILTROS_PADRAO, filtrarVagas, sortJobs } from "@/lib/vagas";

function job(p: Partial<Vaga>): Vaga {
  return {
    id: 1, perfil_id: "p", coletada_em: "2026-12-15", url: "https://x", titulo: "Engenheiro de Dados",
    empresa: "Itaú", tipo: "Remoto", localizacao: "Brasil", senioridade: "Pleno", atividades: "", requisitos: "Python",
    beneficios: "", salario: "", plano_saude: "Sim", contrato: "CLT", frente: "Engenharia de Dados", origem: "Gupy",
    tipo_fonte: "", idioma: "pt", aderente: true, motivo: "", sobre_mim: "", curriculo: null, curriculo_editado: null,
    curriculo_link: null, status: "Nova", notas: "", ...p,
  };
}

describe("contagem", () => {
  it("counts each option once per job, merging accents and case, most common first", () => {
    const jobs = [job({ id: 1, empresa: "Itaú" }), job({ id: 2, empresa: "itau" }), job({ id: 3, empresa: "Alfa" }), job({ id: 4, empresa: "Beta" })];
    expect(contagem(jobs, (v) => [v.empresa, v.empresa])).toEqual([
      { valor: "Itaú", n: 2 },
      { valor: "Alfa", n: 1 },
      { valor: "Beta", n: 1 },
    ]);
  });
});

describe("filtrarVagas by platform, level and stack", () => {
  // the labels come from the API (GET /jobs); the filters only compare them
  const jobs = [
    job({ id: 1, platform: "Gupy", levels: ["Sênior"], stack: ["Python", "Airflow"] }),
    job({ id: 2, platform: "LinkedIn", levels: ["Júnior"], stack: ["Python"] }),
    job({ id: 3, platform: "Gupy", levels: ["Pleno"], stack: ["Java"] }),
  ].map((v) => ({ ...v, id: v.id + 9100 }));
  const ids = (f: Partial<typeof FILTROS_PADRAO>) => filtrarVagas(jobs, { ...FILTROS_PADRAO, ...f }).map((v) => v.id - 9100);

  it("keeps only the chosen platform", () => {
    expect(ids({ plataforma: ["Gupy"] })).toEqual([1, 3]);
    expect(ids({ plataforma: ["LinkedIn"] })).toEqual([2]);
  });
  it("keeps only the chosen level", () => {
    expect(ids({ nivel: ["Júnior"] })).toEqual([2]);
  });
  it("requires every chosen technology, ignoring case and accents", () => {
    expect(ids({ stack: ["python"] })).toEqual([1, 2]);
    expect(ids({ stack: ["Python", "AIRFLOW"] })).toEqual([1]);
    expect(ids({ stack: ["Rust"] })).toEqual([]);
  });
  it("treats a job without labels as having none of them", () => {
    const bare = [job({ id: 9200, requisitos: "Python" })];
    for (const f of [{ stack: ["Python"] }, { nivel: ["Pleno"] }, { modalidade: ["Remoto"] }, { salario: ["Até R$ 5 mil"] }, { contrato: ["CLT"] }, { quero: ["saude"] }, { frente: ["Dados"] }, { plataforma: ["Gupy"] }])
      expect(filtrarVagas(bare, { ...FILTROS_PADRAO, ...f })).toEqual([]);
  });
  it("shows only or hides the chosen companies", () => {
    const mixed = [job({ id: 1, company: "Itaú" }), job({ id: 2, company: "Nubank" })];
    expect(filtrarVagas(mixed, { ...FILTROS_PADRAO, empresas: ["Nubank"], empresasModo: "so" }).map((v) => v.id)).toEqual([2]);
    expect(filtrarVagas(mixed, { ...FILTROS_PADRAO, empresas: ["Nubank"], empresasModo: "sem" }).map((v) => v.id)).toEqual([1]);
  });
});

describe("sortJobs ties", () => {
  it("breaks equal company or title by most recent", () => {
    const older = job({ id: 1, coletada_em: "2026-12-01", empresa: "Alfa", titulo: "Analista" });
    const newer = job({ id: 2, coletada_em: "2026-12-10", empresa: "alfa", titulo: "analista" });
    expect(sortJobs([older, newer], "empresa").map((v) => v.id)).toEqual([2, 1]);
    expect(sortJobs([older, newer], "titulo").map((v) => v.id)).toEqual([2, 1]);
  });
  it("puts the jobs with more benefits first", () => {
    const few = job({ id: 1, benefits: ["saude"] });
    const many = job({ id: 2, coletada_em: "2026-12-01", benefits: ["saude", "plr"] });
    expect(sortJobs([few, many, job({ id: 3 })], "beneficios").map((v) => v.id)).toEqual([2, 1, 3]);
  });
  it("breaks equal collection dates by the higher id", () => {
    const a = job({ id: 1 });
    const b = job({ id: 2 });
    expect(sortJobs([a, b], "recentes").map((v) => v.id)).toEqual([2, 1]);
  });
});
