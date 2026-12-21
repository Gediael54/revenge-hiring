import { notFound } from "next/navigation";
import MinhaBase from "@/components/MinhaBase";
import { loadScopeQuestions } from "@/app/interviewData";
import { deTexto, normalizar } from "@/lib/perfil";
import { supabaseServidor } from "@/lib/supabase/server";

/**
 * "Minha base" of the account's only profile: the interview over the profile map's gaps (asked of the API) and
 * the raw-text box. RLS shows each person just their own profile, entries and jobs.
 */
export default async function Base() {
  const supabase = await supabaseServidor();
  // independent queries: all at once
  const [{ data: perfil }, { questions, map }, { data: entradas }] = await Promise.all([
    supabase.from("perfis").select("nome, perfil, perfil_estruturado").maybeSingle(),
    loadScopeQuestions("base"),
    supabase.from("entradas_perfil").select("id, texto, relatorio, criado_em").order("criado_em", { ascending: false }).limit(30),
  ]);
  if (!perfil) notFound();
  return (
    <MinhaBase
      nome={perfil.nome}
      base={perfil.perfil_estruturado ? normalizar(perfil.perfil_estruturado) : deTexto(perfil.perfil ?? "")}
      questions={questions}
      map={map}
      entradas={entradas ?? []}
    />
  );
}
