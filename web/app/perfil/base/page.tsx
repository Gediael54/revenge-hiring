import { notFound } from "next/navigation";
import MinhaBase from "@/components/MinhaBase";
import { perguntasDaBase } from "@/lib/organizar";
import { deTexto, normalizar } from "@/lib/perfil";
import { supabaseServidor } from "@/lib/supabase/server";

/** "Minha base" of the account's only profile. RLS shows each person just their own profile and its entries. */
export default async function Base() {
  const supabase = await supabaseServidor();
  // independent queries: both at once
  const [{ data: perfil }, { data: entradas }] = await Promise.all([
    supabase.from("perfis").select("id, nome, perfil, perfil_estruturado").maybeSingle(),
    supabase.from("entradas_perfil").select("id, texto, relatorio, criado_em").order("criado_em", { ascending: false }).limit(30),
  ]);
  if (!perfil) notFound();
  const base = perfil.perfil_estruturado ? normalizar(perfil.perfil_estruturado) : deTexto(perfil.perfil ?? "");
  return <MinhaBase perfilId={perfil.id} nome={perfil.nome} base={base} perguntas={perguntasDaBase(base)} entradas={entradas ?? []} />;
}
