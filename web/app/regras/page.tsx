import PageHeader from "@/components/PageHeader";
import TrackRules from "@/components/TrackRules";
import { callApi } from "@/lib/api";
import type { TrackRuleSet } from "@/lib/trackRules";

/** The rules that place a job in an area by its title (administrators only: the API answers why to anyone else). */
export default async function TrackRulesPage() {
  const r = await callApi<TrackRuleSet>("/rules/tracks");
  if (r.erro !== undefined) return <PageHeader title="Regras das áreas" context={r.erro} />;
  return <TrackRules {...r.data} />;
}
