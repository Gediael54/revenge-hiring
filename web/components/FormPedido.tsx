"use client";

import Notice from "@/components/Notice";

import { useServerForm } from "@/components/useServerForm";
import { adicionarPedido, type Retorno } from "@/app/acoes";

/** A job seen outside the robot's sources, for the account's only profile. */
export default function FormPedido({ perfilId }: { perfilId: string }) {
  const [estado, acao, pendente] = useServerForm<Retorno>(adicionarPedido, {});
  return (
    <form onSubmit={acao} className="painel formulario grid gap-3.5 p-5 sm:grid-cols-2">
      <input type="hidden" name="perfil_id" value={perfilId} />
      <label className="text-sm sm:col-span-2">
        Link da vaga
        <input name="url" type="url" placeholder="https://…" className="campo mt-1" />
      </label>
      <label className="text-sm">
        Título (opcional)
        <input name="titulo" className="campo mt-1" />
      </label>
      <label className="text-sm">
        Empresa (opcional)
        <input name="empresa" className="campo mt-1" />
      </label>
      <label className="text-sm sm:col-span-2">
        Descrição (cole o texto se não tiver link, ou se a página exigir login)
        <textarea name="descricao" rows={6} className="campo mt-1" />
      </label>
      <label className="text-sm sm:col-span-2">
        Observações (opcional)
        <input name="observacoes" placeholder="Ex.: indicação do Fulano, vaga vista num post" className="campo mt-1" />
      </label>
      <div className="flex items-center gap-3 sm:col-span-2">
        <button className="botao botao-primario min-h-12" disabled={pendente}>
          {pendente ? "Enviando…" : "Enviar para o robô"}
        </button>
        {estado.erro && <Notice tone="error">{estado.erro}</Notice>}
        {estado.ok && <Notice tone="success">{estado.ok}</Notice>}
      </div>
    </form>
  );
}
