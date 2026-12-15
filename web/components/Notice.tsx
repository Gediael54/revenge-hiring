/** Styled message box for success, error, warning and info (replaces plain colored text). */
const TONES = {
  success: { bg: "#e3f1dc", border: "#2f6b3a", icon: "✓", label: "Pronto" },
  error: { bg: "#f8e1da", border: "#a3402a", icon: "!", label: "Atenção" },
  warning: { bg: "#fbefd0", border: "#9a6b12", icon: "!", label: "Aviso" },
  info: { bg: "#e2efed", border: "#2c7a74", icon: "i", label: "Info" },
} as const;

export type Tone = keyof typeof TONES;

export default function Notice({ tone, children }: { tone: Tone; children: React.ReactNode }) {
  const t = TONES[tone];
  return (
    <div
      role={tone === "error" ? "alert" : "status"}
      className="surge flex items-start gap-2.5 rounded-xl border-2 px-3 py-2 text-sm"
      style={{ background: t.bg, borderColor: t.border, color: "var(--texto)" }}
    >
      <span
        aria-hidden="true"
        className="mt-0.5 inline-flex h-5 w-5 flex-none items-center justify-center rounded-full text-xs font-bold text-white"
        style={{ background: t.border }}
      >
        {t.icon}
      </span>
      <span className="leading-snug">
        <span className="sr-only">{t.label}: </span>
        {children}
      </span>
    </div>
  );
}
