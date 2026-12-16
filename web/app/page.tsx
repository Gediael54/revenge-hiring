import Link from "next/link";
import ListaVagas from "@/components/ListaVagas";
import { databaseQuery } from "@/lib/dbSearch";
import SeletorPerfil from "@/components/SeletorPerfil";
import { supabaseServidor } from "@/lib/supabase/server";
import type { Vaga } from "@/lib/tipos";
import { jobTrack, loadTrackRules } from "@/lib/tracks";

const CAMPOS =
  "id, perfil_id, coletada_em, url, titulo, empresa, tipo, localizacao, senioridade, requisitos, salario, plano_saude, beneficios, contrato, frente, origem, tipo_fonte, status, aderente, motivo";

export default async function Inicio({ searchParams }: { searchParams: Promise<{ perfil?: string; q?: string }> }) {
  const { perfil: escolhido, q = "" } = await searchParams;
  const busca = databaseQuery(q);
  const supabase = await supabaseServidor();
  const { data: perfis } = await supabase.from("perfis").select("id, nome").order("criado_em");
  if (!perfis?.length) {
    return (
      <div className="painel p-6">
        <h1 className="titulo-pagina mb-2 text-3xl">Comece criando um perfil</h1>
        <p className="suave mb-4">O robô busca vagas para cada perfil: o que você procura e o seu “Meu Perfil”.</p>
        <Link href="/perfis/novo" className="botao botao-primario">Criar perfil</Link>
      </div>
    );
  }
  const perfilId = perfis.some((p) => p.id === escolhido) ? escolhido! : perfis[0].id;
  // as duas consultas dependem só do perfil: vão juntas
  const [{ data: vagas }, { data: execucao }, rules] = await Promise.all([
    (busca
      ? supabase.from("vagas").select(CAMPOS).eq("perfil_id", perfilId).textSearch("search", busca, { type: "websearch", config: "portuguese" })
      : supabase.from("vagas").select(CAMPOS).eq("perfil_id", perfilId)
    )
      .order("coletada_em", { ascending: false })
      .order("id", { ascending: false })
      .limit(2000),
    supabase
      .from("execucoes")
      .select("iniciada_em, novas, descartadas, falhas")
      .eq("perfil_id", perfilId)
      .order("iniciada_em", { ascending: false })
      .limit(1)
      .maybeSingle(),
    loadTrackRules(supabase),
  ]);
  const jobs = ((vagas ?? []) as unknown as Vaga[]).map((v) => ({ ...v, track: jobTrack(v, rules) }));

  return (
    <ListaVagas
      vagas={jobs}
      tracks={rules.labels}
      buscaInicial={q}
      topo={
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h1 className="titulo-pagina">Vagas</h1>
            {execucao && (
              <p className="suave mt-1.5 text-[15px]">
                Última busca: {new Date(execucao.iniciada_em).toLocaleString("pt-BR")} · {execucao.novas} novas,{" "}
                {execucao.descartadas} não aderentes, {execucao.falhas} com erro
              </p>
            )}
          </div>
          <div className="flex items-end gap-3">
            <SeletorPerfil perfis={perfis} atual={perfilId} />
            <Link href="/adicionar" className="botao botao-primario">
              + Adicionar vaga
            </Link>
          </div>
        </div>
      }
    />
  );
}
