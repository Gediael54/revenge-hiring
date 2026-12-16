import { discardChip, isRelatedTrack } from "@/lib/matchRules";
import type { Vaga } from "@/lib/tipos";

/**
 * Why the match engine decided as it did, as a label plus chips (docs/ui-rules.md, rule 14): a discarded job shows
 * "Descartada por:" and the rule; a job that matched only by a near track shows "função próxima".
 */
export default function MatchChips({ vaga }: { vaga: Pick<Vaga, "status" | "match_rule" | "motivo"> }) {
  if (vaga.status === "Não aderente") {
    const chip = discardChip(vaga);
    return (
      <span className="inline-flex max-w-full flex-wrap items-center gap-1.5">
        <span className="suave text-[11px] font-bold uppercase tracking-wide">{chip ? "Descartada por:" : "Descartada"}</span>
        {chip && (
          <span className="etiqueta etiqueta-descarte" title={vaga.motivo || undefined}>
            {chip}
          </span>
        )}
      </span>
    );
  }
  if (isRelatedTrack(vaga))
    return (
      <span className="etiqueta etiqueta-flor" title={vaga.motivo || undefined}>
        função próxima
      </span>
    );
  return null;
}
