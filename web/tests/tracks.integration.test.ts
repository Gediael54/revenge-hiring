// @vitest-environment node
import { createClient } from "@supabase/supabase-js";
import { describe, expect, it } from "vitest";
import { loadTechDictionary } from "@/lib/technologies";
import { jobTrack, loadTrackRules } from "@/lib/tracks";

/**
 * The real track rules, read from the local Supabase the way the site reads them. The cases are the same as
 * tests/integracao/test_track_rules.py, so the robot and the site agree on the same rows. Skipped without
 * SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY (CI job "integracao" sets them).
 */
const url = process.env.SUPABASE_URL;
const key = process.env.SUPABASE_SERVICE_ROLE_KEY;

describe.skipIf(!url || !key)("track rules from the database", () => {
  // read once, lazily: describe bodies run even when the suite is skipped
  let loaded: Promise<Parameters<typeof jobTrack>[1]> | undefined;
  let dictionary: ReturnType<typeof loadTechDictionary> | undefined;
  const client = () => createClient(url!, key!, { auth: { persistSession: false } });
  const rules = () => (loaded ??= loadTrackRules(client()));
  const track = async (titulo: string, requisitos = "") =>
    jobTrack({ titulo, requisitos }, await rules(), await (dictionary ??= loadTechDictionary(client())));

  it.each([
    ["Desenvolvedor Fullstack Java/Angular Senior", "Full Stack"],
    ["Desenvolvedor Java Angular Pleno", "Full Stack"],
    ["React Front-End Developer", "Front-end"],
    ["Desenvolvedor Front-end React Native Sr", "Mobile"],
    ["SDET (Software Development Engineer in Test)", "QA e Testes"],
    ["Analista de Segurança da Informação", "Segurança"],
    ["Consultor Salesforce Marketing Cloud", "Outras áreas"],
    ["Desenvolvedor ServiceNow Sênior", "ERP e Plataformas (SAP, ServiceNow…)"],
    ["AI Marketing Specialist", "Outras áreas"],
    ["Analista Financeiro - Power BI", "Outras áreas"],
    ["Data Center Engineer", "DevOps, SRE e Cloud"],
    ["Engenheiro de Pré-Vendas", "Outras áreas"],
    ["Analytics Engineer Sênior", "Analytics Engineering"],
    ["Cientista de Dados Pleno", "Ciência de Dados e ML"],
    ["Engenheiro(a) de Dados AWS – Sênior", "Engenharia de Dados"],
    ["AI Engineer - Generative AI and Agents", "IA e Agentes"],
    ["Analista de Dados Júnior", "Análise de Dados e BI"],
    ["SRE / Infra Engineer Sênior", "DevOps, SRE e Cloud"],
    ["Desenvolvedor(a) Java/.NET (foco em SRE)", "Backend"],
    ["Engenheiro(a) de Software — Sênior (IA - Produto)", "Backend"],
    ["Product Owner", "Produto e Agilidade"],
    ["UX Designer Pleno", "Design"],
    ["Analista de Suporte N2", "Suporte de TI"],
    ["Gerente de Negócios PJ", "Outras áreas"],
    // 2026-12-21: architecture means data architecture
    ["Arquiteto(a) de Dados Sênior", "Engenharia de Dados"],
    ["Arquiteto de Soluções de Dados", "Engenharia de Dados"],
    ["Data & AI Architect", "Engenharia de Dados"],
    ["Pessoa Arquiteta de Software Java SR", "Arquitetura"],
    ["Pre-Sales Data and AI Architect", "Outras áreas"],
  ])("%s -> %s", async (title, expected) => {
    expect(await track(title)).toBe(expected);
  });

  it("a vague title takes the stack area, then the generic rules, then the fallback", async () => {
    expect(await track("Especialista I", "Airflow, Spark, dbt e Databricks")).toBe("Engenharia de Dados");
    expect(await track("Especialista de Dados", "comunicação")).toBe("Análise de Dados e BI");
    expect(await track("Especialista II", "comunicação")).toBe("Outras áreas");
  });

  it("lists every track, the fallback last", async () => {
    const { labels } = await rules();
    expect(labels).toHaveLength(18);
    expect(labels.at(-1)).toBe("Outras áreas");
  });
});
