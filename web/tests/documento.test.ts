import { describe, expect, it } from "vitest";
import { ehDocumento, lerDocumento } from "@/lib/documento";
import { ehHistoria, normalizar, vazio } from "@/lib/perfil";
import { DICTIONARY } from "./support/dictionary";

// an invented resume in the common Brazilian layout: role line, then "Company - dates - place"
const CV = `Maria Exemplo
Data Engineer | Python • Airflow • AWS
Recife, PE | (81) 91234-5678 | maria@exemplo.com | linkedin.com/in/mariaexemplo | github.com/mariaexemplo
Resumo
Engenheira de dados com 4 anos de experiência em pipelines e BI.
Experiência
Engenheira de Dados
Alfa Pagamentos - Março de 2022 - Presente - Recife, PE
Atuação no time de dados da área financeira.
Migrei 40 pipelines do cron para o Airflow, reduzindo falhas em 70%.
Analista de BI
Beta Varejo | jan/2020 – fev/2022
• Dashboards de vendas para a diretoria.
Formação Acadêmica
Bacharelado em Sistemas de Informação
Universidade Exemplo - 2016 - 2020
MBA em Engenharia de Dados
Escola Exemplo - 2025 - 2099
Competências
SQL, Python, Liderança
Idiomas
Inglês (Avançado)
Espanhol - Básico
Certificações
AWS Cloud Practitioner
Projetos
Painel da Copa - dashboard de jogos - github.com/mariaexemplo/copa`;

describe("lerDocumento", () => {
  it("recognizes a document by its section headings", () => {
    expect(ehDocumento(CV)).toBe(true);
    expect(ehDocumento("Migrei 40 pipelines para o Airflow.\nGosto de café.")).toBe(false);
  });

  it("puts each part of a resume in its place", () => {
    const { perfil: p, relatorio } = lerDocumento(CV, vazio(), DICTIONARY);
    expect(p.contatos).toMatchObject({
      nome: "Maria Exemplo",
      email: "maria@exemplo.com",
      telefone: "(81) 91234-5678",
      cidade: "Recife, PE",
      linkedin: "linkedin.com/in/mariaexemplo",
      github: "github.com/mariaexemplo",
    });
    expect(p.resumo).toMatch(/^Engenheira de dados com 4 anos/);
    expect(p.experiencias.map((e) => [e.empresa, e.cargo, e.periodo, e.local])).toEqual([
      ["Alfa Pagamentos", "Engenheira de Dados", "Março de 2022 – Presente", "Recife, PE"],
      ["Beta Varejo", "Analista de BI", "jan/2020 – fev/2022", ""],
    ]);
    const [alfa, beta] = p.experiencias;
    expect(alfa.conquistas[0]).toBe("Atuação no time de dados da área financeira.");
    expect(ehHistoria(alfa.conquistas[1]) && alfa.conquistas[1].tecnologias).toContain("Airflow");
    expect(beta.conquistas).toEqual(["Dashboards de vendas para a diretoria."]);
    expect(p.formacao).toEqual([
      { curso: "Bacharelado em Sistemas de Informação", instituicao: "Universidade Exemplo", periodo: "2016 – 2020", status: "Concluído" },
      { curso: "MBA em Engenharia de Dados", instituicao: "Escola Exemplo", periodo: "2025 – 2099", status: "Em andamento" },
    ]);
    expect(p.idiomas).toEqual([
      { idioma: "Inglês", nivel: "Avançado" },
      { idioma: "Espanhol", nivel: "Básico" },
    ]);
    expect(p.certificacoes).toEqual(["AWS Cloud Practitioner"]);
    expect(p.projetos[0]).toMatchObject({ nome: "Painel da Copa", link: "github.com/mariaexemplo/copa" });
    const skills = p.skills.map((g) => g.itens).join(", ");
    for (const s of ["SQL", "Python", "Airflow", "AWS", "Liderança"]) expect(skills).toContain(s);
    expect(relatorio.preenchidos).toEqual(expect.arrayContaining(["Resumo", "2 formações", "2 idiomas", "1 certificação", "1 projeto"]));
  });

  it("fills only what is empty and never duplicates when read again", () => {
    const meu = normalizar({ contatos: { nome: "Maria E.", email: "outro@exemplo.com" }, resumo: "O meu resumo." });
    const uma = lerDocumento(CV, meu, DICTIONARY).perfil;
    expect(uma.contatos.nome).toBe("Maria E.");
    expect(uma.contatos.email).toBe("outro@exemplo.com");
    expect(uma.contatos.telefone).toBe("(81) 91234-5678");
    expect(uma.resumo).toBe("O meu resumo.");
    const duas = lerDocumento(CV, uma, DICTIONARY);
    expect(duas.perfil).toEqual(uma);
    expect(duas.relatorio.experienciasNovas).toEqual([]);
  });
});
