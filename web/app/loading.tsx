import { Folha } from "@/components/Floresta";

/** Aparece na hora do clique enquanto a próxima tela carrega. */
export default function Carregando() {
  return (
    <div className="flex flex-col gap-4" aria-busy="true" aria-live="polite">
      <div className="flex items-center gap-3">
        <Folha tamanho={36} />
        <span className="suave text-sm">Abrindo a trilha…</span>
      </div>
      <div className="h-10 w-64 animate-pulse rounded-xl" style={{ background: "#e2dfcf" }} />
      {[0, 1, 2].map((i) => (
        <div key={i} className="painel-leve h-24 animate-pulse" style={{ background: "#f6f4ea", animationDelay: `${i * 120}ms` }} />
      ))}
    </div>
  );
}
