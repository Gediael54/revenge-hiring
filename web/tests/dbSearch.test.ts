import { describe, expect, it } from "vitest";
import { databaseQuery } from "@/lib/dbSearch";

describe("databaseQuery", () => {
  it("drops field filters and parentheses, strips accents, maps OU to OR and drops AND/E", () => {
    expect(databaseQuery('python OU go -estágio empresa:itaú titulo:"dados sênior"')).toBe("python OR go -estagio");
    expect(databaseQuery("(airflow AND dbt) e spark")).toBe("airflow dbt spark");
    expect(databaseQuery('"engenheiro de dados"')).toBe('"engenheiro de dados"');
    expect(databaseQuery("  ")).toBe("");
  });
});
