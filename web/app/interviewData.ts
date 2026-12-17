import type { SupabaseClient } from "@supabase/supabase-js";
import { dismissedKeys, loadInterviewQuestions, profileState, type ProfileState, type QuestionRow } from "@/lib/interview";

/** How many collected jobs feed "technology the jobs ask for": the newest matching ones. */
const DEMAND_JOBS = 300;

export type InterviewData = { perfilId: string; nome: string; state: ProfileState; rows: QuestionRow[]; dismissed: Set<string> };

/**
 * What the interview needs, read for the signed-in account (RLS shows each person only their profile, its entries
 * and its jobs): the profile, the question table and the gaps answered "não tenho" before. Null without a profile.
 */
export async function loadInterviewData(supabase: SupabaseClient): Promise<InterviewData | null> {
  const [{ data: perfil }, rows, { data: dismissed }] = await Promise.all([
    supabase.from("perfis").select("id, nome, perfil, perfil_estruturado, cargos, modalidades, salario_minimo").maybeSingle(),
    loadInterviewQuestions(supabase),
    supabase.from("entradas_perfil").select("relatorio").eq("relatorio->>dismissed", "true"),
  ]);
  if (!perfil) return null;
  return { perfilId: perfil.id, nome: perfil.nome, state: profileState(perfil), rows, dismissed: dismissedKeys(dismissed ?? []) };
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
