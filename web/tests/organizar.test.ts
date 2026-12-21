import { describe, expect, it } from "vitest";
import { cabecalho, frases, historiaDaFrase, marcaResposta, organizar, pareceHistoria, tecnologiasEm, termosDoPerfil } from "@/lib/organizar";
import { ehHistoria, type Historia, linhaXYZ, normalizar, vazio } from "@/lib/perfil";
import { DICTIONARY } from "./support/dictionary";

const termos = termosDoPerfil(vazio(), DICTIONARY);
const historias = (p: ReturnType<typeof organizar>["perfil"]) => p.experiencias.flatMap((e) => e.conquistas.filter(ehHistoria));

const CURRICULO = `
Unimed Caruaru — Engenheiro de Software
mai/2026 – atual | Caruaru, PE
• Desenvolvi a carga bronze em Python com memória constante, com 18 DAGs no Airflow, leitura particionada por ORA_HASH e escrita em Parquet/Arrow.
• Evitei 1.735 reenvios, trocando NOT IN por NOT EXISTS (NULL na subquery) e corrigindo a duplicação por join.
• Migrei o SSO para Keycloak com MFA sem perder requisições (0 de 440 no corte).
Desenvolvedor pleno / IA — Atendi9
jan/2025 – abr/2026
• Migrei MongoDB para PostgreSQL sem parada e sem divergência, em 63 migrações.
• Levei a cobertura do núcleo em Go de 17% para 99% com TDD.
`;

describe("pieces", () => {
  it("splits lines, list items and long lines into sentences", () => {
    expect(frases("• Fiz A. Depois fiz B\n- Fiz C")).toEqual(["Fiz A.", "Depois fiz B", "Fiz C"]);
  });

  it("finds technologies with the dictionary, longest form first, Go only with a capital G", () => {
    expect(tecnologiasEm("Carga com Apache Airflow e Python em Go", termos)).toEqual(["Apache Airflow", "Python", "Go"]);
    expect(tecnologiasEm("vou go embora", termos)).toEqual([]);
  });

  it("tells a story from a plain sentence", () => {
    expect(pareceHistoria("Reduzi o tempo da carga de 12 h para 11 min")).toBe(true);
    expect(pareceHistoria("Migrei o SSO para Keycloak")).toBe(true);
    expect(pareceHistoria("Gosto de trabalhar remoto")).toBe(false);
  });

  it("reads job headings, with the company on either side", () => {
    expect(cabecalho("Unimed Caruaru — Engenheiro de Software", [])).toEqual({ empresa: "Unimed Caruaru", cargo: "Engenheiro de Software", periodo: "" });
    expect(cabecalho("Desenvolvedor pleno / IA — Atendi9", [])).toMatchObject({ empresa: "Atendi9", cargo: "Desenvolvedor pleno / IA" });
    expect(cabecalho("mai/2026 – atual | Caruaru, PE", ["Unimed"])?.periodo).toBe("mai/2026 – atual");
    expect(cabecalho("Evitei 1.735 reenvios trocando NOT IN por NOT EXISTS.", [])).toBeNull();
  });

  it("splits result, how and situation", () => {
    const h = historiaDaFrase("Quando as tabelas fato atrasavam os relatórios, reduzi o SLA de 12 h para 11 min, reescrevendo a carga com Polars e Airflow.", termos);
    expect(h).toMatchObject({
      contexto: "As tabelas fato atrasavam os relatórios",
      resultado: "Reduzi o SLA de 12 h para 11 min",
      acao: "reescrevendo a carga com Polars e Airflow",
    });
    expect(h.tecnologias).toEqual(expect.arrayContaining(["Polars", "Airflow"]));
    expect(linhaXYZ(h)).toBe("Reduzi o SLA de 12 h para 11 min, reescrevendo a carga com Polars e Airflow.");
  });

  it("a problem sentence right before becomes the situation", () => {
    const { perfil } = organizar("A autorização de guias ficou parada de fevereiro a setembro.\nLevantei 46.654 atendimentos represados com SQL distribuído.", vazio(), DICTIONARY);
    expect(historias(perfil)[0].contexto).toBe("A autorização de guias ficou parada de fevereiro a setembro");
  });
});

describe("organizar", () => {
  it("turns a pasted resume into experiences, stories and skills", () => {
    const { perfil, relatorio } = organizar(CURRICULO, vazio(), DICTIONARY);
    expect(perfil.experiencias.map((e) => [e.empresa, e.cargo, e.periodo])).toEqual([
      ["Unimed Caruaru", "Engenheiro de Software", "mai/2026 – atual"],
      ["Atendi9", "Desenvolvedor pleno / IA", "jan/2025 – abr/2026"],
    ]);
    expect(perfil.experiencias[0].conquistas).toHaveLength(3);
    expect(perfil.experiencias[1].conquistas).toHaveLength(2);
    const evitei = historias(perfil).find((h) => h.resultado.startsWith("Evitei"))!;
    expect(evitei).toMatchObject({ resultado: "Evitei 1.735 reenvios", acao: "trocando NOT IN por NOT EXISTS (NULL na subquery) e corrigindo a duplicação por join" });
    expect(relatorio.experienciasNovas).toHaveLength(2);
    expect(relatorio.skillsNovas).toEqual(expect.arrayContaining(["Python", "Airflow", "PostgreSQL", "MongoDB", "Go", "TDD"]));
    expect(perfil.skills.length).toBeGreaterThan(0);
  });

  it("adds to what is there: same text twice adds nothing, nothing is deleted", () => {
    const uma = organizar(CURRICULO, vazio(), DICTIONARY).perfil;
    const { perfil, relatorio } = organizar(CURRICULO, uma, DICTIONARY);
    expect(historias(perfil)).toHaveLength(5);
    expect(relatorio.repetidas).toBe(5);
    expect(relatorio.experienciasNovas).toEqual([]);
  });

  it("skips a story the profile already has as a plain line", () => {
    const base = normalizar({ experiencias: [{ empresa: "Unimed Caruaru", conquistas: ["Evitei 1.735 reenvios trocando NOT IN por NOT EXISTS"] }] });
    const { relatorio } = organizar("Unimed Caruaru — Engenheiro\nEvitei 1.735 reenvios trocando NOT IN por NOT EXISTS.", base, DICTIONARY);
    expect(relatorio.repetidas).toBe(1);
  });

  it("a sentence naming a known company goes to that experience, without a heading", () => {
    const base = normalizar({ experiencias: [{ empresa: "Atendi9" }, { empresa: "Unimed Caruaru" }] });
    const { perfil } = organizar("Na Unimed Caruaru automatizei a conferência de guias com Python.", base, DICTIONARY);
    expect(perfil.experiencias[1].conquistas).toHaveLength(1);
  });

  it("puts text without a heading in the experience chosen next to the box, or in a new one", () => {
    const base = normalizar({ experiencias: [{ empresa: "Atendi9" }, { empresa: "Unimed Caruaru" }] });
    expect(organizar("Reduzi 400 ms por requisição com joins.", base, DICTIONARY, { experiencia: 1 }).perfil.experiencias[1].conquistas).toHaveLength(1);
    const nova = organizar("Reduzi 400 ms por requisição com joins.", base, DICTIONARY, { nova: { empresa: "Beta", cargo: "Dev" } });
    expect(nova.perfil.experiencias.at(-1)).toMatchObject({ empresa: "Beta", cargo: "Dev" });
    expect(nova.perfil.experiencias.at(-1)!.conquistas).toHaveLength(1);
  });

  it("messy lowercase notes: sentences split, company glued to a digit is not a verb", () => {
    const { perfil, relatorio } = organizar(
      "trabalho com dados. a autorização ficou parada meses\nlevantei 46.654 atendimentos represados com SQL no Oracle\nAtendi9 — Desenvolvedor pleno\nfiz os agentes com Claude e MCP",
      vazio(), DICTIONARY,
    );
    const hs = historias(perfil);
    expect(hs.map((h) => h.resultado || h.acao)).toEqual(["Levantei 46.654 atendimentos represados com SQL no Oracle", "Fiz os agentes com Claude e MCP"]);
    expect(hs[0].contexto).toBe("A autorização ficou parada meses");
    expect(hs[1].tecnologias).toEqual(["Claude", "MCP"]);
    expect(perfil.experiencias.map((e) => e.empresa)).toEqual(["", "Atendi9"]);
    expect(relatorio.naoEntendidas).toEqual(["trabalho com dados."]);
  });

  it("lists back what it did not understand and keeps it out of the profile", () => {
    const { perfil, relatorio } = organizar("Gosto de trabalhar com gente boa.", vazio(), DICTIONARY);
    expect(relatorio.naoEntendidas).toEqual(["Gosto de trabalhar com gente boa."]);
    expect(perfil.experiencias).toEqual([]);
  });

  it("asks about the gaps and an answer fills the field of that story", () => {
    const { perfil, relatorio } = organizar("Acme — Desenvolvedor\n2020 – 2022\nAutomatizei a conferência de notas fiscais.", vazio(), DICTIONARY);
    const q = relatorio.perguntas.find((x) => x.campo === "metrica")!;
    expect(q.texto).toContain("Automatizei a conferência de notas fiscais");
    const depois = organizar(`${marcaResposta(q)}de 3 dias para 2 horas por mês`, perfil, DICTIONARY);
    const h = historias(depois.perfil)[0] as Historia;
    expect(h.metrica).toBe("De 3 dias para 2 horas por mês");
    expect(depois.relatorio.completadas).toHaveLength(1);
    expect(depois.relatorio.historias).toHaveLength(0);
    // the number gap is closed, so the next question about it is a different one
    expect(depois.relatorio.perguntas.some((x) => x.historia === h.id && x.campo === "metrica")).toBe(false);
  });

  it("an answer about tools adds them to the story and to the skills", () => {
    const { perfil, relatorio } = organizar("Acme — Dev\nAutomatizei a conferência de notas fiscais em 2 horas.", vazio(), DICTIONARY);
    const daHistoria = relatorio.perguntas.find((x) => x.historia)!; // "Acme — Dev" is a job now, so its period is asked too
    const q = { ...daHistoria, campo: "tecnologias" as const };
    const depois = organizar(`${marcaResposta(q)}Python e Oracle`, perfil, DICTIONARY);
    expect(historias(depois.perfil)[0].tecnologias).toEqual(["Python", "Oracle"]);
    expect(depois.relatorio.skillsNovas).toEqual(["Python", "Oracle"]);
  });

  it("answers about a job's period and role", () => {
    const { perfil, relatorio } = organizar("Acme — Fiz o sistema de notas com Python.", normalizar({ experiencias: [{ empresa: "Acme" }] }), DICTIONARY);
    const periodo = relatorio.perguntas.find((x) => x.campo === "periodo")!;
    const depois = organizar(`${marcaResposta(periodo)}2019 – 2021`, perfil, DICTIONARY);
    expect(depois.perfil.experiencias[0].periodo).toBe("2019 – 2021");
  });

  it("a line saying work was done by hand is the problem the next story solved", () => {
    const { perfil } = organizar("Beta — Dev\nAs conciliações eram feitas à mão toda semana.\nAutomatizei a conciliação com Python.", vazio(), DICTIONARY);
    const h = perfil.experiencias.find((e) => e.empresa === "Beta")!.conquistas[0] as Historia;
    expect(h.contexto).toMatch(/à mão/);
  });
});
