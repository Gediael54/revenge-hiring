"use client";

import { useActionState } from "react";
import { adicionarSite, type Retorno } from "@/app/acoes";

export default function FormSite() {
  const [estado, acao, pendente] = useActionState<Retorno, FormData>(adicionarSite, {});
  return (
    <form action={acao} className="painel flex flex-wrap items-end gap-3 p-4">
      <label className="text-sm">
        Empresa
        <input name="empresa" required className="campo mt-1" />
      </label>
      <label className="min-w-64 flex-1 text-sm">
        Página de vagas
        <input name="url" type="url" required placeholder="https://empresa.com/carreiras" className="campo mt-1" />
      </label>
      <button className="botao botao-primario" disabled={pendente}>
        Adicionar
      </button>
      {estado.erro && <p className="erro w-full text-sm">{estado.erro}</p>}
      {estado.ok && <p className="sucesso w-full text-sm">{estado.ok}</p>}
    </form>
  );
}
