/** A justification as a label plus chips (docs/ui-rules.md, rule 14): "Por que este tema:" + "Pedida em 12 de 40 vagas". */
export default function PostChips({ label, chips }: { label: string; chips: { text: string; tone?: "" | "green" | "flower" }[] }) {
  if (!chips.length) return null;
  return (
    <div className="flex min-w-0 flex-wrap items-center gap-2">
      <span className="suave text-[11px] font-semibold uppercase tracking-wide">{label}</span>
      {chips.map((c) => (
        <span key={c.text} className={`etiqueta ${c.tone === "green" ? "etiqueta-verde" : c.tone === "flower" ? "etiqueta-flor" : ""} max-w-full break-words`}>
          {c.text}
        </span>
      ))}
    </div>
  );
}
