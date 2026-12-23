import { describe, expect, it } from "vitest";
import { activeCount, curriculoEfetivo, dataBr, listQuery, NO_FILTERS, publishedLabel } from "@/lib/vagas";

describe("listQuery", () => {
  it("sends only what is not at its default", () => {
    expect(listQuery(NO_FILTERS)).toBe("");
    expect(listQuery({ ...NO_FILTERS, text: "  ", company_mode: "hide" })).toBe(""); // no company marked: nothing to hide
  });
  it("sends every choice by the API's names", () => {
    const f = { ...NO_FILTERS, text: " go OR python ", status: "Nova" as const, stack: ["Go", "C++"], company: ["Itaú"], company_mode: "hide" as const, published: "7" };
    expect([...new URLSearchParams(listQuery(f, "title", 100))]).toEqual([
      ["q", "go OR python"], ["status", "Nova"], ["stack", "Go"], ["stack", "C++"], ["company", "Itaú"], ["company_mode", "hide"],
      ["published", "7"], ["sort", "title"], ["limit", "100"],
    ]);
  });
});

it("activeCount counts every choice that is on", () => {
  expect(activeCount(NO_FILTERS)).toBe(0);
  expect(activeCount({ ...NO_FILTERS, text: "go", status: "Nova", stack: ["Go", "Kafka"], published: "3" })).toBe(5);
});

it("publishedLabel words the windows the API sends in days", () => {
  expect(["0", "1", "3", "30"].map(publishedLabel)).toEqual(["Qualquer data", "Últimas 24 horas", "Últimos 3 dias", "Último mês"]);
});

describe("auxiliares", () => {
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
