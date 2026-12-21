/**
 * The profile interview, without AI (step 4 of docs/plan.md, owner's decision of 2026-12-17).
 *
 * 1. Profile map: what the engine needs to know (roles wanted, work mode, salary, city; for each experience the
 *    company, role, period and stories; for each story the context, result, number and technologies; the
 *    technologies the collected jobs ask for). `findGaps` lists what is missing, in profile order.
 * 2. Question engine: each gap kind has one fixed question in the table interview_questions (wording, priority,
 *    map label, on/off: data, not code). `buildQuestions` fills the templates and orders the gaps by priority.
 * 3. Answers: `answerQuestion` parses the answer with rules. Story and experience answers and free stories go
 *    through the organizer (lib/organizar.ts); roles, work mode, salary and city are read here. Everything is added,
 *    nothing is overwritten; the caller keeps the original text in entradas_perfil.
 *
 * Pure and deterministic: the same profile, jobs and rows always give the same questions.
 */
import type { SupabaseClient } from "@supabase/supabase-js";
import {
  adicionarSkills,
  chave,
  type CampoPergunta,
  marcaResposta,
  nomeExp,
  organizar,
  type Relatorio,
  resumo,
  tecnologiasEm,
  temNumero,
  termosDoPerfil,
} from "./organizar";
import { deTexto, ehHistoria, type Historia, normalizar, type PerfilEstruturado } from "./perfil";
import type { TechDictionary } from "./technologies";

export const GAP_KINDS = [
  "roles",
  "work_mode",
  "first_experience",
  "experience_without_stories",
  "story_metric",
  "job_technology",
  "experience_role",
  "experience_period",
  "story_context",
  "story_result",
  "story_technologies",
  "city",
  "salary",
  "accepted_cities",
] as const;
export type GapKind = (typeof GAP_KINDS)[number];

/** One row of interview_questions. */
export type QuestionRow = { gap: GapKind; priority: number; label: string; template: string; hint: string; enabled: boolean };

/** What the interview reads and writes: the structured profile plus the search columns of perfis. */
export type ProfileState = {
  base: PerfilEstruturado;
  roles: string;
  workModes: string[];
  minimumSalary: number;
  /** perfis.cidades_aceitas: where on-site or hybrid work is accepted (the match engine's "city" rule) */
  acceptedCities: string[];
};

/** A technology the collected jobs ask for and the base does not have, with how many jobs ask for it. */
export type TermDemand = { term: string; jobs: number };

export type Gap = {
  kind: GapKind;
  /** stable identity of the gap: the kind plus what it is about (a story id, an experience name, a term) */
  key: string;
  /** what the question names: a story summary, an experience name, a technology */
  target: string;
  story?: string;
  experience?: number;
  term?: string;
  jobs?: number;
};

export type Question = Gap & { text: string; hint: string; priority: number };

export type MapItem = { kind: GapKind; label: string; missing: number; enabled: boolean };

/** The organizer's report plus the question it answered. Stored in entradas_perfil.relatorio. */
export type InterviewReport = Relatorio & { preenchidos: string[]; question: string; key: string; dismissed: boolean };

/** perfis columns an answer changes besides the structured profile. */
export type ColumnChanges = { cargos?: string; modalidades?: string[]; salario_minimo?: number; cidades_aceitas?: string[] };

/** One question and answer of a visit, as the interview shows it. */
export type Exchange = { question: string; answer: string; summary: string };

export type Answer = { state: ProfileState; report: InterviewReport; columns: ColumnChanges };

// ------------------------------------------------------------------ technologies of the base and of the jobs
/** The dictionary name of a technology ("Airflow" -> "Apache Airflow"); the name itself when it is not there. */
export function canonical(name: string, dictionary: TechDictionary): string {
  const k = chave(name);
  return dictionary.terms.find((t) => t.formas.some((f) => chave(f) === k))?.nome ?? name;
}

/** Keys of every technology the base shows: skills, story technologies and what the achievements name. */
export function baseTerms(base: PerfilEstruturado, dictionary: TechDictionary): Set<string> {
  const terms = termosDoPerfil(base, dictionary);
  const names = base.skills.flatMap((g) => g.itens.split(/[,;|()]/).map((x) => x.trim()));
  for (const e of base.experiencias)
    for (const c of e.conquistas) {
      const text = ehHistoria(c) ? `${c.contexto} ${c.acao} ${c.resultado} ${c.metrica}` : c;
      names.push(...(ehHistoria(c) ? c.tecnologias : []), ...tecnologiasEm(text, terms));
    }
  return new Set(names.filter(Boolean).map((n) => chave(canonical(n, dictionary))));
}

export type JobText = { titulo: string; requisitos: string; atividades?: string };
const jobText = (j: JobText) => `${j.titulo}\n${j.requisitos}\n${j.atividades ?? ""}`;

/** Dictionary technologies the job names and the base lacks, in the job's wording and order. */
export function missingJobTerms(job: JobText, base: PerfilEstruturado, dictionary: TechDictionary): string[] {
  const have = baseTerms(base, dictionary);
  const seen = new Set<string>();
  return tecnologiasEm(jobText(job), dictionary).filter((t) => {
    const k = chave(canonical(t, dictionary));
    if (have.has(k) || seen.has(k)) return false;
    seen.add(k);
    return true;
  });
}

/** Missing technologies over the collected jobs, most asked first (ties by name), at most `limit`. */
export function jobDemand(jobs: JobText[], base: PerfilEstruturado, dictionary: TechDictionary, limit = 10): TermDemand[] {
  const count = new Map<string, number>();
  for (const j of jobs)
    for (const t of missingJobTerms(j, base, dictionary)) {
      const name = canonical(t, dictionary);
      count.set(name, (count.get(name) ?? 0) + 1);
    }
  return [...count]
    .map(([term, n]) => ({ term, jobs: n }))
    .sort((a, b) => b.jobs - a.jobs || a.term.localeCompare(b.term, "pt"))
    .slice(0, limit);
}

// ------------------------------------------------------------------ 1. the profile map
const ON_SITE_MODES = new Set(["Híbrido", "Presencial"]);
const STORY_GAPS: [GapKind, (h: Historia) => boolean][] = [
  ["story_metric", (h) => !temNumero(h)],
  ["story_context", (h) => !h.contexto.trim()],
  ["story_result", (h) => !h.resultado.trim()],
  ["story_technologies", (h) => !h.tecnologias.length],
];

/** Every gap of the profile, in profile order (the questions are ordered later, by the table's priority). */
export function findGaps(state: ProfileState, demand: TermDemand[] = []): Gap[] {
  const { base } = state;
  const gaps: Gap[] = [];
  const add = (kind: GapKind, target: string, extra: Partial<Gap> = {}, id = target) => gaps.push({ kind, key: `${kind}:${id}`, target, ...extra });
  if (!state.roles.trim()) add("roles", "");
  if (!state.workModes.length) add("work_mode", "");
  // where on-site or hybrid work is accepted, once the profile accepts it
  if (state.workModes.some((m) => ON_SITE_MODES.has(m)) && !state.acceptedCities.length) add("accepted_cities", "");
  const named = base.experiencias.filter((e) => e.empresa.trim() || e.cargo.trim());
  if (!named.length) add("first_experience", "");
  base.experiencias.forEach((e, i) => {
    if (!e.empresa.trim() && !e.cargo.trim()) return;
    const name = nomeExp(e);
    if (e.empresa.trim() && !e.cargo.trim()) add("experience_role", e.empresa, { experience: i }, name);
    if (!e.periodo.trim()) add("experience_period", e.empresa || e.cargo, { experience: i }, name);
    if (!e.conquistas.some(ehHistoria)) add("experience_without_stories", name, { experience: i }, name);
  });
  for (const e of base.experiencias)
    for (const h of e.conquistas.filter(ehHistoria))
      for (const [kind, missing] of STORY_GAPS) if (missing(h)) add(kind, resumo(h), { story: h.id }, h.id);
  for (const d of demand) add("job_technology", d.term, { term: d.term, jobs: d.jobs });
  if (!base.contatos.cidade.trim()) add("city", "");
  if (state.minimumSalary <= 0) add("salary", "");
  return gaps;
}

/** The map as the screen shows it: each part with how many gaps it still has, in the table's order. */
export function profileMap(gaps: Gap[], rows: QuestionRow[]): MapItem[] {
  return [...rows]
    .sort((a, b) => a.priority - b.priority)
    .map((r) => ({ kind: r.gap, label: r.label, missing: gaps.filter((g) => g.kind === r.gap).length, enabled: r.enabled }));
}

// ------------------------------------------------------------------ 2. the question engine
/**
 * The questions for the gaps, highest priority first (ties keep profile order). A gap without an enabled row, or
 * whose key was dismissed before ("não tenho"), is not asked.
 */
export function buildQuestions(gaps: Gap[], rows: QuestionRow[], dismissed: Set<string> = new Set()): Question[] {
  const row = new Map(rows.filter((r) => r.enabled).map((r) => [r.gap, r]));
  return gaps
    .filter((g) => row.has(g.kind) && !dismissed.has(g.key))
    .map((g, i) => {
      const r = row.get(g.kind)!;
      return { q: { ...g, text: r.template.replaceAll("{target}", g.target), hint: r.hint, priority: r.priority }, i };
    })
    .sort((a, b) => a.q.priority - b.q.priority || a.i - b.i)
    .map(({ q }) => q);
}

/** Questions for one job's technologies the base lacks (#16): the same gap and answer path as the interview. */
export function jobQuestions(
  job: JobText,
  state: ProfileState,
  rows: QuestionRow[],
  dictionary: TechDictionary,
  dismissed: Set<string> = new Set(),
): Question[] {
  const gaps = missingJobTerms(job, state.base, dictionary).map(
    (term): Gap => ({ kind: "job_technology", key: `job_technology:${canonical(term, dictionary)}`, target: term, term }),
  );
  return buildQuestions(gaps, rows, dismissed);
}

/** The table's rows, read the way the site reads the track rules. */
export async function loadInterviewQuestions(supabase: SupabaseClient): Promise<QuestionRow[]> {
  const { data, error } = await supabase.from("interview_questions").select("gap, priority, label, template, hint, enabled");
  if (error) throw new Error(`interview questions: ${error.message}`);
  return data as QuestionRow[];
}

// ------------------------------------------------------------------ reading what the site stores
/** The perfis row as the interview sees it (an old profile with only text is read by deTexto). */
export type ProfileRow = {
  perfil: string | null;
  perfil_estruturado: unknown;
  cargos: string | null;
  modalidades: string[] | null;
  salario_minimo: number | null;
  cidades_aceitas?: string[] | null;
};
export function profileState(row: ProfileRow): ProfileState {
  return {
    base: row.perfil_estruturado ? normalizar(row.perfil_estruturado) : deTexto(row.perfil ?? ""),
    roles: row.cargos ?? "",
    workModes: row.modalidades ?? [],
    minimumSalary: row.salario_minimo ?? 0,
    acceptedCities: row.cidades_aceitas ?? [],
  };
}

/** Keys of the gaps answered "não tenho" before (entradas_perfil reports marked dismissed). */
export function dismissedKeys(entries: { relatorio: unknown }[]): Set<string> {
  const keys = entries.map((e) => e.relatorio as Partial<InterviewReport> | null).filter((r) => r?.dismissed && typeof r.key === "string");
  return new Set(keys.map((r) => r!.key!));
}

/** A question as posted by the form (JSON); null when it is not one the engine could have asked. */
export function parseQuestion(json: string): Question | null {
  let q: unknown;
  try {
    q = JSON.parse(json);
  } catch {
    return null;
  }
  const o = (q && typeof q === "object" ? q : {}) as Record<string, unknown>;
  const kind = o.kind as GapKind;
  if (!GAP_KINDS.includes(kind) || typeof o.key !== "string" || typeof o.text !== "string") return null;
  if (kind === "job_technology" && typeof o.term !== "string") return null;
  if (FIELD[kind] && typeof o.story !== "string" && typeof o.experience !== "number") return null;
  if (kind === "experience_without_stories" && typeof o.experience !== "number") return null;
  return q as Question;
}

// ------------------------------------------------------------------ 3. answers
/** "não", "não tenho", "nunca usei", "sem mínimo": the person has nothing for this gap; it is not asked again. */
const NEGATIVE = /^\s*(?:n[ãa]o|nunca|nenhum|nenhuma|nada|sem)\b/i;
export const isNegative = (answer: string) => NEGATIVE.test(answer) && answer.trim().length <= 60;

/** "R$ 8.000", "8 mil", "8,5k", "12000" -> reais per month; null when there is no number. */
export function parseSalary(text: string): number | null {
  const m = /(\d[\d.,]*)\s*(mil\b|k\b)?/i.exec(text);
  if (!m) return null;
  const digits = m[1].replace(/[.,]$/, "");
  const value = /^\d{1,3}(?:[.,]\d{3})+$/.test(digits) ? Number(digits.replace(/[.,]/g, "")) : Number(digits.replace(",", "."));
  const total = Math.round(m[2] ? value * 1000 : value);
  return total > 0 ? total : null;
}

const MODES: [string, RegExp][] = [
  ["Remoto", /remot/i],
  ["Híbrido", /h[ií]brid/i],
  ["Presencial", /presencial/i],
];
/** Work modes named in the answer, in the site's order. */
export const parseWorkModes = (text: string) => MODES.filter(([, re]) => re.test(text)).map(([m]) => m);

const emptyReport = (q: Question): InterviewReport => ({
  historias: [],
  completadas: [],
  experienciasNovas: [],
  skillsNovas: [],
  repetidas: 0,
  naoEntendidas: [],
  perguntas: [],
  preenchidos: [],
  question: q.text,
  key: q.key,
  dismissed: false,
});

/** The organizer's field for each story and experience gap. */
const FIELD: Partial<Record<GapKind, CampoPergunta>> = {
  story_metric: "metrica",
  story_context: "contexto",
  story_result: "resultado",
  story_technologies: "tecnologias",
  experience_role: "cargo",
  experience_period: "periodo",
};

/**
 * Applies one answer to a copy of the profile. A negative answer changes nothing and marks the gap dismissed; an
 * answer the rules do not understand changes nothing and is listed back (the caller keeps the text anyway).
 */
export function answerQuestion(q: Question, answer: string, state: ProfileState, dictionary: TechDictionary): Answer {
  const text = answer.trim().replace(/[ \t]+/g, " ");
  const report = emptyReport(q);
  const unchanged = { state, report, columns: {} };
  if (isNegative(text)) {
    report.dismissed = true;
    return unchanged;
  }
  if (q.kind === "roles") {
    const added = text.replace(/\n+/g, ", ");
    // added to what is there, never in place of it
    const roles = [state.roles.trim(), added].filter(Boolean).join(", ");
    report.preenchidos = [`Cargos: ${added}`];
    return { state: { ...state, roles }, report, columns: { cargos: roles } };
  }
  if (q.kind === "work_mode") {
    const modes = parseWorkModes(text);
    if (!modes.length) return notUnderstood(unchanged, text);
    report.preenchidos = [`Modalidade: ${modes.join(", ")}`];
    return { state: { ...state, workModes: modes }, report, columns: { modalidades: modes } };
  }
  if (q.kind === "salary") {
    const salary = parseSalary(text);
    if (!salary) return notUnderstood(unchanged, text);
    report.preenchidos = [`Salário mínimo: R$ ${salary.toLocaleString("pt-BR")}`];
    return { state: { ...state, minimumSalary: salary }, report, columns: { salario_minimo: salary } };
  }
  if (q.kind === "accepted_cities") {
    const cities = [...new Set(text.split(/[\n,;]|\se\s|\sou\s/).map((c) => c.trim()).filter(Boolean))];
    if (!cities.length) return notUnderstood(unchanged, text);
    const acceptedCities = [...new Set([...state.acceptedCities, ...cities])];
    report.preenchidos = [`Cidades para presencial ou híbrido: ${cities.join(", ")}`];
    return { state: { ...state, acceptedCities }, report, columns: { cidades_aceitas: acceptedCities } };
  }
  if (q.kind === "city") {
    const base = structuredClone(state.base);
    const city = text.split("\n")[0];
    base.contatos.cidade = [base.contatos.cidade.trim(), city].filter(Boolean).join(" / ");
    report.preenchidos = [`Cidade: ${city}`];
    return { state: { ...state, base }, report, columns: {} };
  }
  return throughOrganizer(q, text, state, report, dictionary);
}

function notUnderstood(a: Answer, text: string): Answer {
  a.report.naoEntendidas = [text];
  return a;
}

/** Stories, experiences and story fields: the organizer reads the answer like any raw text. */
function throughOrganizer(q: Question, text: string, state: ProfileState, report: InterviewReport, dictionary: TechDictionary): Answer {
  const field = FIELD[q.kind];
  // the experience by index, as it was when the question was asked; gone since then: the text is read as a story
  const asked = q.experience === undefined ? undefined : state.base.experiencias[q.experience];
  const experience = asked ? nomeExp(asked) : "";
  const raw = field ? `${marcaResposta({ historia: q.story, experiencia: experience, campo: field, texto: "" })}${text}` : text;
  const { perfil, relatorio } = organizar(raw, state.base, dictionary, q.kind === "experience_without_stories" ? { experiencia: q.experience } : {});
  if (q.kind === "job_technology") {
    // the answer is about the asked technology even when it does not name it
    const term = q.term!;
    for (const { historia } of relatorio.historias)
      if (!historia.tecnologias.some((t) => chave(canonical(t, dictionary)) === chave(canonical(term, dictionary)))) historia.tecnologias.push(term);
    adicionarSkills(perfil, [term], termosDoPerfil(perfil, dictionary), relatorio);
  }
  return { state: { ...state, base: perfil }, report: { ...report, ...relatorio, preenchidos: relatorio.preenchidos ?? [] }, columns: {} };
}

/** One line about what an answer added, for the interview's history. */
export function summarize(r: InterviewReport): string {
  if (r.dismissed) return "Anotado: essa pergunta não volta.";
  const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;
  const parts = [
    ...r.preenchidos,
    r.historias.length ? plural(r.historias.length, "história nova", "histórias novas") : "",
    r.completadas.length ? plural(r.completadas.length, "história completada", "histórias completadas") : "",
    r.experienciasNovas.length ? `Experiências novas: ${r.experienciasNovas.join("; ")}` : "",
    r.skillsNovas.length ? `Skills novas: ${r.skillsNovas.join(", ")}` : "",
  ].filter(Boolean);
  return parts.length ? parts.join(" · ") : "Nada novo: a resposta ficou guardada em Textos enviados.";
}
