/** Key facts of a job laid out as a grid: small label on top, value below. */
export type Fact = { label: string; value: React.ReactNode; tone?: "" | "green" | "flower" };

export default function JobFacts({ facts }: { facts: Fact[] }) {
  return (
    <dl className="grade m-0" style={{ "--min": "9.5rem", "--gap": "0.5rem" } as React.CSSProperties}>
      {facts.map((f) => (
        <div
          key={f.label}
          className="painel-leve px-3 py-2"
          style={{ background: f.tone === "green" ? "var(--musgo-claro)" : f.tone === "flower" ? "var(--flor-claro)" : undefined }}
        >
          <dt className="suave text-[11px] font-semibold uppercase tracking-wide">{f.label}</dt>
          <dd className="m-0 text-sm font-semibold leading-snug">{f.value}</dd>
        </div>
      ))}
    </dl>
  );
}
