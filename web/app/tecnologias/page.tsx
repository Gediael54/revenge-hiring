import CatalogEditor from "@/components/CatalogEditor";
import PageHeader from "@/components/PageHeader";
import { callApi } from "@/lib/api";
import type { CatalogSet } from "@/lib/catalog";

/** The technologies the site recognizes and the job areas (administrators only: the API answers why to anyone else). */
export default async function CatalogPage() {
  const r = await callApi<CatalogSet>("/rules/catalog");
  if (r.erro !== undefined) return <PageHeader title="Tecnologias e áreas" context={r.erro} />;
  return <CatalogEditor {...r.data} />;
}
