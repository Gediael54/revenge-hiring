"use client";

import Notice from "@/components/Notice";

import { useServerForm } from "@/components/useServerForm";
import { entrar, type Retorno } from "@/app/acoes";

export default function FormLogin() {
  const [estado, acao, pendente] = useServerForm<Retorno>(entrar, {});
  return (
    <form onSubmit={acao} className="painel flex flex-col gap-3 p-5">
      <label className="block text-sm font-semibold">
        E-mail
        <input name="email" type="email" required autoComplete="email" placeholder="voce@exemplo.com" className="campo mt-1.5 font-normal" />
      </label>
      <button className="botao botao-primario min-h-12 w-full justify-center" disabled={pendente}>
        {pendente ? "Enviando…" : "Receber link de acesso"}
      </button>
      {estado.erro && <Notice tone="error">{estado.erro}</Notice>}
      {estado.ok && <Notice tone="success">{estado.ok}</Notice>}
    </form>
  );
}
