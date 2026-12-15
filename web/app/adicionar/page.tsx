import FormPedido from "@/components/FormPedido";
import { apagarPedido } from "@/app/acoes";
import { supabaseServidor } from "@/lib/supabase/server";
import Link from "next/link";
import { FaixaFlores, TucanoCarteiro } from "@/components/Floresta";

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
    <div className="space-y-4">
      <div className="flex items-center gap-5">
        <TucanoCarteiro />
        <div>
        <h1 className="titulo-pagina">Adicionar vaga</h1>
        <p className="suave mt-1.5 max-w-2xl text-[15px]">
          Achou uma vaga num post do LinkedIn, num grupo ou num site fora da lista? Cole o link ou o texto aqui. O robô gera
          o currículo e o Sobre Mim dela em poucos minutos.
        </p>
        </div>
      </div>
      {perfis?.length ? <FormPedido perfis={perfis} /> : <p>Crie um perfil antes.</p>}
      <section>
        <h2 className="mb-3 text-[22px] font-semibold">Enviadas</h2>
        <ul className="space-y-2.5">
          {(pedidos ?? []).map((p) => (
            <li key={p.id} className="painel-leve flex flex-wrap items-center gap-3.5 p-3.5 text-sm">
              <div className="min-w-0 flex-1">
                <div className="truncate">{p.titulo || p.url || "Vaga colada como texto"}</div>
                <div className="suave">
                  {nomes[p.perfil_id]} · {new Date(p.criado_em).toLocaleString("pt-BR")}
                  {p.erro && <span className="erro"> · {p.erro}</span>}
                </div>
              </div>
              <span className={p.status === "Processado" ? "etiqueta etiqueta-verde" : p.status === "Pendente" ? "etiqueta etiqueta-flor" : "etiqueta erro"}>{p.status}</span>
              {p.vaga_id && (
                <Link href={`/vagas/${p.vaga_id}`} className="botao text-sm">
                  Abrir a vaga gerada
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
      <FaixaFlores />
    </div>
  );
}
