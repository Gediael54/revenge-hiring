import { describe, expect, it } from "vitest";
import { deTexto, historia, linhaXYZ, normalizar, paraTexto, textoConquista, vazio, type Historia } from "@/lib/perfil";

const story = (fields: Partial<Historia>): Historia => ({
  id: "h1",
  contexto: "",
  acao: "",
  resultado: "",
  metrica: "",
  tecnologias: [],
  ...fields,
});

describe("historia", () => {
  it("keeps a given id and the novo flag, drops non-string technologies", () => {
    expect(historia({ id: "abc", acao: "Migrei", tecnologias: ["Python", 3, null, ""], novo: true })).toEqual({
      id: "abc",
      contexto: "",
      acao: "Migrei",
      resultado: "",
      metrica: "",
      tecnologias: ["Python", "3"],
      novo: true,
    });
  });

  it("creates a fresh id when missing and leaves novo out unless it is exactly true", () => {
    const a = historia({ novo: "sim" });
    const b = historia(null);
    expect(a.id).toMatch(/^h[0-9a-z]+$/);
    expect(b.id).not.toBe(a.id);
    expect(a).not.toHaveProperty("novo");
    expect(b).toEqual({ id: b.id, contexto: "", acao: "", resultado: "", metrica: "", tecnologias: [] });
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

describe("textoConquista", () => {
  it("returns a plain line as it is", () => {
    expect(textoConquista("Atendi clientes")).toBe("Atendi clientes");
  });

  it("adds the situation after the XYZ line when there is one", () => {
    expect(textoConquista(story({ acao: "Automatizei o fechamento", contexto: "Time financeiro sem dados." }))).toBe(
      "Automatizei o fechamento. Contexto: Time financeiro sem dados.",
    );
    expect(textoConquista(story({ acao: "Automatizei o fechamento" }))).toBe("Automatizei o fechamento.");
  });
});

describe("normalizar", () => {
  it("turns object achievements into stories and keeps strings", () => {
    const p = normalizar({ experiencias: [{ empresa: "Alfa", conquistas: ["linha", { id: "x", acao: "Fiz" }, 5] }] });
    expect(p.experiencias[0].conquistas).toEqual([
      "linha",
      { id: "x", contexto: "", acao: "Fiz", resultado: "", metrica: "", tecnologias: [] },
      "5",
    ]);
  });
});

describe("paraTexto with stories", () => {
  it("writes a story as its XYZ line under the experience", () => {
    const p = vazio();
    p.experiencias.push({ empresa: "Alfa", cargo: "", periodo: "", local: "", conquistas: [story({ resultado: "Cortei custos", metrica: "30%" })] });
    expect(paraTexto(p)).toBe("Experiência | Empresa: Alfa\n  - Cortei custos 30%.");
  });
});

describe("deTexto contacts", () => {
  it("a site label holding a GitHub link goes to github, any other link to portfolio", () => {
    expect(deTexto("Contatos | GitHub / Site | https://github.com/ana").contatos.github).toBe("https://github.com/ana");
    expect(deTexto("Contatos | GitHub / Site | https://ana.dev").contatos.portfolio).toBe("https://ana.dev");
    expect(deTexto("Contatos | Portfólio | https://ana.dev").contatos.portfolio).toBe("https://ana.dev");
  });

  it("a contacts line with one empty field is ignored", () => {
    const p = deTexto("Contatos | ");
    expect(p.contatos).toEqual(vazio().contatos);
    expect(p.preferencias_texto).toBe("");
  });
});

describe("deTexto sections with empty fields", () => {
  it("ignores empty summary, skills, education and projects lines", () => {
    expect(deTexto("Resumo | \nSkills | \nFormação | \nProjetos | ")).toEqual(vazio());
  });

  it("joins summary lines with a line break", () => {
    expect(deTexto("Resumo | Primeira parte\nResumo | Segunda parte").resumo).toBe("Primeira parte\nSegunda parte");
  });

  it("an empty 'Outras informações' line does not capture the loose lines after it", () => {
    const p = deTexto("Resumo | Analista\nOutras informações | \nmais um parágrafo");
    expect(p.resumo).toBe("Analista\nmais um parágrafo");
    expect(p.preferencias_texto).toBe("");
  });
});

describe("deTexto education", () => {
  it("joins the status in parentheses with the extra fields of a positional line", () => {
    expect(deTexto("Formação | Sistemas de Informação (cursando) | UFPE | 2021 | previsão 2026").formacao).toEqual([
      { curso: "Sistemas de Informação", instituicao: "UFPE", periodo: "2021", status: "cursando; previsão 2026" },
    ]);
  });
});

describe("deTexto languages", () => {
  it("a labeled language line without a level leaves the level empty", () => {
    expect(deTexto("Idiomas | Inglês | Status: estudando").idiomas).toEqual([{ idioma: "Inglês", nivel: "" }]);
  });
});

describe("deTexto projects", () => {
  it("a labeled line without name or description uses the loose fields as description", () => {
    expect(deTexto("Projetos | Link: https://x.dev | painel de vendas").projetos).toEqual([
      { nome: "", descricao: "painel de vendas", link: "https://x.dev" },
    ]);
  });

  it("positional fields without a link leave the link empty", () => {
    expect(deTexto("Projetos | Painel | dashboard de vendas").projetos).toEqual([{ nome: "Painel", descricao: "dashboard de vendas", link: "" }]);
  });

  it("fields that are all the same link leave the name empty", () => {
    expect(deTexto("Projetos | https://a.dev | https://a.dev").projetos).toEqual([{ nome: "", descricao: "", link: "https://a.dev" }]);
  });

  it("a loose line after a project without 'name:' becomes a description", () => {
    expect(deTexto("Projetos | Painel: vendas\nscript de ETL em Python").projetos).toEqual([
      { nome: "Painel", descricao: "vendas", link: "" },
      { nome: "", descricao: "script de ETL em Python", link: "" },
    ]);
  });
});

describe("deTexto experiences", () => {
  it("a positional line with only a period label keeps the place it had", () => {
    expect(deTexto("Experiência | Beta | Dev | 2020 | Período: 2021 – atual").experiencias).toEqual([
      { empresa: "Beta", cargo: "Dev", periodo: "2021 – atual", local: "", conquistas: [] },
    ]);
  });

  it("a labeled line without a company leaves it empty", () => {
    expect(deTexto("Experiência | Cargo: Analista | Período: 2020").experiencias).toEqual([
      { empresa: "", cargo: "Analista", periodo: "2020", local: "", conquistas: [] },
    ]);
  });

  it("a line naming the previous role continues that experience", () => {
    const p = deTexto("Experiência | Alfa | Desenvolvedor | 2020 | Fiz A\nExperiência | Desenvolvedor | | | Fiz B");
    expect(p.experiencias).toEqual([{ empresa: "Alfa", cargo: "Desenvolvedor", periodo: "2020", local: "", conquistas: ["Fiz A", "Fiz B"] }]);
  });
});
