/** Etiqueta com rótulo: "Nível: Sênior" em vez de só "Sênior" solto. */
export default function Etiqueta({ rotulo, valor, cor = "" }: { rotulo: string; valor: React.ReactNode; cor?: "" | "verde" | "flor" }) {
  return (
    <span className={`etiqueta ${cor ? `etiqueta-${cor}` : ""} inline-flex items-center gap-1`}>
      <span className="suave text-[11px] font-semibold uppercase tracking-wide">{rotulo}:</span>{" "}
      <span>{valor}</span>
    </span>
  );
}
