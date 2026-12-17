import { notFound } from "next/navigation";
import FormPerfil from "@/components/FormPerfil";
import { supabaseServidor } from "@/lib/supabase/server";
import type { Perfil } from "@/lib/tipos";

/** "Meu perfil": the account's only profile (created with the account; RLS shows each person just their own). */
export default async function MeuPerfil({ searchParams }: { searchParams: Promise<{ salvo?: string }> }) {
  const { salvo } = await searchParams;
  const supabase = await supabaseServidor();
  const { data } = await supabase.from("perfis").select("*").maybeSingle();
  if (!data) notFound();
  return <FormPerfil perfil={data as Perfil} salvo={salvo === "1"} />;
}
