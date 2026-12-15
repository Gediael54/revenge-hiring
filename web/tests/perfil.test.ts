import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { deTexto, normalizar, paraTexto, vazio, type PerfilEstruturado } from "@/lib/perfil";

// Formato próprio: uma linha por fato, tópicos da mesma experiência em linhas seguidas.
const FORMATO_PROPRIO = `Contatos | Nome | Ana Teste
Contatos | Cidade | Recife, PE
Contatos | E-mail | [PREENCHER]
Contatos | GitHub | https://github.com/ana-teste
Resumo | Engenheira de dados com 4 anos de experiência em saúde.
Skills | Linguagens | Python, Java (Spring), SQL
Skills | Infra | Docker, GitLab CI/CD
Experiência | Hospital Exemplo | [CARGO: PREENCHER] | mai/2026 – atual | Levantou 40.000 atendimentos represados; reconciliou com o relatório oficial
Experiência | Hospital Exemplo | | | Evitou 1.700 reenvios trocando NOT IN por NOT EXISTS
Experiência | Clínica Beta | Desenvolvedora júnior | 2023 – 2024 | API Go com Kafka; relatórios no MongoDB
Formação | [PREENCHER: curso, instituição] (em andamento)
Idiomas | Português nativo | Inglês [PREENCHER nível]
Preferências | Remoto | CLT ou PJ | a partir de R$ 3.000`;

// Planilha importada: grupo | cabeçalho da coluna | valores.
const FORMATO_PLANILHA = `Contatos | Nome Completo | Bruno Exemplo
Contatos | Telefone / WhatsApp | (81) 90000-0000
Contatos | Cidade / Estado | Caruaru/PE
Contatos | Portfólio / GitHub | https://www.github.com/bruno-exemplo
Resumo Profissional | Resumo / Objetivo Profissional | Analista de dados com 3 anos em BI.
Skills | Habilidades Técnicas (Hard Skills: SQL, Python, Power BI, Excel, etc.) | Polars, DuckDB, SQL Avançado
Skills | Competências Comportamentais (Soft Skills) | Comunicação com a diretoria
Experiências Profissionais | Experiência 1 (Empresa, Cargo, Período, Atividades e Resultados) | Operadora Exemplo | Analista de Dados Pleno | Jan/2024 – Atual | Substituiu o Snowflake por Lakehouse (~100 GB); reduziu o SLA de 12 horas para 11 minutos (consumo D-0; diretoria)
Experiências Profissionais | Experiência 2 (Empresa, Cargo, Período, Atividades e Resultados) | Operadora Exemplo | Estagiário de Dados | Jan/2023 – Dez/2023 | Automatizou indicadores com triggers
Formação e Qualificações | Formação Acadêmica (Curso, Instituição, Período / Status) | MBA em Data Science – USP/ESALQ (Prev. 2027); Bacharelado em Computação – UNIFAVIP (Concluído em 2024)
Formação e Qualificações | Certificações e Cursos Complementares | Power BI para BI (Academia, 2025)
Formação e Qualificações | Idiomas | Inglês e Espanhol
Extras | Projetos de Destaque (descrição e links) | Retenção (Churn): painéis com clusterização de beneficiários https://exemplo.com/churn

Agentes de IA: servidores MCP e Skills para automação analítica`;

const EXEMPLO = readFileSync(join(__dirname, "../../tests/fixtures/perfil_exemplo.md"), "utf8");

// rótulos de seção e cabeçalhos da planilha: não são fatos, podem sumir
const NAO_FATOS =
  /^(contatos|nome|completo|telefone|whatsapp|cidade|estado|portfolio|github|e-mail|resumo|profissional|objetivo|skills|habilidades|tecnicas|hard|etc|experiencia|experiencias|profissionais|empresa|cargo|periodo|atividades|resultados|formacao|qualificacoes|academica|instituicao|status|certificacoes|cursos|complementares|idiomas|extras|projetos|destaque|descricao|links|preencher|curso|nivel)$/;

const palavras = (t: string) =>
  t
    .replace(/\[[^\]]*PREENCHER[^\]]*\]/gi, "")
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .split(/[^a-z0-9@.:/_-]+/)
    .map((w) => w.replace(/^[.:/_-]+|[.:/_-]+$/g, ""))
    .filter((w) => w.length >= 2);

function fatosPerdidos(original: string, gerado: string): string[] {
  const saida = new Set(palavras(gerado));
  // a dica da coluna da planilha ("Hard Skills: SQL, Python, Excel, etc.") não é fato
  const semDicas = original.replace(/\([^)]*etc\.?\)/g, "");
  return [...new Set(palavras(semDicas))].filter((w) => !NAO_FATOS.test(w) && !saida.has(w));
}

describe("deTexto e paraTexto: ida e volta", () => {
  it.each([
    ["formato próprio", FORMATO_PROPRIO],
    ["planilha importada", FORMATO_PLANILHA],
    ["exemplo do robô", EXEMPLO],
  ])("%s: nenhum fato se perde e a segunda volta é estável", (_, texto) => {
    const lido = deTexto(texto);
    const gerado = paraTexto(lido);
    expect(fatosPerdidos(texto, gerado)).toEqual([]);
    expect(gerado).not.toMatch(/PREENCHER/);
    expect(deTexto(gerado)).toEqual(lido);
    expect(paraTexto(deTexto(gerado))).toBe(gerado);
  });

  it("formato próprio: seções, continuação de experiência e placeholders", () => {
    const p = deTexto(FORMATO_PROPRIO);
    expect(p.contatos).toMatchObject({ nome: "Ana Teste", cidade: "Recife, PE", email: "", github: "https://github.com/ana-teste" });
    expect(p.skills).toEqual([
      { categoria: "Linguagens", itens: "Python, Java (Spring), SQL" },
      { categoria: "Infra", itens: "Docker, GitLab CI/CD" },
    ]);
    expect(p.experiencias).toHaveLength(2);
    expect(p.experiencias[0]).toEqual({
      empresa: "Hospital Exemplo", cargo: "", periodo: "mai/2026 – atual", local: "",
      // tópicos já escritos um por linha ficam inteiros, mesmo com ";"
      conquistas: ["Levantou 40.000 atendimentos represados; reconciliou com o relatório oficial", "Evitou 1.700 reenvios trocando NOT IN por NOT EXISTS"],
    });
    expect(p.experiencias[1].conquistas).toEqual(["API Go com Kafka", "relatórios no MongoDB"]);
    expect(p.formacao).toEqual([{ curso: "", instituicao: "", periodo: "", status: "em andamento" }]);
    expect(p.idiomas).toEqual([{ idioma: "Português", nivel: "nativo" }, { idioma: "Inglês", nivel: "" }]);
    expect(p.preferencias_texto).toBe("Preferências | Remoto | CLT ou PJ | a partir de R$ 3.000");
  });

  it("planilha: cabeçalhos da coluna saem, grupos viram a seção certa, frases viram tópicos", () => {
    const p = deTexto(FORMATO_PLANILHA);
    expect(p.contatos).toMatchObject({ nome: "Bruno Exemplo", telefone: "(81) 90000-0000", cidade: "Caruaru/PE", github: "https://www.github.com/bruno-exemplo" });
    expect(p.resumo).toBe("Analista de dados com 3 anos em BI.");
    expect(p.skills[0]).toEqual({ categoria: "Habilidades Técnicas", itens: "Polars, DuckDB, SQL Avançado" });
    expect(p.skills[1].categoria).toBe("Competências Comportamentais (Soft Skills)");
    expect(p.experiencias.map((e) => [e.empresa, e.cargo, e.periodo])).toEqual([
      ["Operadora Exemplo", "Analista de Dados Pleno", "Jan/2024 – Atual"],
      ["Operadora Exemplo", "Estagiário de Dados", "Jan/2023 – Dez/2023"],
    ]);
    // ";" dentro de parênteses não separa
    expect(p.experiencias[0].conquistas).toEqual([
      "Substituiu o Snowflake por Lakehouse (~100 GB)",
      "reduziu o SLA de 12 horas para 11 minutos (consumo D-0; diretoria)",
    ]);
    expect(p.formacao).toEqual([
      { curso: "MBA em Data Science", instituicao: "USP/ESALQ", periodo: "", status: "Prev. 2027" },
      { curso: "Bacharelado em Computação", instituicao: "UNIFAVIP", periodo: "", status: "Concluído em 2024" },
    ]);
    expect(p.certificacoes).toEqual(["Power BI para BI (Academia, 2025)"]);
    expect(p.idiomas).toEqual([{ idioma: "Inglês", nivel: "" }, { idioma: "Espanhol", nivel: "" }]);
    expect(p.projetos).toEqual([
      { nome: "Retenção (Churn)", descricao: "painéis com clusterização de beneficiários", link: "https://exemplo.com/churn" },
      { nome: "Agentes de IA", descricao: "servidores MCP e Skills para automação analítica", link: "" },
    ]);
    expect(p.preferencias_texto).toBe("");
  });

  it("exemplo do robô: cargo antes da empresa é reconhecido", () => {
    const p = deTexto(EXEMPLO);
    expect(p.experiencias[0]).toMatchObject({ empresa: "Operadora de Saúde Exemplo", cargo: "Analista de Dados", periodo: "2023 - atual" });
    expect(p.experiencias[0].conquistas).toHaveLength(3);
    expect(p.formacao[1]).toEqual({ curso: "MBA em Data Science & Analytics", instituicao: "USP/ESALQ", periodo: "", status: "em andamento" });
    expect(p.formacao[0].periodo).toBe("2019 - 2023");
    expect(p.idiomas).toEqual([{ idioma: "Inglês", nivel: "intermediário" }]);
  });
});

describe("deTexto: entradas soltas", () => {
  it("texto livre vai inteiro para Outras informações", () => {
    const livre = "Sou desenvolvedor há 5 anos.\nGosto de Python e dados.";
    const p = deTexto(livre);
    expect(p.preferencias_texto).toBe(livre);
    expect(paraTexto(p)).toBe("Outras informações | Sou desenvolvedor há 5 anos.\nOutras informações | Gosto de Python e dados.");
    expect(deTexto(paraTexto(p)).preferencias_texto).toBe(livre);
  });

  it("linhas desconhecidas, contatos repetidos e rótulos fora de Contatos", () => {
    const p = deTexto(
      "Nome | Pessoa Teste\nE-mail | p@t.local\nContatos | Nome | Outro Nome\nContatos | Fax | 1234\nContatos | solto\nHobbies | xadrez\n",
    );
    expect(p.contatos.nome).toBe("Pessoa Teste");
    expect(p.contatos.email).toBe("p@t.local");
    expect(p.preferencias_texto.split("\n")).toEqual(["Contatos | Nome | Outro Nome", "Contatos | Fax | 1234", "Contatos | solto", "Hobbies | xadrez"]);
  });

  it("vazio e só espaços dão o perfil vazio", () => {
    expect(deTexto("")).toEqual(vazio());
    expect(deTexto("  \n\n ")).toEqual(vazio());
    expect(paraTexto(vazio())).toBe("");
  });

  it("continuações: resumo, certificações, tópicos com marcador e texto após seção conhecida", () => {
    const p = deTexto(
      [
        "Resumo | Primeira frase.",
        "Segunda frase.",
        "Certificações | AWS; Azure",
        "GCP",
        "Experiência | Empresa: Acme | Cargo: Dev",
        "- fez X",
        "• fez Y",
        "Skills | Python",
        "texto depois de skills",
        "Outras informações | nota",
        "continua a nota",
      ].join("\n"),
    );
    expect(p.resumo).toBe("Primeira frase.\nSegunda frase.");
    expect(p.certificacoes).toEqual(["AWS", "Azure", "GCP"]);
    expect(p.experiencias).toEqual([{ empresa: "Acme", cargo: "Dev", periodo: "", local: "", conquistas: ["fez X", "fez Y"] }]);
    expect(p.skills).toEqual([{ categoria: "", itens: "Python" }]);
    expect(p.preferencias_texto).toBe("texto depois de skills\nnota\ncontinua a nota");
  });

  it("formatos posicionais e rotulados de formação, idiomas e projetos", () => {
    const p = deTexto(
      [
        "Formação | Ciência da Computação | UFPE | 2018 - 2022 | concluído",
        "Formação | Curso: Técnico | Instituição: IFPE | Situação: trancado",
        "Idiomas | Inglês (avançado); Espanhol: básico, Libras",
        "Idiomas | Francês | Nível: leitura",
        "Projetos | Bot de vagas | Busca vagas todo dia | https://github.com/x/bot",
        "Projetos | Nome: Painel | Descrição: Power BI | Link: https://p.com",
        "Experiência | Acme | Dev | sem período informado aqui com texto longo demais",
        "Experiência | Beta | Dev | 2020 | Local: Recife",
      ].join("\n"),
    );
    expect(p.formacao).toEqual([
      { curso: "Ciência da Computação", instituicao: "UFPE", periodo: "2018 - 2022", status: "concluído" },
      { curso: "Técnico", instituicao: "IFPE", periodo: "", status: "trancado" },
    ]);
    expect(p.idiomas).toEqual([
      { idioma: "Inglês", nivel: "avançado" },
      { idioma: "Espanhol", nivel: "básico" },
      { idioma: "Libras", nivel: "" },
      { idioma: "Francês", nivel: "leitura" },
    ]);
    expect(p.projetos).toEqual([
      { nome: "Bot de vagas", descricao: "Busca vagas todo dia", link: "https://github.com/x/bot" },
      { nome: "Painel", descricao: "Power BI", link: "https://p.com" },
    ]);
    expect(p.experiencias[0]).toMatchObject({ empresa: "Acme", cargo: "Dev", periodo: "", conquistas: ["sem período informado aqui com texto longo demais"] });
    expect(p.experiencias[1]).toMatchObject({ empresa: "Beta", local: "Recife", periodo: "2020" });
  });
});

describe("paraTexto", () => {
  it("omite campos vazios, recua conquistas e não deixa | nem placeholder nos valores", () => {
    const p: PerfilEstruturado = {
      ...vazio(),
      contatos: { ...vazio().contatos, nome: "Ana", linkedin: "https://linkedin.com/in/ana", portfolio: "  " },
      resumo: "Linha 1\n\nLinha 2",
      skills: [{ categoria: "", itens: "Python | SQL" }, { categoria: "", itens: "" }],
      experiencias: [
        { empresa: "Acme", cargo: "", periodo: "2024", local: "", conquistas: ["Conquistei X\nem duas linhas", "", "[PREENCHER]"] },
        { empresa: "", cargo: "", periodo: "", local: "", conquistas: [""] },
        { empresa: "", cargo: "", periodo: "", local: "", conquistas: ["só tópico"] },
      ],
      formacao: [{ curso: "CC", instituicao: "", periodo: "", status: "" }],
      certificacoes: ["", "AWS"],
      idiomas: [{ idioma: "Inglês", nivel: "B2" }, { idioma: "", nivel: "fluente" }],
      projetos: [{ nome: "", descricao: "", link: "https://x.com" }],
      preferencias_texto: "Prefiro remoto\n- tópico solto\nChave | valor [PREENCHER]",
    };
    expect(paraTexto(p)).toBe(
      [
        "Contatos | Nome | Ana",
        "Contatos | LinkedIn | https://linkedin.com/in/ana",
        "Resumo | Linha 1",
        "Resumo | Linha 2",
        "Skills | Python / SQL",
        "Experiência | Empresa: Acme | Período: 2024",
        "  - Conquistei X em duas linhas",
        "Experiência",
        "  - só tópico",
        "Formação | Curso: CC",
        "Certificações | AWS",
        "Idiomas | Inglês | Nível: B2",
        "Idiomas | Nível: fluente",
        "Projetos | Link: https://x.com",
        "Outras informações | Prefiro remoto",
        "Outras informações | - tópico solto",
        "Chave | valor",
      ].join("\n"),
    );
  });
});

describe("normalizar", () => {
  it("completa campos faltando e ignora tipos errados", () => {
    const p = normalizar({
      contatos: { nome: "Ana", email: 3 },
      resumo: ["x"],
      skills: [{ categoria: "Dados" }],
      experiencias: [{ empresa: "Acme", conquistas: ["a", 2, null] }, "lixo"],
      formacao: [{}],
      certificacoes: "AWS",
      idiomas: [{ idioma: "Inglês" }],
      projetos: [{ nome: "Bot" }],
      preferencias_texto: null,
    });
    expect(p.contatos).toEqual({ ...vazio().contatos, nome: "Ana", email: "3" });
    expect(p.resumo).toBe("");
    expect(p.skills).toEqual([{ categoria: "Dados", itens: "" }]);
    expect(p.experiencias).toEqual([
      { empresa: "Acme", cargo: "", periodo: "", local: "", conquistas: ["a", "2", ""] },
      { empresa: "", cargo: "", periodo: "", local: "", conquistas: [] },
    ]);
    expect(p.formacao).toEqual([{ curso: "", instituicao: "", periodo: "", status: "" }]);
    expect(p.certificacoes).toEqual([]);
    expect(p.idiomas).toEqual([{ idioma: "Inglês", nivel: "" }]);
    expect(p.projetos).toEqual([{ nome: "Bot", descricao: "", link: "" }]);
    expect(normalizar(null)).toEqual(vazio());
    expect(normalizar([1, 2])).toEqual(vazio());
  });
});
