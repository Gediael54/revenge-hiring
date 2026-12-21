import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import type { SupabaseClient } from "@supabase/supabase-js";
import { describe, expect, it, vi } from "vitest";
import {
  answerQuestion,
  baseTerms,
  buildQuestions,
  canonical,
  findGaps,
  GAP_KINDS,
  type Gap,
  type GapKind,
  dismissedKeys,
  isNegative,
  jobDemand,
  jobQuestions,
  loadInterviewQuestions,
  missingJobTerms,
  parseQuestion,
  parseSalary,
  parseWorkModes,
  type ProfileState,
  profileMap,
  profileState,
  type Question,
  type QuestionRow,
  summarize,
} from "@/lib/interview";
import { ehHistoria, historia, vazio, type Historia, type PerfilEstruturado } from "@/lib/perfil";
import { DICTIONARY } from "./support/dictionary";

/** The seeded rows, read from the migration itself: the tests check the data the site really asks. */
function seededRows(): QuestionRow[] {
  // every migration that seeds interview_questions
  const sql = ["20261217140000_interview_questions.sql", "20261221110000_city_and_affirmative_rules.sql"]
    .map((f) => readFileSync(resolve(process.cwd(), "../supabase/migrations", f), "utf8"))
    .join("\n");
  const s = "'((?:[^']|'')*)'";
  const row = new RegExp(`\\('(\\w+)', (\\d+), ${s},\\s*${s},\\s*${s}\\)`, "g");
  return [...sql.matchAll(row)].map((m) => ({
    gap: m[1] as GapKind,
    priority: Number(m[2]),
    label: m[3],
    template: m[4],
    hint: m[5],
    enabled: true,
  }));
}
const ROWS = seededRows();

const story = (h: Partial<Historia>) => historia({ id: h.id ?? "s1", acao: "Automatizei a conciliação", resultado: "", contexto: "", metrica: "", tecnologias: [], ...h });
const complete = (id: string) => story({ id, contexto: "Era manual", resultado: "Reduzi o fechamento em 40%", tecnologias: ["Python"] });

function state(base: Partial<PerfilEstruturado> = {}, extra: Partial<ProfileState> = {}): ProfileState {
  return {
    base: { ...vazio(), contatos: { ...vazio().contatos, cidade: "Recife" }, ...base },
    roles: "Engenheiro de Dados",
    workModes: ["Remoto"],
    minimumSalary: 8000,
    acceptedCities: [],
    ...extra,
  };
}
const exp = (conquistas: PerfilEstruturado["experiencias"][number]["conquistas"], extra = {}) => ({
  empresa: "Alfa", cargo: "Analista", periodo: "2020 – atual", local: "", conquistas, ...extra,
});
const full = () => state({ experiencias: [exp([complete("s1")])] });
const only = (st: ProfileState, demand = []) => buildQuestions(findGaps(st, demand), ROWS);

describe("the seeded question table", () => {
  it("has one enabled row per gap kind, in the owner's order", () => {
    expect(ROWS.map((r) => r.gap).sort()).toEqual([...GAP_KINDS].sort());
    const p = (g: GapKind) => ROWS.find((r) => r.gap === g)!.priority;
    // missing roles > experience without stories > story without number > technology the jobs ask for
    expect(p("roles")).toBeLessThan(p("experience_without_stories"));
    expect(p("experience_without_stories")).toBeLessThan(p("story_metric"));
    expect(p("story_metric")).toBeLessThan(p("job_technology"));
    expect(new Set(ROWS.map((r) => r.priority)).size).toBe(ROWS.length);
  });
});

describe("each gap becomes its question", () => {
  it("a complete profile has no gap", () => {
    expect(findGaps(full())).toEqual([]);
  });

  it.each<[string, ProfileState, Partial<Question>]>([
    ["missing roles", state({ experiencias: [exp([complete("s1")])] }, { roles: " " }), { kind: "roles", text: "Quais cargos você procura? Separe por vírgula." }],
    ["no work mode", state({ experiencias: [exp([complete("s1")])] }, { workModes: [] }), { kind: "work_mode", text: "Como você quer trabalhar: remoto, híbrido ou presencial?" }],
    ["no experience", state(), { kind: "first_experience", text: "Onde você trabalha ou trabalhou? Empresa, cargo e período, um por linha." }],
    [
      "experience without stories",
      state({ experiencias: [exp(["uma linha solta"])] }),
      { kind: "experience_without_stories", experience: 0, key: "experience_without_stories:Alfa — Analista", text: "Conte uma coisa que você fez em Alfa — Analista: o que fez, como e o que mudou depois." },
    ],
    [
      "story without number",
      state({ experiencias: [exp([story({ id: "s9", contexto: "x", resultado: "Melhorei o deploy", tecnologias: ["Python"] })])] }),
      { kind: "story_metric", story: "s9", key: "story_metric:s9", text: 'Teve número em "Melhorei o deploy"? Tempo antes e depois, %, volume, R$, pessoas atendidas…' },
    ],
    ["experience without role", state({ experiencias: [exp([complete("s1")], { cargo: "" })] }), { kind: "experience_role", experience: 0, text: "Qual era o seu cargo em Alfa?" }],
    ["experience without period", state({ experiencias: [exp([complete("s1")], { periodo: "" })] }), { kind: "experience_period", text: "Qual o período em Alfa?" }],
    [
      "story without context",
      state({ experiencias: [exp([story({ resultado: "Reduzi 40%", tecnologias: ["SQL"] })])] }),
      { kind: "story_context", text: 'Qual era a situação ou o problema antes de "Reduzi 40%"?' },
    ],
    [
      "story without result",
      state({ experiencias: [exp([story({ contexto: "x", metrica: "3 h", tecnologias: ["SQL"] })])] }),
      { kind: "story_result", text: 'O que mudou depois de "Automatizei a conciliação"? Para o time, o cliente ou o negócio.' },
    ],
    [
      "story without technologies",
      state({ experiencias: [exp([story({ contexto: "x", resultado: "Reduzi 40%" })])] }),
      { kind: "story_technologies", text: 'Com quais ferramentas ou tecnologias você fez "Reduzi 40%"?' },
    ],
    ["no city", state({ experiencias: [exp([complete("s1")])], contatos: vazio().contatos }), { kind: "city", text: "Em que cidade você mora?" }],
    ["no minimum salary", state({ experiencias: [exp([complete("s1")])] }, { minimumSalary: 0 }), { kind: "salary", text: "Qual o salário mínimo que você aceita, por mês?", hint: "Ex.: R$ 8.000" }],
  ])("%s", (_, st, expected) => {
    const qs = only(st);
    expect(qs).toHaveLength(1);
    expect(qs[0]).toMatchObject(expected);
  });

  it("a technology the jobs ask for and the base lacks", () => {
    const qs = buildQuestions(findGaps(full(), [{ term: "Apache Kafka", jobs: 3 }]), ROWS);
    expect(qs).toEqual([
      expect.objectContaining({ kind: "job_technology", term: "Apache Kafka", jobs: 3, key: "job_technology:Apache Kafka", text: "Você tem história com Apache Kafka? Conte o que você fez com essa tecnologia." }),
    ]);
  });

  it("an experience named only by its role asks for its period by the role", () => {
    expect(only(state({ experiencias: [exp([complete("s1")], { empresa: "", periodo: "" })] }))[0]).toMatchObject({ kind: "experience_period", text: "Qual o período em Analista?" });
  });

  it("several stories without number keep the profile order", () => {
    const st = state({ experiencias: [exp([story({ id: "b", contexto: "x", tecnologias: ["SQL"], resultado: "B" }), story({ id: "a", contexto: "x", tecnologias: ["SQL"], resultado: "A" })])] });
    expect(only(st).map((q) => q.key)).toEqual(["story_metric:b", "story_metric:a"]);
  });

  it("an unnamed experience asks nothing about itself", () => {
    expect(only(state({ experiencias: [exp([complete("s1")]), exp([], { empresa: "", cargo: "" })] }))).toEqual([]);
  });

  it("orders by priority, then by profile order", () => {
    const st = state(
      { experiencias: [exp([story({ id: "a", contexto: "x", tecnologias: ["SQL"] })]), exp([], { empresa: "Beta", cargo: "", periodo: "" })] },
      { roles: "", minimumSalary: 0 },
    );
    expect(buildQuestions(findGaps(st, [{ term: "Kafka", jobs: 1 }]), ROWS).map((q) => q.key)).toEqual([
      "roles:",
      "experience_without_stories:Beta",
      "story_metric:a",
      "job_technology:Kafka",
      "experience_role:Beta",
      "experience_period:Beta",
      "story_result:a",
      "salary:",
    ]);
  });

  it("skips dismissed gaps and disabled rows", () => {
    const st = state({ experiencias: [exp([complete("s1")])] }, { roles: "", minimumSalary: 0 });
    const rows = ROWS.map((r) => (r.gap === "salary" ? { ...r, enabled: false } : r));
    expect(buildQuestions(findGaps(st), rows, new Set(["roles:"]))).toEqual([]);
  });
});

describe("the profile map", () => {
  it("lists every part with how many gaps it has, in the table's order", () => {
    const gaps: Gap[] = findGaps(state({}, { roles: "" }));
    const rows = [...ROWS].reverse().map((r) => (r.gap === "city" ? { ...r, enabled: false } : r));
    const map = profileMap(gaps, rows);
    expect(map[0]).toEqual({ kind: "roles", label: "Cargos que você procura", missing: 1, enabled: true });
    expect(map.find((m) => m.kind === "first_experience")!.missing).toBe(1);
    expect(map.find((m) => m.kind === "salary")!.missing).toBe(0);
    expect(map.find((m) => m.kind === "city")!.enabled).toBe(false);
  });
});

describe("technologies of the base and of the jobs", () => {
  const base: PerfilEstruturado = {
    ...vazio(),
    skills: [{ categoria: "Dados", itens: "Python, dbt (Core)" }],
    experiencias: [exp([story({ acao: "Orquestrei cargas no Airflow", tecnologias: ["Spark"] }), "Montei painéis em Power BI", ""])],
  };

  it("canonical names come from the dictionary", () => {
    expect(canonical("airflow", DICTIONARY)).toBe("Apache Airflow");
    expect(canonical("Coisa Própria", DICTIONARY)).toBe("Coisa Própria");
  });

  it("the base has skills, story technologies and what the achievements name", () => {
    const have = baseTerms(base, DICTIONARY);
    for (const t of ["python", "dbt", "spark", "apache airflow", "power bi"]) expect(have).toContain(t);
  });

  it("a job's missing terms, in its wording, once each", () => {
    expect(missingJobTerms({ titulo: "Engenheiro de Dados", requisitos: "Python, Kafka, Airflow, Snowflake, Kafka", atividades: "Kafka" }, base, DICTIONARY)).toEqual(["Kafka", "Snowflake"]);
    expect(missingJobTerms({ titulo: "Dev", requisitos: "" }, base, DICTIONARY)).toEqual([]);
  });

  it("demand over the jobs: most asked first, ties by name, limited", () => {
    const jobs = [
      { titulo: "A", requisitos: "Kafka, Snowflake" },
      { titulo: "B", requisitos: "Apache Kafka, Docker" },
      { titulo: "C", requisitos: "Python" },
    ];
    expect(jobDemand(jobs, base, DICTIONARY)).toEqual([
      { term: "Kafka", jobs: 2 },
      { term: "Docker", jobs: 1 },
      { term: "Snowflake", jobs: 1 },
    ]);
    expect(jobDemand(jobs, base, DICTIONARY, 1)).toHaveLength(1);
  });
});

describe("loadInterviewQuestions", () => {
  const client = (error?: string) =>
    ({
      from: vi.fn(() => ({ select: vi.fn(async () => (error ? { data: null, error: { message: error } } : { data: ROWS, error: null })) })),
    }) as unknown as SupabaseClient;

  it("reads the table", async () => {
    expect(await loadInterviewQuestions(client())).toEqual(ROWS);
  });

  it("fails loudly when the table cannot be read", async () => {
    await expect(loadInterviewQuestions(client("denied"))).rejects.toThrow("interview questions: denied");
  });
});

describe("answers parsed by rules", () => {
  const ask = (st: ProfileState, kind: GapKind, demand: { term: string; jobs: number }[] = []) =>
    buildQuestions(findGaps(st, demand), ROWS).find((q) => q.kind === kind)!;

  it("parses salaries and work modes", () => {
    expect(parseSalary("R$ 8.000")).toBe(8000);
    expect(parseSalary("8 mil")).toBe(8000);
    expect(parseSalary("8,5k")).toBe(8500);
    expect(parseSalary("12000.")).toBe(12000);
    expect(parseSalary("uns 0")).toBeNull();
    expect(parseSalary("a combinar")).toBeNull();
    expect(parseWorkModes("remoto ou híbrido")).toEqual(["Remoto", "Híbrido"]);
    expect(parseWorkModes("Presencial")).toEqual(["Presencial"]);
  });

  it("a short negative answer dismisses the question and changes nothing", () => {
    const st = state({}, { minimumSalary: 0 });
    const a = answerQuestion(ask(st, "salary"), "sem mínimo", st, DICTIONARY);
    expect(a.state).toBe(st);
    expect(a.columns).toEqual({});
    expect(a.report).toMatchObject({ dismissed: true, key: "salary:", question: "Qual o salário mínimo que você aceita, por mês?" });
    expect(isNegative("Não, mas usei RabbitMQ por dois anos numa fila de pagamentos com 40 mil mensagens por minuto")).toBe(false);
    expect(summarize(a.report)).toBe("Anotado: essa pergunta não volta.");
  });

  it("roles are added to the roles column", () => {
    const st = state({}, { roles: "" });
    const a = answerQuestion(ask(st, "roles"), "Engenheiro de Dados\nAnalytics Engineer", st, DICTIONARY);
    expect(a.columns).toEqual({ cargos: "Engenheiro de Dados, Analytics Engineer" });
    expect(a.state.roles).toBe("Engenheiro de Dados, Analytics Engineer");
    expect(summarize(a.report)).toBe("Cargos: Engenheiro de Dados, Analytics Engineer");
    // never in place of what is there
    const again = answerQuestion(ask(st, "roles"), "BI", { ...st, roles: "Dados" }, DICTIONARY);
    expect(again.columns.cargos).toBe("Dados, BI");
  });

  it("work mode, salary and city", () => {
    const st = state({ contatos: vazio().contatos }, { workModes: [], minimumSalary: 0 });
    expect(answerQuestion(ask(st, "work_mode"), "Só remoto", st, DICTIONARY).columns).toEqual({ modalidades: ["Remoto"] });
    const vague = answerQuestion(ask(st, "work_mode"), "tanto faz", st, DICTIONARY);
    expect(vague.columns).toEqual({});
    expect(vague.report.naoEntendidas).toEqual(["tanto faz"]);
    expect(summarize(vague.report)).toBe("Nada novo: a resposta ficou guardada em Textos enviados.");
    expect(answerQuestion(ask(st, "salary"), "R$ 9.500 por mês", st, DICTIONARY).columns).toEqual({ salario_minimo: 9500 });
    expect(answerQuestion(ask(st, "salary"), "a combinar", st, DICTIONARY).report.naoEntendidas).toEqual(["a combinar"]);
    const city = answerQuestion(ask(st, "city"), "Caruaru, PE\nperto do centro", st, DICTIONARY);
    expect(city.state.base.contatos.cidade).toBe("Caruaru, PE");
    expect(st.base.contatos.cidade).toBe("");
    expect(answerQuestion(ask(st, "city"), "Recife", { ...st, base: { ...st.base, contatos: { ...st.base.contatos, cidade: "Olinda" } } }, DICTIONARY).state.base.contatos.cidade).toBe("Olinda / Recife");
  });

  it("asks for the accepted cities once the profile accepts on-site or hybrid work, and adds the answer", () => {
    expect(findGaps(state()).some((g) => g.kind === "accepted_cities")).toBe(false); // remote only
    const st = state({}, { workModes: ["Remoto", "Híbrido"] });
    const q = ask(st, "accepted_cities");
    expect(q.text).toBe("Em quais cidades você aceita trabalhar presencial ou híbrido? Separe por vírgula.");
    const answer = answerQuestion(q, "Recife, Caruaru ou Olinda\nRecife", st, DICTIONARY);
    expect(answer.columns).toEqual({ cidades_aceitas: ["Recife", "Caruaru", "Olinda"] });
    expect(answer.state.acceptedCities).toEqual(["Recife", "Caruaru", "Olinda"]);
    expect(answer.report.preenchidos).toEqual(["Cidades para presencial ou híbrido: Recife, Caruaru, Olinda"]);
    expect(findGaps(answer.state).some((g) => g.kind === "accepted_cities")).toBe(false);
    // added to what is there
    const more = answerQuestion(q, "Recife; João Pessoa", { ...st, acceptedCities: ["Recife"] }, DICTIONARY);
    expect(more.columns).toEqual({ cidades_aceitas: ["Recife", "João Pessoa"] });
    expect(answerQuestion(q, " , ", st, DICTIONARY).report.naoEntendidas).toEqual([","]);
  });

  it("the first experience goes through the organizer", () => {
    const st = state();
    const a = answerQuestion(ask(st, "first_experience"), "Unimed Caruaru — Engenheiro de Software (mai/2026 – atual)", st, DICTIONARY);
    expect(a.state.base.experiencias[0]).toMatchObject({ empresa: "Unimed Caruaru", cargo: "Engenheiro de Software" });
    expect(summarize(a.report)).toBe("Experiências novas: Unimed Caruaru — Engenheiro de Software");
  });

  it("a story for an experience without stories lands in that experience", () => {
    const st = state({ experiencias: [exp([complete("s1")]), exp([], { empresa: "Beta" })] });
    const a = answerQuestion(ask(st, "experience_without_stories"), "Reduzi o tempo de carga em 40% com Spark.", st, DICTIONARY);
    expect(a.state.base.experiencias[1].conquistas.filter(ehHistoria)).toHaveLength(1);
    expect(a.state.base.experiencias[0].conquistas).toHaveLength(1);
    expect(summarize(a.report)).toBe("1 história nova · Skills novas: Spark");
    const two = answerQuestion(ask(st, "experience_without_stories"), "Reduzi o tempo de carga em 40% com Spark.\nMigrei o ETL para Python em 2 meses.", st, DICTIONARY);
    expect(summarize(two.report)).toMatch(/^2 histórias novas/);
    expect(summarize({ ...two.report, historias: [], skillsNovas: [], completadas: [two.report.historias[0], two.report.historias[1]].map((x) => ({ ...x, campo: "metrica" as const })) })).toBe("2 histórias completadas");
  });

  it("a story field and an experience field are filled through the answer mark", () => {
    const st = state({ experiencias: [exp([story({ id: "s7", contexto: "x", resultado: "Melhorei o deploy", tecnologias: ["Go"] })], { periodo: "" })] });
    const metric = answerQuestion(ask(st, "story_metric"), "de 2 h para 10 min", st, DICTIONARY);
    const h = metric.state.base.experiencias[0].conquistas[0] as Historia;
    expect(h.metrica).toBe("De 2 h para 10 min");
    expect(summarize(metric.report)).toBe("1 história completada");
    const period = answerQuestion(ask(st, "experience_period"), "2019 – 2021", st, DICTIONARY);
    expect(period.state.base.experiencias[0].periodo).toBe("2019 – 2021");
  });

  it("a job technology answer tags the new story and adds the skill", () => {
    const st = full();
    const q = ask(st, "job_technology", [{ term: "Apache Kafka", jobs: 2 }]);
    const a = answerQuestion(q, "Montei a fila de eventos de pagamento, de 2 mil para 40 mil mensagens por minuto.", st, DICTIONARY);
    const added = a.report.historias[0].historia;
    expect(added.tecnologias).toContain("Apache Kafka");
    expect(a.report.skillsNovas).toContain("Apache Kafka");
    expect(summarize(a.report)).toBe("1 história nova · Skills novas: Apache Kafka");
    // a story that already names it keeps one tag
    const named = answerQuestion(q, "Migrei as filas para o Kafka com 3 brokers.", st, DICTIONARY);
    expect(named.report.historias[0].historia.tecnologias).toEqual(["Kafka"]);
    // a plain "sim, 2 anos" still adds the skill
    expect(answerQuestion(q, "Sim, uso há 2 anos", st, DICTIONARY).report.skillsNovas).toEqual(["Apache Kafka"]);
  });
});

describe("job page questions (#16)", () => {
  it("asks about the job's missing terms in its wording, keyed by the dictionary name", () => {
    const qs = jobQuestions({ titulo: "Engenheiro de Dados", requisitos: "Airflow, Python" }, full(), ROWS, DICTIONARY);
    expect(qs.map((x) => [x.key, x.text])).toEqual([
      ["job_technology:Apache Airflow", "Você tem história com Airflow? Conte o que você fez com essa tecnologia."],
    ]);
    expect(jobQuestions({ titulo: "Dev", requisitos: "Airflow" }, full(), ROWS, DICTIONARY, new Set(["job_technology:Apache Airflow"]))).toEqual([]);
  });
});

describe("reading what the site stores", () => {
  it("builds the state from a perfis row, structured or text only", () => {
    const structured = profileState({ perfil: "", perfil_estruturado: { contatos: { cidade: "Recife" } }, cargos: "BI", modalidades: ["Remoto"], salario_minimo: 5000 });
    expect(structured).toMatchObject({ roles: "BI", workModes: ["Remoto"], minimumSalary: 5000 });
    expect(structured.base.contatos.cidade).toBe("Recife");
    const old = profileState({ perfil: "Contatos | Nome | Ana", perfil_estruturado: null, cargos: null, modalidades: null, salario_minimo: null });
    expect(old).toMatchObject({ roles: "", workModes: [], minimumSalary: 0 });
    expect(old.base.contatos.nome).toBe("Ana");
    expect(profileState({ perfil: null, perfil_estruturado: null, cargos: "", modalidades: [], salario_minimo: 0 }).base.experiencias).toEqual([]);
    expect(old.acceptedCities).toEqual([]);
    const cities = profileState({ perfil: "", perfil_estruturado: null, cargos: "", modalidades: [], salario_minimo: 0, cidades_aceitas: ["Recife"] });
    expect(cities.acceptedCities).toEqual(["Recife"]);
  });

  it("collects the keys answered no before", () => {
    const keys = dismissedKeys([{ relatorio: { dismissed: true, key: "salary:" } }, { relatorio: { dismissed: false, key: "city:" } }, { relatorio: { dismissed: true } }, { relatorio: null }]);
    expect([...keys]).toEqual(["salary:"]);
  });

  it("accepts only questions the engine could have asked", () => {
    const ok = (o: object) => parseQuestion(JSON.stringify({ key: "k", text: "t", ...o }));
    expect(ok({ kind: "roles" })).toMatchObject({ kind: "roles" });
    expect(ok({ kind: "story_metric", story: "s1" })).toBeTruthy();
    expect(ok({ kind: "experience_period", experience: 0 })).toBeTruthy();
    expect(ok({ kind: "experience_without_stories", experience: 1 })).toBeTruthy();
    expect(ok({ kind: "job_technology", term: "Kafka" })).toBeTruthy();
    expect(parseQuestion("{")).toBeNull();
    expect(parseQuestion("null")).toBeNull();
    expect(ok({ kind: "delete_everything" })).toBeNull();
    expect(parseQuestion(JSON.stringify({ kind: "roles", text: "t" }))).toBeNull();
    expect(parseQuestion(JSON.stringify({ kind: "roles", key: "k" }))).toBeNull();
    expect(ok({ kind: "job_technology" })).toBeNull();
    expect(ok({ kind: "story_metric" })).toBeNull();
    expect(ok({ kind: "experience_without_stories" })).toBeNull();
  });

  it("an experience gone since the question was asked: the answer is read as raw text", () => {
    const st = state({ experiencias: [exp([complete("s1")], { periodo: "" })] });
    const q = buildQuestions(findGaps(st), ROWS)[0];
    const a = answerQuestion({ ...q, experience: 5 }, "Reduzi o custo em 30% com Spark.", st, DICTIONARY);
    expect(a.state.base.experiencias[0].periodo).toBe("");
    expect(a.report.historias).toHaveLength(1);
  });
});
