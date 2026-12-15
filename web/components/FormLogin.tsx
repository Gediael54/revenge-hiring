"use client";

import { useActionState } from "react";
import { entrar, type Retorno } from "@/app/acoes";

export default function FormLogin() {
  const [estado, acao, pendente] = useActionState<Retorno, FormData>(entrar, {});
  return (
    <form action={acao} className="painel space-y-3 p-5">
      <label className="block text-sm">
        E-mail
        <input name="email" type="email" required autoComplete="email" className="campo mt-1" />
      </label>
      <button className="botao botao-primario w-full justify-center" disabled={pendente}>
        {pendente ? "Enviando…" : "Receber link de acesso"}
      </button>
      {estado.erro && <p className="erro text-sm">{estado.erro}</p>}
      {estado.ok && <p className="sucesso text-sm">{estado.ok}</p>}
    </form>
  );
}
