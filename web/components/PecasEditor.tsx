"use client";

import { mover } from "@/lib/curriculo";

/** Peças dos editores em seções (currículo da vaga e Meu Perfil). */

export function Campo({
  rotulo,
  valor,
  aoMudar,
  linhas,
  longo,
  placeholder,
  ajuda,
  tipo,
}: {
  rotulo: string;
  valor: string;
  aoMudar: (v: string) => void;
  /** Altura inicial da caixa de texto (o currículo usa; o Meu Perfil deixa a caixa crescer com o texto). */
  linhas?: number;
  /** Caixa de texto que cresce com o conteúdo. */
  longo?: boolean;
  placeholder?: string;
  ajuda?: string;
  tipo?: "text" | "email" | "tel" | "url";
}) {
  const caixa = (
    <label className="block text-sm">
      <span className="suave">{rotulo}</span>
      {linhas || longo ? (
        <textarea
          className="campo mt-0.5"
          rows={linhas}
          value={valor}
          placeholder={placeholder}
          onChange={(e) => aoMudar(e.target.value)}
        />
      ) : (
        <input
          className="campo mt-0.5"
          type={tipo ?? "text"}
          value={valor}
          placeholder={placeholder}
          onChange={(e) => aoMudar(e.target.value)}
        />
      )}
    </label>
  );
  if (!ajuda) return caixa;
  // a ajuda fica fora do <label> para não entrar no nome acessível do campo
  return (
    <div>
      {caixa}
      <span className="suave mt-0.5 block text-xs">{ajuda}</span>
    </div>
  );
}

export function BotoesItem({
  i,
  total,
  aoMover,
  aoRemover,
  nome,
}: {
  i: number;
  total: number;
  aoMover: (para: number) => void;
  aoRemover: () => void;
  /** Completa o nome acessível dos botões ("Subir experiência 2"). */
  nome?: string;
}) {
  const sufixo = nome ? ` ${nome} ${i + 1}` : "";
  return (
    <div className="flex gap-1">
      <button type="button" className="botao px-2 py-0.5 text-xs" disabled={i === 0} onClick={() => aoMover(i - 1)} aria-label={`Subir${sufixo}`}>
        ↑
      </button>
      <button
        type="button"
        className="botao px-2 py-0.5 text-xs"
        disabled={i === total - 1}
        onClick={() => aoMover(i + 1)}
        aria-label={`Descer${sufixo}`}
      >
        ↓
      </button>
      <button type="button" className="botao botao-perigo px-2 py-0.5 text-xs" onClick={aoRemover} aria-label={`Remover${sufixo}`}>
        ✕
      </button>
    </div>
  );
}

export function Secao({
  titulo,
  aoAdicionar,
  rotuloAdicionar = "+ Adicionar",
  aberta = true,
  children,
}: {
  titulo: React.ReactNode;
  aoAdicionar?: () => void;
  rotuloAdicionar?: string;
  aberta?: boolean;
  children: React.ReactNode;
}) {
  return (
    <details open={aberta} className="painel-leve p-4">
      <summary className="cursor-pointer text-[15px] font-semibold">{titulo}</summary>
      <div className="mt-3 space-y-3">{children}</div>
      {aoAdicionar && (
        <button type="button" className="botao mt-3 text-sm" onClick={aoAdicionar}>
          {rotuloAdicionar}
        </button>
      )}
    </details>
  );
}

/** Lista de textos simples (tópicos, conquistas, certificações). */
export function ListaTextos({
  itens,
  aoMudar,
  rotulo,
  linhas,
  placeholder,
}: {
  itens: string[];
  aoMudar: (l: string[]) => void;
  rotulo: string;
  linhas?: number;
  placeholder?: string;
}) {
  return (
    <div className="space-y-2">
      {itens.map((t, i) => (
        <div key={i} className="flex items-start gap-2">
          <textarea
            className="campo text-sm"
            rows={linhas}
            value={t}
            placeholder={placeholder}
            aria-label={`${rotulo} ${i + 1}`}
            onChange={(e) => aoMudar(itens.map((x, j) => (j === i ? e.target.value : x)))}
          />
          <BotoesItem
            i={i}
            total={itens.length}
            nome={rotulo.toLowerCase()}
            aoMover={(para) => aoMudar(mover(itens, i, para))}
            aoRemover={() => aoMudar(itens.filter((_, j) => j !== i))}
          />
        </div>
      ))}
      <button type="button" className="botao text-xs" onClick={() => aoMudar([...itens, ""])}>
        + {rotulo}
      </button>
    </div>
  );
}
