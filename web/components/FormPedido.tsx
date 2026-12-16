"use client";

import Notice from "@/components/Notice";

import { useActionState } from "react";
import { adicionarPedido, type Retorno } from "@/app/acoes";

export default function FormPedido({ perfis }: { perfis: { id: string; nome: string }[] }) {
  const [estado, acao, pendente] = useActionState<Retorno, FormData>(adicionarPedido, {});
  return (
    <form action={acao} className="painel formulario grid gap-3.5 p-5 sm:grid-cols-2">
      <label className="text-sm">
        Perfil
        <select name="perfil_id" className="campo mt-1" defaultValue={perfis[0].id}>
          {perfis.map((p) => (
            <option key={p.id} value={p.id}>
              {p.nome}
            </option>
          ))}
        </select>
      </label>
      <label className="text-sm">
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
