import { notFound } from "next/navigation";
import MinhaBase from "@/components/MinhaBase";
import { loadScopeQuestions } from "@/app/interviewData";
import PageHeader from "@/components/PageHeader";
import { callApi } from "@/lib/api";
import { supabaseServidor } from "@/lib/supabase/server";
import type { MyProfile } from "@/lib/tipos";

/**
 * "Minha base" of the account's only profile: the interview over the profile map's gaps (asked of the API) and
 * the raw-text box. RLS shows each person just their own profile, entries and jobs.
 */
export default async function Base() {
  const supabase = await supabaseServidor();
  // independent queries: all at once
  const [r, { questions, map }, { data: entradas }] = await Promise.all([
    callApi<MyProfile>("/profiles/me"),
    loadScopeQuestions("base"),
    supabase.from("entradas_perfil").select("id, texto, relatorio, criado_em").order("criado_em", { ascending: false }).limit(30),
  ]);
  if (r.erro !== undefined) {
    if (r.status === 404) notFound();
    return <PageHeader title="Minha base" context={r.erro} />;
  }
  return (
    <MinhaBase
      nome={r.data.profile.nome}
      base={r.data.profile.perfil_estruturado}
      questions={questions}
      map={map}
      entradas={entradas ?? []}
    />
  );
}
