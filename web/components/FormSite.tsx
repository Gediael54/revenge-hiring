"use client";

import Notice from "@/components/Notice";

import { useServerForm } from "@/components/useServerForm";
import { adicionarSite, type Retorno } from "@/app/acoes";
import HelpTip from "@/components/HelpTip";

export default function FormSite({ empresas = [] }: { empresas?: string[] }) {
  const [estado, acao, pendente] = useServerForm<Retorno>(adicionarSite, {});
  return (
    <form onSubmit={acao} className="painel formulario flex flex-wrap items-end gap-3 p-4">

      <label className="text-sm">
        Empresa
        <input name="empresa" required className="campo mt-1" list="empresas-cadastradas" autoComplete="off" />
        <datalist id="empresas-cadastradas">
          {empresas.map((e) => (
            <option key={e} value={e} />
          ))}
        </datalist>
      </label>
      <label className="min-w-64 flex-1 text-sm">
        <span className="flex flex-wrap items-center gap-1.5">
          Página de vagas
          <HelpTip label="Qual página informar">
            A <b>página onde a empresa lista as vagas</b>: <code>/carreiras</code>, <code>/trabalhe-conosco</code> ou a página
            dela na Gupy. A página inicial do site não serve. Ao salvar, conferimos se a página abre e se a empresa já está
            na lista.
          </HelpTip>
        </span>
        <input name="url" type="url" required placeholder="https://empresa.com/carreiras" className="campo mt-1" />
      </label>
      <button className="botao botao-primario" disabled={pendente}>
        Adicionar
      </button>
      {estado.erro && <div className="w-full"><Notice tone="error">{estado.erro}</Notice></div>}
      {estado.ok && <div className="w-full"><Notice tone={estado.ok.includes("não parece") ? "warning" : "success"}>{estado.ok}</Notice></div>}
    </form>
  );
}
