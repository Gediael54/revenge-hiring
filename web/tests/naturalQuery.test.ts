import { describe, expect, it } from "vitest";
import { buildQuery, usesSyntax } from "@/lib/naturalQuery";

describe("buildQuery", () => {
  it("turns a free-text request into the search syntax", () => {
    expect(buildQuery("vagas remotas de python sem estágio no itaú")).toBe("python -estágio local:remoto empresa:itaú");
    expect(buildQuery("engenheiro de dados sênior clt em recife")).toBe("engenheiro dados local:recife senioridade:sênior contrato:clt");
    expect(buildQuery("python ou go")).toBe("python OR go");
    expect(buildQuery("quero algo com airflow na empresa stone")).toBe("airflow empresa:stone");
    expect(buildQuery("backend em são paulo híbrido")).toBe('backend local:"são paulo" local:híbrido');
    expect(buildQuery("dados sem ser presencial")).toBe("dados -local:presencial");
  });
  it("keeps text that already uses the syntax, and handles edge cases", () => {
    expect(buildQuery('python OR go -estágio')).toBe("python OR go -estágio");
    expect(buildQuery("empresa:itaú dados")).toBe("empresa:itaú dados");
    expect(buildQuery("   ")).toBe("");
    expect(buildQuery("python ou")).toBe("python");
    expect(buildQuery("sem")).toBe("");
    expect(buildQuery("remoto remoto")).toBe("local:remoto");
  });
  it("detects the syntax", () => {
    expect(usesSyntax('"frase"')).toBe(true);
    expect(usesSyntax("(a)")).toBe(true);
    expect(usesSyntax("python remoto")).toBe(false);
  });
});
