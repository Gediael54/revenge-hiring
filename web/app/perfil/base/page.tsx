import { notFound } from "next/navigation";
import MinhaBase from "@/components/MinhaBase";
import { baseQuestions, loadDemandJobs, loadInterviewData } from "@/app/interviewData";
import { supabaseServidor } from "@/lib/supabase/server";

/**
 * "Minha base" of the account's only profile: the interview over the profile map's gaps (questions from the table
 * interview_questions) and the raw-text box. RLS shows each person just their own profile, entries and jobs.
 */
export default async function Base() {
  const supabase = await supabaseServidor();
  // independent queries: all at once
  const [data, jobs, { data: entradas }] = await Promise.all([
    loadInterviewData(supabase),
    loadDemandJobs(supabase),
    supabase.from("entradas_perfil").select("id, texto, relatorio, criado_em").order("criado_em", { ascending: false }).limit(30),
  ]);
  if (!data) notFound();
  const { questions, map } = baseQuestions(data, jobs);
  return (
    <MinhaBase
      perfilId={data.perfilId}
      nome={data.nome}
      base={data.state.base}
      questions={questions}
      map={map}
      entradas={entradas ?? []}
    />
  );
}
