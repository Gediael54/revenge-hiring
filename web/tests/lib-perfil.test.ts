import { describe, expect, it } from "vitest";
import { linhaXYZ, novaHistoria } from "@/lib/perfil";
import { historia as story } from "./support/profile";

describe("novaHistoria", () => {
  it("is empty, with an id of its own", () => {
    const a = novaHistoria();
    expect(a.id).toMatch(/^h[0-9a-z]+$/);
    expect(novaHistoria().id).not.toBe(a.id);
    expect(a).toEqual({ id: a.id, contexto: "", acao: "", resultado: "", metrica: "", tecnologias: [] });
  });
});

describe("linhaXYZ", () => {
  it("leads with the result and number, then the action with the tools not yet named", () => {
    expect(linhaXYZ(story({ resultado: "Reduzi falhas em 70%.", metrica: "40 pipelines", acao: "migrando para o Airflow", tecnologias: ["Airflow", "Python"] }))).toBe(
      "Reduzi falhas em 70% 40 pipelines, migrando para o Airflow (Python).",
    );
  });

  it("with a result and no action, the tools stand alone", () => {
    expect(linhaXYZ(story({ resultado: "Dobrei as vendas", tecnologias: ["SQL"] }))).toBe("Dobrei as vendas, (SQL).");
  });

  it("without a result, the action leads and the number goes in parentheses", () => {
    expect(linhaXYZ(story({ acao: "Criei dashboards;", metrica: "12 painéis" }))).toBe("Criei dashboards (12 painéis).");
    expect(linhaXYZ(story({ acao: "Criei dashboards", tecnologias: ["Power BI"] }))).toBe("Criei dashboards (Power BI).");
  });

  it("is empty when there is neither result nor action nor tools", () => {
    expect(linhaXYZ(story({ metrica: "10%" }))).toBe("");
  });
});
