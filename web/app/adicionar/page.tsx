import FormPedido from "@/components/FormPedido";
import { apagarPedido } from "@/app/acoes";
import { supabaseServidor } from "@/lib/supabase/server";
import Link from "next/link";
import HelpTip from "@/components/HelpTip";
import PageHeader from "@/components/PageHeader";

export default async function Adicionar() {
  const supabase = await supabaseServidor();
  // independent queries: both at once
  const [{ data: perfis }, { data: pedidos }] = await Promise.all([
    supabase.from("perfis").select("id, nome").order("criado_em"),
    supabase
      .from("pedidos")
      .select("id, url, titulo, empresa, status, erro, vaga_id, criado_em, perfil_id")
      .order("criado_em", { ascending: false })
      .limit(50),
  ]);
  const nomes = Object.fromEntries((perfis ?? []).map((p) => [p.id, p.nome]));
  return (
    <div className="space-y-4">
      <PageHeader
        title="Adicionar vaga"
        context="Uma vaga vista fora das fontes do robô: post, grupo, indicação."
        help={<HelpTip label="Adicionar vaga">Cole o link ou o texto da vaga. O robô gera currículo e Sobre Mim em poucos minutos; a vaga aparece em “Enviadas” e depois na lista de vagas.</HelpTip>}
      />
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
    </div>
  );
}
