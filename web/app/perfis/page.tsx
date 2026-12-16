import Link from "next/link";
import HelpTip from "@/components/HelpTip";
import PageHeader from "@/components/PageHeader";
import { supabaseServidor } from "@/lib/supabase/server";

export default async function Perfis() {
  const supabase = await supabaseServidor();
  const { data: perfis } = await supabase
    .from("perfis")
    .select("id, nome, ativo, cargos, modalidades, atualizado_em")
    .order("criado_em");
  return (
    <div className="space-y-4">
      <PageHeader
        title="Perfis"
        context="O robô busca vagas para todos os perfis ativos, todo dia às 8h."
        help={<HelpTip label="Perfis">Clique num perfil para editar o que ele procura e o Meu Perfil.</HelpTip>}
        action={
          <Link href="/perfis/novo" className="botao botao-primario">
            + Novo perfil
          </Link>
        }
      />
      <ul className="space-y-3.5">
        {(perfis ?? []).map((p) => (
          <li key={p.id} className="painel cartao-vaga relative flex flex-wrap items-center gap-4 p-4">
            <div className="min-w-0 flex-1">
              {/* o link cobre o cartão inteiro (::after), sem aninhar os botões dentro dele */}
              <Link
                href={`/perfis/${p.id}`}
                className="text-lg font-semibold underline decoration-2 underline-offset-4 after:absolute after:inset-0 after:content-['']"
                style={{ textDecorationColor: "var(--sol)" }}
              >
                {p.nome}
              </Link>{" "}
              {p.ativo ? <span className="etiqueta etiqueta-verde">ativo</span> : <span className="etiqueta">pausado</span>}
              <p className="suave mt-1 line-clamp-2 text-sm">{p.cargos || "Sem cargos definidos"}</p>
              <p className="suave mt-1 text-xs">{(p.modalidades as string[]).join(" · ")}</p>
            </div>
            <div className="relative z-10 flex flex-wrap gap-2">
              <Link href={`/?perfil=${p.id}`} className="botao text-sm">
                Ver vagas deste perfil
              </Link>
              <Link href={`/perfis/${p.id}/base`} className="botao text-sm">
                Minha base
              </Link>
              <Link href={`/perfis/${p.id}`} className="botao botao-primario text-sm">
                Editar perfil →
              </Link>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
