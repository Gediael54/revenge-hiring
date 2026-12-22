"use client";

import { BotoesItem, Campo } from "@/components/PecasEditor";
import { mover } from "@/lib/curriculo";
import { type Conquista, ehHistoria, type Historia, linhaXYZ, novaHistoria } from "@/lib/perfil";

/**
 * Achievements of one experience: plain lines stay a text box; stories (from "Minha base") are a card with their
 * parts and the line the resume will get. Editing a story clears its "novo" mark.
 */
export default function ListaConquistas({
  itens,
  aoMudar,
  placeholder,
}: {
  itens: Conquista[];
  aoMudar: (l: Conquista[]) => void;
  placeholder?: string;
}) {
  const trocar = (i: number, c: Conquista) => aoMudar(itens.map((x, j) => (j === i ? c : x)));
  const botoes = (i: number, nome: string) => (
    <BotoesItem i={i} total={itens.length} nome={nome} aoMover={(para) => aoMudar(mover(itens, i, para))} aoRemover={() => aoMudar(itens.filter((_, j) => j !== i))} />
  );
  return (
    <div className="space-y-2">
      {itens.map((c, i) =>
        ehHistoria(c) ? (
          <CartaoHistoria key={c.id} h={c} aoMudar={(h) => trocar(i, h)} botoes={botoes(i, "história")} n={i + 1} />
        ) : (
          <div key={i} className="flex items-start gap-2">
            <textarea
              className="campo text-sm"
              value={c}
              placeholder={placeholder}
              aria-label={`Conquista ${i + 1}`}
              onChange={(e) => trocar(i, e.target.value)}
            />
            {botoes(i, "conquista")}
          </div>
        ),
      )}
      <div className="flex flex-wrap gap-1.5">
        <button type="button" className="botao text-xs" onClick={() => aoMudar([...itens, ""])}>
          + Conquista em uma linha
        </button>
        <button type="button" className="botao text-xs" onClick={() => aoMudar([...itens, novaHistoria()])}>
          + História (contexto, ação, resultado)
        </button>
      </div>
    </div>
  );
}

function CartaoHistoria({ h, aoMudar, botoes, n }: { h: Historia; aoMudar: (h: Historia) => void; botoes: React.ReactNode; n: number }) {
  const mudar = (parte: Partial<Historia>) => {
    const resto = { ...h };
    delete resto.novo;
    aoMudar({ ...resto, ...parte });
  };
  const linha = linhaXYZ(h);
  return (
    <div className="painel-leve space-y-2 p-3" style={{ background: h.novo ? "var(--flor-claro)" : undefined }} role="group" aria-label={`História ${n}`}>
      <div className="flex items-start justify-between gap-2">
        <p className="m-0 text-sm">
          {h.novo && <span className="etiqueta etiqueta-flor mr-1.5 align-middle">nova, revise</span>}
          <span className="suave">No currículo: </span>
          <b>{linha || "preencha a ação ou o resultado"}</b>
        </p>
        {botoes}
      </div>
      <div className="grid gap-2 sm:grid-cols-2">
        <Campo rotulo="Resultado (o que mudou)" longo valor={h.resultado} placeholder="Ex.: Reduzi o SLA das tabelas fato" aoMudar={(resultado) => mudar({ resultado })} />
        <Campo rotulo="Número" valor={h.metrica} placeholder="Ex.: de 12 h para 11 min" aoMudar={(metrica) => mudar({ metrica })} />
        <Campo rotulo="Como (a ação)" longo valor={h.acao} placeholder="Ex.: reescrevendo a carga incremental" aoMudar={(acao) => mudar({ acao })} />
        <Campo rotulo="Contexto (a situação antes)" longo valor={h.contexto} placeholder="Ex.: os relatórios da diretoria atrasavam" aoMudar={(contexto) => mudar({ contexto })} />
      </div>
      <Campo
        rotulo="Tecnologias (separadas por vírgula)"
        valor={h.tecnologias.join(", ")}
        aoMudar={(t) => mudar({ tecnologias: t.split(",").map((x) => x.trimStart()) })}
        ajuda="Só o contexto não entra no currículo; ele ajuda a escrever o Sobre Mim."
      />
    </div>
  );
}
