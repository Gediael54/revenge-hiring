import { notFound } from "next/navigation";
import PageHeader from "@/components/PageHeader";
import ProfileTranslations from "@/components/ProfileTranslations";
import { callApi } from "@/lib/api";
import type { Translations } from "@/lib/tipos";

/** The profile's lines in the other language, which the resumes for jobs in that language are written with. */
export default async function TranslationsPage() {
  const r = await callApi<Translations>("/resumes/translations");
  if (r.erro !== undefined) {
    if (r.status === 404) notFound();
    return <PageHeader title="Traduções do perfil" context={r.erro} />;
  }
  return <ProfileTranslations {...r.data} />;
}
