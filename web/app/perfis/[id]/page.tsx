import { notFound } from "next/navigation";
import FormPerfil from "@/components/FormPerfil";
import { supabaseServidor } from "@/lib/supabase/server";
import { PERFIL_VAZIO, type Perfil } from "@/lib/tipos";

export default async function EditarPerfil({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ salvo?: string }>;
}) {
  const { id } = await params;
  const { salvo } = await searchParams;
  if (id === "novo") return <FormPerfil perfil={PERFIL_VAZIO} />;
  const supabase = await supabaseServidor();
  const { data } = await supabase.from("perfis").select("*").eq("id", id).maybeSingle();
  if (!data) notFound();
  return <FormPerfil perfil={data as Perfil} salvo={salvo === "1"} />;
}
