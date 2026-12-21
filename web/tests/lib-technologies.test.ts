import { describe, expect, it, vi } from "vitest";
import type { SupabaseClient } from "@supabase/supabase-js";
import { buildTechDictionary, chave, loadTechDictionary, plain, tecnologiasEm, type TechRows } from "@/lib/technologies";
import { DICTIONARY } from "./support/dictionary";

// a small, synthetic catalog; the real one is the seed snapshot in tests/support/dictionary.ts
const ROWS: TechRows = {
  areas: [
    { id: "data", position: 2, label: "Dados" },
    { id: "back", position: 1, label: "Backend" },
  ],
  keywords: [
    { area_id: "data", position: 2, keyword: "Apache Airflow" },
    { area_id: "data", position: 1, keyword: "Spark" },
    { area_id: "back", position: 1, keyword: "Go" },
    { area_id: "data", position: 3, keyword: "airflow" }, // the same technology written another way
  ],
  synonyms: [
    { canonical: "airflow", position: 2, form: "apache airflow" },
    { canonical: "airflow", position: 1, form: "airflow" },
  ],
  implications: [
    { skill: "github actions", implied: "ci/cd" },
    { skill: "github actions", implied: "git" },
    { skill: "spark", implied: "python" }, // already a term: stays as the catalog writes it
  ],
  caseSensitive: [{ term: "go" }],
};

describe("buildTechDictionary", () => {
  const d = buildTechDictionary(ROWS);

  it("makes one term per technology, its synonyms as forms, sorted by key", () => {
    expect(d.terms).toEqual([
      { nome: "Apache Airflow", area: "data", formas: ["Apache Airflow", "airflow"] },
      { nome: "github actions", area: "", formas: ["github actions"] },
      { nome: "Go", area: "back", formas: ["Go"] },
      { nome: "Spark", area: "data", formas: ["Spark"] },
    ]);
  });

  it("keeps the areas' labels and the case-sensitive terms", () => {
    expect(d.areaLabels).toEqual({ back: "Backend", data: "Dados" });
    expect([...d.caseSensitive]).toEqual(["go"]);
  });

  it("reads text with the built terms", () => {
    expect(tecnologiasEm("Pipelines em airflow e Spark; go embora, Go fica", d)).toEqual(["airflow", "Spark", "Go"]);
  });

  it("builds the real catalog the way the backend does", () => {
    expect(DICTIONARY.terms).toHaveLength(260);
    expect(DICTIONARY.terms.find((t) => t.nome === "Apache Airflow")).toEqual({
      nome: "Apache Airflow",
      area: "engenharia_de_dados",
      formas: ["Apache Airflow", "Airflow"],
    });
  });
});

describe("plain", () => {
  it("drops accents and case and collapses spaces, like the backend's text.plain", () => {
    expect(plain("  Ciência   de\tDados ")).toBe("ciencia de dados");
  });
});

describe("loadTechDictionary", () => {
  const TABLES: Record<string, keyof TechRows> = {
    catalog_areas: "areas",
    catalog_area_keywords: "keywords",
    technology_synonyms: "synonyms",
    technology_implications: "implications",
    technology_case_sensitive: "caseSensitive",
  };
  const client = (fail?: string) =>
    ({
      from: (table: string) => ({
        select: vi.fn(async () => (table === fail ? { data: null, error: { message: "denied" } } : { data: ROWS[TABLES[table]], error: null })),
      }),
    }) as unknown as SupabaseClient;

  it("builds the dictionary from the five tables", async () => {
    expect(await loadTechDictionary(client())).toEqual(buildTechDictionary(ROWS));
  });

  it("fails loudly when a table cannot be read", async () => {
    for (const table of Object.keys(TABLES))
      await expect(loadTechDictionary(client(table))).rejects.toThrow("technology dictionary: denied");
  });
});

describe("tecnologiasEm", () => {
  it("finds technologies with the dictionary, longest form first, Go only with a capital G", () => {
    expect(tecnologiasEm("Carga com Apache Airflow e Python em Go", DICTIONARY)).toEqual(["Apache Airflow", "Python", "Go"]);
    expect(tecnologiasEm("vou go embora", DICTIONARY)).toEqual([]);
  });

  it("keeps the longest name when two terms start at the same place", () => {
    expect(tecnologiasEm("Pipelines no AWS Glue", DICTIONARY)).toEqual(["AWS Glue"]);
  });

  it("skips a shorter term that falls inside a longer one already found", () => {
    expect(tecnologiasEm("Orquestrei com Apache Airflow", DICTIONARY)).toEqual(["Apache Airflow"]);
  });

  it("lists a name once when two terms find it in different places", () => {
    const twice = {
      ...DICTIONARY,
      terms: [
        { nome: "Go", formas: ["Go"], area: "" },
        { nome: "go", formas: ["go"], area: "" },
      ],
    };
    expect(tecnologiasEm("go para Go", twice)).toEqual(["go"]);
  });

  it("compares names without accents, case or punctuation", () => {
    expect(chave("  Node.js / C#  é ")).toBe("node.js / c# e");
  });
});
