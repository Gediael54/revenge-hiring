import type { SupabaseClient } from "@supabase/supabase-js";
import {
  buildQuestions,
  dismissedKeys,
  findGaps,
  jobDemand,
  jobQuestions,
  loadInterviewQuestions,
  profileMap,
  profileState,
  type JobText,
  type MapItem,
  type ProfileState,
  type Question,
  type QuestionRow,
} from "@/lib/interview";
import { loadTechDictionary, type TechDictionary } from "@/lib/technologies";

/** How many collected jobs feed "technology the jobs ask for": the newest matching ones. */
const DEMAND_JOBS = 300;

export type InterviewData = {
  perfilId: string;
  nome: string;
  state: ProfileState;
  rows: QuestionRow[];
  dismissed: Set<string>;
  dictionary: TechDictionary;
};

/**
 * What the interview needs, read for the signed-in account (RLS shows each person only their profile, its entries
 * and its jobs): the profile, the question table, the gaps answered "não tenho" before and the technology
 * dictionary. Null without a profile.
 */
export async function loadInterviewData(supabase: SupabaseClient): Promise<InterviewData | null> {
  const [{ data: perfil }, rows, { data: dismissed }, dictionary] = await Promise.all([
    supabase.from("perfis").select("id, nome, perfil, perfil_estruturado, cargos, modalidades, salario_minimo, cidades_aceitas").maybeSingle(),
    loadInterviewQuestions(supabase),
    supabase.from("entradas_perfil").select("relatorio").eq("relatorio->>dismissed", "true"),
    loadTechDictionary(supabase),
  ]);
  if (!perfil) return null;
  return { perfilId: perfil.id, nome: perfil.nome, state: profileState(perfil), rows, dismissed: dismissedKeys(dismissed ?? []), dictionary };
}

/** Title, requirements and activities of the newest jobs that matched, for the technologies they ask. */
export async function loadDemandJobs(supabase: SupabaseClient) {
  const { data } = await supabase
    .from("vagas")
    .select("titulo, requisitos, atividades")
    .eq("aderente", true)
    .neq("status", "Arquivada")
    .order("coletada_em", { ascending: false })
    .limit(DEMAND_JOBS);
  return data ?? [];
}

/** Where an interview runs: Minha base (the whole profile map) or a job page (the job's missing technologies). */
export type InterviewScope = "base" | `job:${number}`;

export function parseScope(value: string): InterviewScope | null {
  return value === "base" || /^job:\d+$/.test(value) ? (value as InterviewScope) : null;
}

/** Minha base's questions and map, from the profile and the jobs' demand. */
export function baseQuestions(data: InterviewData, jobs: JobText[]): { questions: Question[]; map: MapItem[] } {
  const gaps = findGaps(data.state, jobDemand(jobs, data.state.base, data.dictionary));
  return { questions: buildQuestions(gaps, data.rows, data.dismissed), map: profileMap(gaps, data.rows) };
}

/** A job page's questions: the job's technologies the base lacks. */
export function jobPageQuestions(data: InterviewData, job: JobText): Question[] {
  return jobQuestions(job, data.state, data.rows, data.dictionary, data.dismissed);
}

/**
 * The questions of a scope read again, for the answer of the interview's action: the next question comes with the
 * answer instead of waiting for the page to be revalidated through the router (issue #37).
 */
export async function loadScopeQuestions(supabase: SupabaseClient, scope: InterviewScope): Promise<{ questions: Question[]; map?: MapItem[] } | null> {
  if (scope === "base") {
    const [data, jobs] = await Promise.all([loadInterviewData(supabase), loadDemandJobs(supabase)]);
    return data && baseQuestions(data, jobs);
  }
  const [data, { data: job }] = await Promise.all([
    loadInterviewData(supabase),
    supabase.from("vagas").select("titulo, requisitos, atividades").eq("id", Number(scope.slice(4))).maybeSingle(),
  ]);
  return data && job ? { questions: jobPageQuestions(data, job as JobText) } : null;
}
