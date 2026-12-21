import { describe, expect, it } from "vitest";
import {
  adicionarSkills,
  cabecalho,
  historiaDaFrase,
  marcaResposta,
  nomeExp,
  organizar,
  pareceHistoria,
  perguntasDaBase,
  tecnologiasEm,
  termosDoPerfil,
  type Pergunta,
  type Relatorio,
} from "@/lib/organizar";
import { ehHistoria, type Historia, normalizar, type PerfilEstruturado, vazio } from "@/lib/perfil";
import { DICTIONARY } from "./support/dictionary";

const terms = termosDoPerfil(vazio(), DICTIONARY);
const emptyReport = (): Relatorio => ({
  historias: [],
  completadas: [],
  experienciasNovas: [],
  skillsNovas: [],
  repetidas: 0,
  naoEntendidas: [],
  perguntas: [],
});
const storiesOf = (p: PerfilEstruturado) => p.experiencias.flatMap((e) => e.conquistas.filter(ehHistoria));
const story = (fields: Partial<Historia>): Historia => ({
  id: "h1",
  contexto: "",
  acao: "",
  resultado: "",
  metrica: "",
  tecnologias: [],
  ...fields,
});

describe("tecnologiasEm", () => {
  it("keeps the longest name when two terms start at the same place", () => {
    expect(tecnologiasEm("Pipelines no AWS Glue", terms)).toEqual(["AWS Glue"]);
  });

  it("skips a shorter term that falls inside a longer one already found", () => {
    expect(tecnologiasEm("Orquestrei com Apache Airflow", terms)).toEqual(["Apache Airflow"]);
  });

  it("lists a name once when two terms find it in different places", () => {
    const caseSensitive = {
      ...DICTIONARY,
      terms: [
        { nome: "Go", formas: ["Go"], area: "" },
        { nome: "go", formas: ["go"], area: "" },
      ],
    };
    expect(tecnologiasEm("go para Go", caseSensitive)).toEqual(["go"]);
  });
});

describe("pareceHistoria", () => {
  it("rejects sentences too short to say anything", () => {
    expect(pareceHistoria("Fiz 3 apps")).toBe(false);
  });

  it("needs at least six words when only a number marks the story", () => {
    expect(pareceHistoria("Projeto com 40 pessoas")).toBe(false);
    expect(pareceHistoria("Projeto da área com 40 pessoas envolvidas")).toBe(true);
  });
});

describe("historiaDaFrase", () => {
  it("takes the situation from a trailing 'porque' clause", () => {
    const h = historiaDaFrase("Migrei o ETL para o Airflow porque a carga falhava toda noite.", terms);
    expect(h).toMatchObject({ contexto: "A carga falhava toda noite", acao: "Migrei o ETL para o Airflow", resultado: "" });
  });

  it("keeps the whole sentence as the result when no action connector follows the result verb", () => {
    const h = historiaDaFrase("Reduzi o custo mensal da nuvem em 30%", terms);
    expect(h).toMatchObject({ resultado: "Reduzi o custo mensal da nuvem em 30%", acao: "" });
  });

  it("does not split at a connector that comes too early", () => {
    const h = historiaDaFrase("Reduzi com Python o tempo da carga", terms);
    expect(h).toMatchObject({ resultado: "Reduzi com Python o tempo da carga", acao: "" });
  });
});

describe("cabecalho", () => {
  it("is not a heading when no part looks like a role and no company or period is known", () => {
    expect(cabecalho("Recife — Pernambuco", [])).toBeNull();
  });

  it("uses a known company and takes the other part as the role", () => {
    expect(cabecalho("Alfa — Beta", ["Alfa"])).toEqual({ empresa: "Alfa", cargo: "Beta", periodo: "" });
  });

  it("reads 'company — role' when neither part looks like a role but there is a period", () => {
    expect(cabecalho("Alfa — Beta (2020 – 2022)", [])).toEqual({ empresa: "Alfa", cargo: "Beta", periodo: "2020 – 2022" });
  });

  it("takes a lone part as the role when it looks like one", () => {
    expect(cabecalho("Engenheiro de Dados (2020 – 2022)", [])).toEqual({ empresa: "", cargo: "Engenheiro de Dados", periodo: "2020 – 2022" });
  });

  it("reads a known company with only a period as that company, with no role", () => {
    expect(cabecalho("Alfa (2020 – 2022)", ["Alfa"])).toEqual({ empresa: "Alfa", cargo: "", periodo: "2020 – 2022" });
  });

  it("is not a heading when nothing is left after the punctuation", () => {
    expect(cabecalho("()", ["-"])).toBeNull();
  });
});

describe("adicionarSkills", () => {
  it("puts a technology the dictionary does not know under 'Outras ferramentas'", () => {
    const p = vazio();
    const rel = emptyReport();
    adicionarSkills(p, ["Ferramenta X"], terms, rel);
    expect(p.skills).toEqual([{ categoria: "Outras ferramentas", itens: "Ferramenta X" }]);
    expect(rel.skillsNovas).toEqual(["Ferramenta X"]);
  });
});

describe("perguntasDaBase", () => {
  it("asks every gap of a story that has no id, since there is nothing to group it by", () => {
    const p = normalizar({ experiencias: [{ empresa: "Alfa", cargo: "Analista", periodo: "2020 – 2022", conquistas: [] }] });
    p.experiencias[0].conquistas.push(story({ id: "", acao: "Criei o painel de vendas", resultado: "Vendas visíveis", tecnologias: ["Excel"] }));
    expect(perguntasDaBase(p).map((q) => q.campo)).toEqual(["metrica", "contexto"]);
  });
});

describe("organizar: headings", () => {
  it("matches a role-only heading to the experience with that role and fills its period", () => {
    const base = normalizar({ experiencias: [{ cargo: "Engenheiro de Dados", conquistas: [] }] });
    const { perfil, relatorio } = organizar("Engenheiro de Dados (2020 – 2022)", base, DICTIONARY);
    expect(perfil.experiencias).toHaveLength(1);
    expect(perfil.experiencias[0].periodo).toBe("2020 – 2022");
    expect(relatorio.experienciasNovas).toEqual([]);
  });

  it("puts a current job on top of the list", () => {
    const base = normalizar({ experiencias: [{ empresa: "Antiga", cargo: "Analista", periodo: "2018 – 2020", conquistas: [] }] });
    const { perfil } = organizar("Beta Varejo — Analista de Dados (2023 – atual)", base, DICTIONARY);
    expect(perfil.experiencias.map((e) => e.empresa)).toEqual(["Beta Varejo", "Antiga"]);
  });

  it("creates the chosen new experience from the role alone when the company is blank", () => {
    const { perfil, relatorio } = organizar("Migrei 40 pipelines para o Airflow.", vazio(), DICTIONARY, { nova: { empresa: "  ", cargo: "Analista de Dados" } });
    expect(perfil.experiencias).toHaveLength(1);
    expect(perfil.experiencias[0]).toMatchObject({ empresa: "", cargo: "Analista de Dados", periodo: "" });
    expect(relatorio.experienciasNovas).toEqual(["Analista de Dados"]);
  });

  it("lists a problem sentence left with no story after it as not understood", () => {
    const { relatorio } = organizar("A carga era manual e lenta.", vazio(), DICTIONARY);
    expect(relatorio.naoEntendidas).toEqual(["A carga era manual e lenta."]);
  });
});

describe("organizar: answers to questions", () => {
  const withStories = () =>
    normalizar({
      experiencias: [
        {
          empresa: "Alfa",
          cargo: "Analista",
          periodo: "2020 – 2022",
          conquistas: [
            story({ id: "h1", acao: "Automatizei o relatório", resultado: "Reduzi o tempo", metrica: "40%" }),
            story({ id: "h2", acao: "Criei o painel de vendas" }),
          ],
        },
      ],
    });

  it("fills the tools of the story with the id, splitting unknown names", () => {
    const { perfil, relatorio } = organizar("[#h2 tecnologias] Ferramenta interna e planilhas", withStories(), DICTIONARY);
    const h2 = storiesOf(perfil).find((h) => h.id === "h2")!;
    expect(h2.tecnologias).toEqual(["Ferramenta interna", "planilhas"]);
    expect(relatorio.completadas.map((c) => [c.historia.id, c.campo])).toEqual([["h2", "tecnologias"]]);
    expect(relatorio.skillsNovas).toEqual(["Ferramenta interna", "planilhas"]);
  });

  it("appends to a field that already has text and capitalizes a new one", () => {
    const { perfil } = organizar("[#h1 metrica] de 2 h para 10 min\n[#h2 contexto] o time fazia tudo à mão\n[#h2 resultado] vendas visíveis por dia", withStories(), DICTIONARY);
    const [h1, h2] = storiesOf(perfil);
    expect(h1.metrica).toBe("40%; de 2 h para 10 min");
    expect(h2.contexto).toBe("O time fazia tudo à mão");
    expect(h2.resultado).toBe("Vendas visíveis por dia");
  });

  it("answers only the period or the role of an experience", () => {
    const base = normalizar({ experiencias: [{ empresa: "Alfa", conquistas: [] }] });
    const { perfil, relatorio } = organizar("[#exp:Alfa metrica] 40%\n[#exp:Alfa cargo] Analista", base, DICTIONARY);
    expect(perfil.experiencias[0]).toMatchObject({ empresa: "Alfa", cargo: "Analista" });
    expect(relatorio.naoEntendidas).toEqual(["40%"]);
  });

  it("applies an answer to an experience whose name has spaces (company — role)", () => {
    const base = normalizar({ experiencias: [{ empresa: "Alfa Tech", cargo: "Analista de Dados", conquistas: [] }] });
    const mark = marcaResposta({ experiencia: nomeExp(base.experiencias[0]), campo: "periodo", texto: "" } satisfies Pergunta);
    expect(mark).toBe("[#exp:Alfa Tech — Analista de Dados periodo] ");
    const { perfil, relatorio } = organizar(`${mark}2021 – 2024`, base, DICTIONARY);
    expect(perfil.experiencias[0].periodo).toBe("2021 – 2024");
    expect(relatorio.naoEntendidas).toEqual([]);
  });

  it("does not apply an empty answer, a story field to an experience or an experience field to a story", () => {
    const base = withStories();
    const { perfil, relatorio } = organizar("[#h1 metrica]   \n[#exp:Alfa metrica] 40%\n[#h1 periodo] 2020 – 2022\n[#h9 metrica] 10%", base, DICTIONARY);
    expect(relatorio.completadas).toEqual([]);
    expect(perfil.experiencias[0].periodo).toBe("2020 – 2022");
    expect(storiesOf(perfil).map((h) => h.metrica)).toEqual(["40%", ""]);
    // the text after an unapplied mark is read as loose text
    expect(relatorio.naoEntendidas).toEqual(["40%", "10%"]);
  });
});
