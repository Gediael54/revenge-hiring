import { notFound } from "next/navigation";
import FormPerfil from "@/components/FormPerfil";
import { supabaseServidor } from "@/lib/supabase/server";
import type { AffirmativeGroup, Perfil } from "@/lib/tipos";

/** "Meu perfil": the account's only profile (created with the account; RLS shows each person just their own). */
export default async function MeuPerfil() {
  const supabase = await supabaseServidor();
  const [{ data }, { data: groups }] = await Promise.all([
    supabase.from("perfis").select("*").maybeSingle(),
    supabase.from("affirmative_groups").select("id, label").order("position"),
  ]);
  if (!data) notFound();
  return <FormPerfil perfil={data as Perfil} groups={(groups ?? []) as AffirmativeGroup[]} />;
}
