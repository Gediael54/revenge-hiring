import { describe, expect, it } from "vitest";
import { frenteDaVaga } from "@/lib/frentes";
import { FILTROS_PADRAO, filtrarVagas } from "@/lib/vagas";
import type { Vaga } from "@/lib/tipos";

let id = 0;
const f = (titulo: string, requisitos = "") => frenteDaVaga({ id: ++id, titulo, requisitos });

describe("frenteDaVaga", () => {
  it.each([
    ["Desenvolvedor Fullstack Java/Angular Senior", "Full Stack"],
    ["Desenvolvedor Java Angular Pleno", "Full Stack"],
    ["React Front-End Developer", "Front-end"],
    ["Desenvolvedor Front-end React Native Sr", "Mobile"],
    ["SDET (Software Development Engineer in Test)", "QA e Testes"],
    ["Analista de Segurança da Informação", "Segurança"],
    ["Consultor Salesforce Marketing Cloud", "Outras áreas"], // marketing wins
    ["Desenvolvedor ServiceNow Sênior", "ERP e Plataformas (SAP, ServiceNow…)"],
    ["AI Marketing Specialist", "Outras áreas"],
    ["Analista Financeiro - Power BI", "Análise de Dados e BI"], // a tech role beats the non-tech word
    ["Analytics Engineer Sênior", "Analytics Engineering"],
    ["Cientista de Dados Pleno", "Ciência de Dados e ML"],
    ["Engenheiro(a) de Dados AWS – Sênior", "Engenharia de Dados"],
    ["AI Engineer - Generative AI and Agents", "IA e Agentes"],
    ["Analista de Dados Júnior", "Análise de Dados e BI"],
    ["SRE / Infra Engineer Sênior", "DevOps, SRE e Cloud"],
    ["Desenvolvedor(a) Java/.NET (foco em SRE)", "Backend"],
    ["Engenheiro(a) de Software — Sênior (IA - Produto)", "Backend"],
    ["Gerente de Negócios PJ", "Outras áreas"],
  ])("%s -> %s", (titulo, frente) => {
    expect(f(titulo)).toBe(frente);
  });

  it("a job without title or requirements is in Outras áreas, and the answer is cached by id", () => {
    expect(frenteDaVaga({ id: 9001, titulo: null as unknown as string, requisitos: null as unknown as string })).toBe("Outras áreas");
    expect(frenteDaVaga({ id: 9001, titulo: "Engenheiro de Dados", requisitos: "" })).toBe("Outras áreas");
  });

  it("a vague title takes the area of the stack the job asks for", () => {
    expect(f("Especialista I", "Airflow, Spark, dbt e Databricks")).toBe("Engenharia de Dados");
    expect(f("Especialista II", "comunicação")).toBe("Outras áreas");
    // terms of two areas: the area with more terms wins
    expect(f("Especialista III", "Airflow, Spark, Databricks e Power BI")).toBe("Engenharia de Dados");
  });
});

describe("company filter", () => {
  const v = (id: number, empresa: string) => ({ id, empresa, titulo: "Dev", status: "Nova" }) as Vaga;
  const vagas = [v(1, "Itaú"), v(2, "Nubank"), v(3, "")];
  it("shows only the picked companies, or hides them", () => {
    expect(filtrarVagas(vagas, { ...FILTROS_PADRAO, empresas: ["Itaú"], empresasModo: "so" }).map((x) => x.id)).toEqual([1]);
    expect(filtrarVagas(vagas, { ...FILTROS_PADRAO, empresas: ["Itaú", "Não informada"], empresasModo: "sem" }).map((x) => x.id)).toEqual([2]);
  });
});
