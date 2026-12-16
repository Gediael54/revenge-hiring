import { describe, expect, it } from "vitest";
import { contractTypes, monthlySalary, salaryBand, workMode, WORK_MODES } from "@/lib/jobFields";

describe("workMode", () => {
  it("maps whatever the robot stored to the same four options for every profile", () => {
    expect(WORK_MODES).toEqual(["Remoto", "Híbrido", "Presencial", "Não informado"]);
    expect(workMode("100% Remoto (CLT)")).toBe("Remoto");
    expect(workMode("Remote - LatAm")).toBe("Remoto");
    expect(workMode("Home office")).toBe("Remoto");
    expect(workMode("Híbrido (3x na semana)")).toBe("Híbrido");
    expect(workMode("Remoto ou híbrido")).toBe("Híbrido");
    expect(workMode("hybrid")).toBe("Híbrido");
    expect(workMode("Presencial - São Paulo")).toBe("Presencial");
    expect(workMode("On-site")).toBe("Presencial");
    expect(workMode("")).toBe("Não informado");
    expect(workMode(null)).toBe("Não informado");
    expect(workMode("CLT")).toBe("Não informado");
  });
});

describe("contractTypes", () => {
  it("reads the contract types a job offers", () => {
    expect(contractTypes("CLT")).toEqual(["CLT"]);
    expect(contractTypes("CLT ou PJ")).toEqual(["CLT", "PJ"]);
    expect(contractTypes("Pessoa Jurídica")).toEqual(["PJ"]);
    expect(contractTypes("Contractor (USD)")).toEqual(["PJ"]);
    expect(contractTypes("Estágio")).toEqual(["Estágio"]);
    expect(contractTypes("Cooperado")).toEqual(["Outro"]);
    expect(contractTypes("Não informado")).toEqual(["Não informado"]);
    expect(contractTypes("")).toEqual(["Não informado"]);
    expect(contractTypes(undefined)).toEqual(["Não informado"]);
  });
});

describe("salary", () => {
  it("takes the highest monthly value written", () => {
    expect(monthlySalary("R$ 9.000 a R$ 12.000 por mês")).toBe(12000);
    expect(monthlySalary("R$ 15.000 a R$ 22.000 por mês + PLR")).toBe(22000);
    expect(monthlySalary("8k")).toBe(8000);
    expect(monthlySalary("R$ 7 mil")).toBe(7000);
    expect(monthlySalary("R$ 4.500,00")).toBe(4500);
    expect(monthlySalary("R$ 120.000 por ano")).toBe(10000);
    expect(monthlySalary("3 dias presenciais, 40 horas")).toBeNull();
    expect(monthlySalary("Não informado (pagamento em USD, valor não divulgado)")).toBeNull();
    expect(monthlySalary(null)).toBeNull();
  });
  it("puts it in a band", () => {
    expect(salaryBand("R$ 5.000")).toBe("Até R$ 5 mil");
    expect(salaryBand("R$ 9.000")).toBe("R$ 5 a 10 mil");
    expect(salaryBand("R$ 12.000")).toBe("R$ 10 a 15 mil");
    expect(salaryBand("R$ 20.000")).toBe("R$ 15 a 20 mil");
    expect(salaryBand("R$ 22.000")).toBe("Acima de R$ 20 mil");
    expect(salaryBand("")).toBe("Não informado");
  });
});
