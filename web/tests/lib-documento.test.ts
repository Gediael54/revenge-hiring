import { describe, expect, it } from "vitest";
import { lerDocumento } from "@/lib/documento";
import { ehHistoria, normalizar, vazio } from "@/lib/perfil";
import { DICTIONARY } from "./support/dictionary";

const roles = (text: string) =>
  lerDocumento(text, vazio(), DICTIONARY).perfil.experiencias.map((e) => [e.empresa, e.cargo, e.periodo]);

describe("lerDocumento: experience entry shapes", () => {
  it("tells company from role in every layout of the entry line", () => {
    const text = [
      "Experiência",
      "Alfa Pagamentos",
      "Engenheira de Dados - 2022 - Presente",
      "Beta Varejo (2021)",
      "Analista de BI | Gama Tech | 2018 - 2019",
      "Delta Seguros | Desenvolvedor | 2016 - 2017",
      "Engenheiro de Dados - 2015 - 2016",
      "Coordenador de TI",
      "2012 - 2013",
      "2010 - 2011",
    ].join("\n");
    expect(roles(text)).toEqual([
      ["Alfa Pagamentos", "Engenheira de Dados", "2022 – Presente"],
      ["Beta Varejo", "", "2021"],
      ["Gama Tech", "Analista de BI", "2018 – 2019"],
      ["Delta Seguros", "Desenvolvedor", "2016 – 2017"],
      ["", "Engenheiro de Dados", "2015 – 2016"],
      ["", "Coordenador de TI", "2012 – 2013"],
      ["", "", "2010 – 2011"],
    ]);
  });

  it("when the title line and the entry both look like roles, the title line is the role", () => {
    expect(roles("Experiência\nEngenheiro de Software\nAnalista de Sistemas - 2008 - 2009")).toEqual([
      ["Analista de Sistemas", "Engenheiro de Software", "2008 – 2009"],
    ]);
  });

  it("completes an experience the profile already has, and lines before any entry go to the first one", () => {
    const base = normalizar({ experiencias: [{ empresa: "Alfa", cargo: "", periodo: "", local: "", conquistas: [] }] });
    const text = [
      "Experiência",
      "Liderei a migração de 40 pipelines para o Airflow, reduzindo falhas em 70%.",
      "Engenheira de Dados",
      "Alfa - 2022 - Presente - Recife, PE",
    ].join("\n");
    const { perfil, relatorio } = lerDocumento(text, base, DICTIONARY);
    expect(perfil.experiencias).toHaveLength(1);
    const [alfa] = perfil.experiencias;
    expect(alfa).toMatchObject({ empresa: "Alfa", cargo: "Engenheira de Dados", periodo: "2022 – Presente", local: "Recife, PE" });
    expect(alfa.conquistas).toHaveLength(1);
    expect(ehHistoria(alfa.conquistas[0])).toBe(true);
    expect(relatorio.experienciasNovas).toEqual([]);
  });

  it("lines before any entry start an empty experience when the profile has none", () => {
    const { perfil } = lerDocumento("Experiência\nAtuação no time de dados.", vazio(), DICTIONARY);
    expect(perfil.experiencias).toEqual([{ empresa: "", cargo: "", periodo: "", local: "", conquistas: ["Atuação no time de dados."] }]);
  });
});

describe("lerDocumento: education", () => {
  it("reads every entry layout and the status from the period", () => {
    const text = [
      "Formação",
      "Bacharelado em Sistemas de Informação",
      "UFPE - 2016 - 2020",
      "UFRPE - Cursando",
      "Unifavip | Especialização em Dados | 2021 - 2022",
      "Alura - hoje",
      "MBA em Dados",
      "2023 - 2024",
      "Trabalho de conclusão sobre dados abertos",
    ].join("\n");
    const { perfil, relatorio } = lerDocumento(text, vazio(), DICTIONARY);
    expect(perfil.formacao).toEqual([
      { curso: "Bacharelado em Sistemas de Informação", instituicao: "UFPE", periodo: "2016 – 2020", status: "Concluído" },
      { curso: "UFRPE", instituicao: "", periodo: "Cursando", status: "Em andamento" },
      { curso: "Especialização em Dados", instituicao: "Unifavip", periodo: "2021 – 2022", status: "Concluído" },
      { curso: "Alura", instituicao: "", periodo: "hoje", status: "" },
      { curso: "MBA em Dados", instituicao: "", periodo: "2023 – 2024", status: "Concluído" },
      { curso: "Trabalho de conclusão sobre dados abertos", instituicao: "", periodo: "", status: "" },
    ]);
    expect(relatorio.preenchidos).toContain("6 formações");
  });

  it("a section without dates is one course per line", () => {
    const { perfil, relatorio } = lerDocumento("Formação\nTécnico em Informática\nCurso de Python", vazio(), DICTIONARY);
    expect(perfil.formacao.map((f) => f.curso)).toEqual(["Técnico em Informática", "Curso de Python"]);
    expect(relatorio.preenchidos).toContain("2 formações");
  });

  it("a date line with neither title nor names reads its description lines as courses", () => {
    const { perfil, relatorio } = lerDocumento("Formação\n2019 - 2020\nCurso de SQL", vazio(), DICTIONARY);
    expect(perfil.formacao.map((f) => f.curso)).toEqual(["Curso de SQL"]);
    expect(relatorio.preenchidos).toContain("1 formação");
  });
});

describe("lerDocumento: skills, languages, certifications, projects", () => {
  it("adds unknown skills to the existing Competências group", () => {
    const base = normalizar({ skills: [{ categoria: "Competências", itens: "Liderança" }] });
    const { perfil } = lerDocumento("Competências\nComunicação, Negociação", base, DICTIONARY);
    expect(perfil.skills).toEqual([{ categoria: "Competências", itens: "Liderança, Comunicação, Negociação" }]);
  });

  it("reads languages with or without a level and skips lines that are not a language", () => {
    const { perfil, relatorio } = lerDocumento("Idiomas\nFrancês\nTOEFL 110\nAlemão: intermediário", vazio(), DICTIONARY);
    expect(perfil.idiomas).toEqual([
      { idioma: "Francês", nivel: "" },
      { idioma: "Alemão", nivel: "intermediário" },
    ]);
    expect(relatorio.preenchidos).toContain("2 idiomas");
    expect(lerDocumento("Idiomas\nInglês", vazio(), DICTIONARY).relatorio.preenchidos).toContain("1 idioma");
  });

  it("counts several certifications and projects, a project without link keeps it empty", () => {
    const text = ["Certificações", "AWS Cloud Practitioner", "Scrum Foundation", "Projetos", "Robô de vagas - coleta diária", "Painel - github.com/maria/painel"].join("\n");
    const { perfil, relatorio } = lerDocumento(text, vazio(), DICTIONARY);
    expect(perfil.certificacoes).toEqual(["AWS Cloud Practitioner", "Scrum Foundation"]);
    expect(perfil.projetos).toEqual([
      { nome: "Robô de vagas", descricao: "coleta diária", link: "" },
      { nome: "Painel", descricao: "", link: "github.com/maria/painel" },
    ]);
    expect(relatorio.preenchidos).toEqual(expect.arrayContaining(["2 certificações", "2 projetos"]));
  });
});

describe("lerDocumento: summary and other information", () => {
  it("skips blank lines, merges a repeated heading and ignores an empty summary", () => {
    const text = "Resumo\n\nCertificações\nAWS\n\nResumo\nCertificações\nScrum";
    const { perfil, relatorio } = lerDocumento(text, vazio(), DICTIONARY);
    expect(perfil.resumo).toBe("");
    expect(perfil.certificacoes).toEqual(["AWS", "Scrum"]);
    expect(relatorio.preenchidos).not.toContain("Resumo");
  });

  it("keeps the same summary silently", () => {
    const base = normalizar({ resumo: "Engenheira de dados." });
    const { perfil, relatorio } = lerDocumento("Resumo\nEngenheira de dados.", base, DICTIONARY);
    expect(perfil.resumo).toBe("Engenheira de dados.");
    expect(relatorio.naoEntendidas).toEqual([]);
  });

  it("adds other information to the preferences once", () => {
    const text = "Informações adicionais\nDisponível para viagens";
    const uma = lerDocumento(text, vazio(), DICTIONARY);
    expect(uma.perfil.preferencias_texto).toBe("Disponível para viagens");
    expect(uma.relatorio.preenchidos).toContain("Outras informações");
    const duas = lerDocumento(text, uma.perfil, DICTIONARY);
    expect(duas.perfil.preferencias_texto).toBe("Disponível para viagens");
    expect(duas.relatorio.preenchidos).not.toContain("Outras informações");
  });
});
