import { notFound } from "next/navigation";
import MinhaBase, { type Entrada } from "@/components/MinhaBase";
import { loadScopeQuestions } from "@/app/interviewData";
import PageHeader from "@/components/PageHeader";
import { callApi } from "@/lib/api";
import type { MyProfile } from "@/lib/tipos";

/**
 * "Minha base" of the account's only profile: the interview over the profile map's gaps (asked of the API) and
 * the raw-text box. RLS shows each person just their own profile, entries and jobs.
 */
export default async function Base() {
  // independent reads: all at once
  const [r, { questions, map }, sent] = await Promise.all([
    callApi<MyProfile>("/profiles/me"),
    loadScopeQuestions("base"),
    callApi<{ entries: Entrada[] }>("/profiles/entries"),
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
      entradas={sent.data?.entries ?? []}
    />
  );
}
