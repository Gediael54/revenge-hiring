import { describe, expect, it } from "vitest";
import { historia, vazio, type PerfilEstruturado } from "@/lib/perfil";
import { buildResumeFromStories, cut, joinList, MAX_BULLETS } from "@/lib/resumeFromStories";
import { DICTIONARY } from "./support/dictionary";

const base = (): PerfilEstruturado => ({
  ...vazio(),
  contatos: { nome: "Ana Lima", email: "ana@x.dev", telefone: "81 9999", cidade: "Recife, PE", linkedin: "https://www.linkedin.com/in/ana/", github: "github.com/ana", portfolio: "" },
  resumo: "Engenheira de dados com foco em pipelines.",
  skills: [
    { categoria: "Linguagens", itens: "Java, Python, SQL" },
    { categoria: "Orquestração", itens: "Airflow, Kafka" },
    { categoria: "Front", itens: "React" },
    { categoria: "Nuvem", itens: "AWS" },
    { categoria: "Outros", itens: "Excel" },
    { categoria: "Vazio", itens: " , " },
  ],
  experiencias: [
    {
      empresa: "Beta", cargo: "Engenheira de Dados", periodo: "2021 – atual", local: "Recife",
      conquistas: [
        historia({ id: "a", acao: "Criei relatórios", resultado: "", metrica: "", tecnologias: ["Excel"] }),
        historia({ id: "b", acao: "reescrevendo a carga no Airflow", resultado: "Reduzi o fechamento", metrica: "de 3 dias para 4 h", tecnologias: ["Airflow", "Python"] }),
        "Mantive o cluster Kafka com 3 brokers",
        historia({ id: "c", acao: "Migrei o ETL", metrica: "2 meses", tecnologias: [] }),
        historia({ id: "d", acao: "", resultado: "", tecnologias: ["SQL"] }),
        historia({ id: "e", acao: "", resultado: "", tecnologias: [] }),
        "",
        historia({ id: "f", acao: "Montei a API com Java", resultado: "", tecnologias: ["Java", "Spring"] }),
        historia({ id: "g", acao: "Ajustei consultas", resultado: "", tecnologias: ["PostgreSQL", "Redis", "Docker", "Python"] }),
      ],
    },
    { empresa: "", cargo: "", periodo: "", local: "", conquistas: ["sem nome"] },
  ],
  projetos: [
    { nome: "Painel", descricao: "Painel em React", link: "" },
    { nome: "", descricao: "Pipeline de eventos com Kafka e Python para pagamentos", link: "github.com/ana/p" },
    { nome: "", descricao: "", link: "" },
  ],
  formacao: [
    { curso: "Computação", instituicao: "UFPE", periodo: "2015 – 2019", status: "Concluído" },
    { curso: "", instituicao: "Escola", periodo: "", status: "" },
    { curso: "", instituicao: "", periodo: "", status: "" },
  ],
  certificacoes: ["AWS SAA", " "],
  idiomas: [{ idioma: "Inglês", nivel: "Avançado" }, { idioma: "", nivel: "Básico" }, { idioma: "", nivel: "" }],
});
const JOB = { titulo: "Engenheiro de Dados", requisitos: "Apache Airflow, Python, Apache Kafka, Snowflake, Docker", atividades: "Pipelines em SQL" };

describe("helpers", () => {
  it("joins lists the Portuguese or English way", () => {
    expect(joinList([])).toBe("");
    expect(joinList(["a"])).toBe("a");
    expect(joinList(["a", "b", "c"])).toBe("a, b e c");
    expect(joinList(["a", "b"], "en")).toBe("a and b");
  });

  it("cuts at a word", () => {
    expect(cut("  curto  ", 10)).toBe("curto");
    expect(cut("uma frase bem longa, com vírgula", 22)).toBe("uma frase bem longa…");
  });
});

describe("buildResumeFromStories", () => {
  const cv = buildResumeFromStories(base(), JOB, DICTIONARY);

  it("heads the resume with the job title and the job's technologies the base has", () => {
    expect(cv.nome).toBe("Ana Lima");
    expect(cv.subtitulo).toBe("Engenheiro de Dados | Apache Airflow · Python · Kafka");
    expect(cv.contatos).toEqual([
      { texto: "ana@x.dev", url: "mailto:ana@x.dev" },
      { texto: "81 9999" },
      { texto: "Recife, PE" },
      { texto: "linkedin.com/in/ana", url: "https://www.linkedin.com/in/ana/" },
      { texto: "github.com/ana", url: "https://github.com/ana" },
    ]);
    // Snowflake is asked but missing: never claimed
    expect(cv.resumo).toBe("Engenheira de dados com foco em pipelines. Experiência prática com Apache Airflow, Python, Kafka, Docker e SQL.");
  });

  it("writes stories in XYZ form with the job's words, most relevant first, at most five", () => {
    const [e] = cv.experiencias;
    expect(cv.experiencias).toHaveLength(1);
    expect(e).toMatchObject({ empresa: "Beta", cargo: "Engenheira de Dados", periodo: "2021 – atual", local: "Recife" });
    expect(e.topicos).toHaveLength(MAX_BULLETS);
    expect(e.topicos.slice(0, 3)).toEqual([
      "Reduzi o fechamento de 3 dias para 4 h, reescrevendo a carga no Apache Airflow com Python.",
      "Ajustei consultas com Python e Docker.",
      // a plain line keeps its text; the job writes "Kafka" as the story does
      "Mantive o cluster Kafka com 3 brokers",
    ]);
    // then a number, then the profile order
    expect(e.topicos.slice(3)).toEqual(["Migrei o ETL (2 meses).", "Criei relatórios com Excel."]);
  });

  it("puts the job's skills first in each group and the groups with more of them first", () => {
    expect(cv.competencias).toEqual([
      { categoria: "Linguagens", itens: "Python, SQL, Java" },
      { categoria: "Orquestração", itens: "Apache Airflow, Kafka" },
      { categoria: "Front", itens: "React" },
      { categoria: "Nuvem", itens: "AWS" },
    ]);
  });

  it("ranks projects and keeps education, certifications and languages", () => {
    expect(cv.projetos).toEqual([
      { nome: "Pipeline de eventos com Kafka e Python…", descricao: "Pipeline de eventos com Kafka e Python para pagamentos (github.com/ana/p)" },
      { nome: "Painel", descricao: "Painel em React" },
    ]);
    expect(cv.formacao).toEqual([
      { curso: "Computação", instituicao: "UFPE", periodo: "2015 – 2019 (Concluído)" },
      { curso: "", instituicao: "Escola", periodo: "" },
    ]);
    expect(cv.certificacoes).toEqual(["AWS SAA"]);
    expect(cv.idiomas).toEqual(["Inglês — Avançado", "Básico"]);
  });

  it("an English job gets the summary tail in English; the bullets keep the language of the story", () => {
    const en = buildResumeFromStories(base(), { ...JOB, idioma: "en" }, DICTIONARY);
    expect(en.resumo).toContain("Hands-on experience with Apache Airflow, Python, Kafka, Docker and SQL.");
    expect(en.experiencias[0].topicos).toContain("Ajustei consultas com Python e Docker.");
    const english = { ...vazio(), experiencias: [{ empresa: "X", cargo: "", periodo: "", local: "", conquistas: [historia({ acao: "Built the ingestion", tecnologias: ["Python", "Kafka"] })] }] };
    expect(buildResumeFromStories(english, JOB, DICTIONARY).experiencias[0].topicos).toEqual(["Built the ingestion with Python and Kafka."]);
    const plain = buildResumeFromStories({ ...base(), resumo: "" }, { titulo: " ", requisitos: "" }, DICTIONARY);
    expect(plain.subtitulo).toBe("");
    expect(plain.resumo).toBe("");
    // without job words the profile's order stays and a story with no words is left out
    expect(plain.experiencias[0].topicos).toEqual([
      "Reduzi o fechamento de 3 dias para 4 h, reescrevendo a carga no Airflow com Python.",
      "Mantive o cluster Kafka com 3 brokers",
      "Migrei o ETL (2 meses).",
      "Criei relatórios com Excel.",
      "Montei a API com Java, usando Spring.",
    ]);
  });

  it("an action that already says how continues the list", () => {
    const b = { ...vazio(), experiencias: [{ empresa: "X", cargo: "", periodo: "", local: "", conquistas: [historia({ acao: "Automatizei a carga com scripts", tecnologias: ["Python"] })] }] };
    expect(buildResumeFromStories(b, JOB, DICTIONARY).experiencias[0].topicos).toEqual(["Automatizei a carga com scripts, usando Python."]);
    // a result without the "how": the tags say it; the job names Python twice and has no activities
    const r = { ...vazio(), experiencias: [{ empresa: "X", cargo: "", periodo: "", local: "", conquistas: [historia({ resultado: "Reduzi custos em 30%", tecnologias: ["Python"] })] }] };
    expect(buildResumeFromStories(r, { titulo: "Dev Python", requisitos: "Python" }, DICTIONARY).experiencias[0].topicos).toEqual(["Reduzi custos em 30%, usando Python."]);
  });
});
