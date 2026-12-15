import Link from "next/link";
import { supabaseServidor } from "@/lib/supabase/server";

export default async function Perfis() {
  const supabase = await supabaseServidor();
  const { data: perfis } = await supabase
    .from("perfis")
    .select("id, nome, ativo, cargos, modalidades, atualizado_em")
    .order("criado_em");
  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="titulo-pagina">Perfis</h1>
        <Link href="/perfis/novo" className="botao botao-primario">
          Novo perfil
        </Link>
      </div>
      <p className="suave text-sm">
        Cada perfil tem o próprio “Meu Perfil”, os cargos que procura e as preferências. O robô busca vagas para todos os
        perfis ativos, todo dia às 8h.
      </p>
      <ul className="space-y-3.5">
        {(perfis ?? []).map((p) => (
          <li key={p.id} className="painel flex flex-wrap items-center gap-4 p-4">
            <div className="min-w-0 flex-1">
              <Link href={`/perfis/${p.id}`} className="text-lg font-semibold hover:underline">
                {p.nome}
              </Link>{" "}
              {p.ativo ? <span className="etiqueta etiqueta-verde">ativo</span> : <span className="etiqueta suave">pausado</span>}
              <p className="suave truncate text-sm">{p.cargos || "Sem cargos definidos"}</p>
            </div>
            <span className="suave text-sm">{(p.modalidades as string[]).join(", ")}</span>
            <Link href={`/?perfil=${p.id}`} className="botao text-sm">
              Ver vagas
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
