import { notFound } from "next/navigation";
import FormPerfil from "@/components/FormPerfil";
import PageHeader from "@/components/PageHeader";
import { callApi } from "@/lib/api";
import type { MyProfile } from "@/lib/tipos";

/** "Meu perfil": the account's only profile (created with the account), from the API with the form's options. */
export default async function MeuPerfil() {
  const r = await callApi<MyProfile>("/profiles/me");
  if (r.erro !== undefined) {
    if (r.status === 404) notFound();
    return <PageHeader title="Meu perfil" context={r.erro} />;
  }
  return <FormPerfil perfil={r.data.profile} workModes={r.data.work_modes} groups={r.data.affirmative_groups} />;
}
