import FormPedido from "@/components/FormPedido";
import { apagarPedido } from "@/app/acoes";
import { supabaseServidor } from "@/lib/supabase/server";
import Link from "next/link";

export default async function Adicionar() {
  const supabase = await supabaseServidor();
  const { data: perfis } = await supabase.from("perfis").select("id, nome").order("criado_em");
  const { data: pedidos } = await supabase
    .from("pedidos")
    .select("id, url, titulo, empresa, status, erro, vaga_id, criado_em, perfil_id")
    .order("criado_em", { ascending: false })
    .limit(50);
  const nomes = Object.fromEntries((perfis ?? []).map((p) => [p.id, p.nome]));
  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold">Adicionar vaga</h1>
        <p className="suave text-sm">
          Achou uma vaga num post do LinkedIn, num grupo ou num site fora da lista? Cole o link ou o texto aqui. O robô gera
          o currículo e o Sobre Mim dela na próxima execução.
        </p>
      </div>
      {perfis?.length ? <FormPedido perfis={perfis} /> : <p>Crie um perfil antes.</p>}
      <section>
        <h2 className="mb-2 font-semibold">Enviadas</h2>
        <ul className="space-y-2">
          {(pedidos ?? []).map((p) => (
            <li key={p.id} className="painel flex flex-wrap items-center gap-3 p-3 text-sm">
              <div className="min-w-0 flex-1">
                <div className="truncate">{p.titulo || p.url || "Vaga colada como texto"}</div>
                <div className="suave">
                  {nomes[p.perfil_id]} · {new Date(p.criado_em).toLocaleString("pt-BR")}
                  {p.erro && <span className="erro"> · {p.erro}</span>}
                </div>
              </div>
              <span className="etiqueta">{p.status}</span>
              {p.vaga_id && (
                <Link href={`/vagas/${p.vaga_id}`} className="botao text-sm">
                  Ver vaga
                </Link>
              )}
              {p.status === "Pendente" && (
                <form action={apagarPedido.bind(null, p.id)}>
                  <button className="botao botao-perigo text-sm">Cancelar</button>
                </form>
              )}
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
