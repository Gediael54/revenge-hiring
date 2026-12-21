import { describe, expect, it } from "vitest";
import type { Vaga } from "@/lib/tipos";
import { contagem, empresaDe, FILTROS_PADRAO, filtrarVagas, niveis, plataforma, sortJobs, stackDaVaga } from "@/lib/vagas";
import { DICTIONARY } from "./support/dictionary";

// the typed columns are strings, but rows coming from the database may carry null
const NULL = null as unknown as string;

function job(p: Partial<Vaga>): Vaga {
  return {
    id: 1, perfil_id: "p", coletada_em: "2026-12-15", url: "https://x", titulo: "Engenheiro de Dados",
    empresa: "Itaú", tipo: "Remoto", localizacao: "Brasil", senioridade: "Pleno", atividades: "", requisitos: "Python",
    beneficios: "", salario: "", plano_saude: "Sim", contrato: "CLT", frente: "Engenharia de Dados", origem: "Gupy",
    tipo_fonte: "", idioma: "pt", aderente: true, motivo: "", sobre_mim: "", curriculo: null, curriculo_editado: null,
    curriculo_link: null, status: "Nova", notas: "", ...p,
  };
}

describe("plataforma", () => {
  it("drops the parenthesized company and groups company sites", () => {
    expect(plataforma({ origem: "Gupy (Itaú Unibanco)" })).toBe("Gupy");
    expect(plataforma({ origem: "Portal Itaú" })).toBe("Portal da empresa");
    expect(plataforma({ origem: "Página de carreiras do Nubank" })).toBe("Página de carreiras");
    expect(plataforma({ origem: "pagina de carreiras" })).toBe("Página de carreiras");
    expect(plataforma({ origem: "LinkedIn Jobs" })).toBe("LinkedIn");
  });
  it("reports a missing origin as not informed", () => {
    expect(plataforma({ origem: "" })).toBe("Não informada");
    expect(plataforma({ origem: NULL })).toBe("Não informada");
    expect(plataforma({ origem: " (sem nome) " })).toBe("Não informada");
  });
});

describe("niveis", () => {
  it("finds every level the job states", () => {
    expect(niveis({ senioridade: "Sênior (Tech Lead)" })).toEqual(["Sênior", "Liderança"]);
    expect(niveis({ senioridade: "Estágio" })).toEqual(["Estágio"]);
    expect(niveis({ senioridade: "Jr" })).toEqual(["Júnior"]);
  });
  it("says not informed when nothing is stated", () => {
    expect(niveis({ senioridade: "" })).toEqual(["Não informado"]);
    expect(niveis({ senioridade: NULL })).toEqual(["Não informado"]);
  });
});

describe("empresaDe", () => {
  it("trims the name and shows empty as not informed", () => {
    expect(empresaDe({ empresa: "  Nubank " })).toBe("Nubank");
    expect(empresaDe({ empresa: "   " })).toBe("Não informada");
    expect(empresaDe({ empresa: NULL })).toBe("Não informada");
  });
});

describe("stackDaVaga", () => {
  it("reads technologies from title and requirements", () => {
    expect(stackDaVaga({ titulo: "Engenheiro Python", requisitos: "Airflow e SQL" }, DICTIONARY)).toEqual(
      expect.arrayContaining(["Python", "Airflow", "SQL"]),
    );
  });
  it("tolerates missing title and requirements", () => {
    expect(stackDaVaga({ titulo: NULL, requisitos: NULL }, DICTIONARY)).toEqual([]);
  });
});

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
  const jobs = [
    job({ id: 1, origem: "Gupy (Itaú)", senioridade: "Sênior", requisitos: "Python e Airflow" }),
    job({ id: 2, origem: "LinkedIn", senioridade: "Júnior", requisitos: "Python" }),
    job({ id: 3, origem: "Gupy", senioridade: "Pleno", requisitos: "Java" }),
  ].map((v) => ({ ...v, id: v.id + 9100, stack: stackDaVaga(v, DICTIONARY) }));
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
  it("treats a job without a computed stack as asking for nothing", () => {
    expect(filtrarVagas([job({ id: 9200, requisitos: "Python" })], { ...FILTROS_PADRAO, stack: ["Python"] })).toEqual([]);
  });
  it("shows only or hides the chosen companies", () => {
    const mixed = [job({ id: 1, empresa: "Itaú" }), job({ id: 2, empresa: "Nubank" })];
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
  it("breaks equal collection dates by the higher id", () => {
    const a = job({ id: 1 });
    const b = job({ id: 2 });
    expect(sortJobs([a, b], "recentes").map((v) => v.id)).toEqual([2, 1]);
  });
});
