import { notFound } from "next/navigation";
import MinhaBase from "@/components/MinhaBase";
import { perguntasDaBase } from "@/lib/organizar";
import { deTexto, normalizar } from "@/lib/perfil";
import { supabaseServidor } from "@/lib/supabase/server";

export default async function Base({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const supabase = await supabaseServidor();
  // independent queries: both at once
  const [{ data: perfil }, { data: entradas }] = await Promise.all([
    supabase.from("perfis").select("id, nome, perfil, perfil_estruturado").eq("id", id).maybeSingle(),
    supabase.from("entradas_perfil").select("id, texto, relatorio, criado_em").eq("perfil_id", id).order("criado_em", { ascending: false }).limit(30),
  ]);
  if (!perfil) notFound();
  const base = perfil.perfil_estruturado ? normalizar(perfil.perfil_estruturado) : deTexto(perfil.perfil ?? "");
  return <MinhaBase perfilId={perfil.id} nome={perfil.nome} base={base} perguntas={perguntasDaBase(base)} entradas={entradas ?? []} />;
}
