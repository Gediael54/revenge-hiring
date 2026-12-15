/** Etiqueta com rótulo: "Nível: Sênior" em vez de só "Sênior" solto. */
export default function Etiqueta({ rotulo, valor, cor = "" }: { rotulo: string; valor: React.ReactNode; cor?: "" | "verde" | "flor" }) {
  return (
    // a long value (salary, benefits) wraps inside the tag instead of pushing the card past the window
    <span className={`etiqueta ${cor ? `etiqueta-${cor}` : ""} inline-flex max-w-full items-baseline gap-1`}>
      <span className="suave shrink-0 text-[11px] font-semibold uppercase tracking-wide">{rotulo}:</span>{" "}
      <span className="min-w-0 break-words">{valor}</span>
    </span>
  );
}
