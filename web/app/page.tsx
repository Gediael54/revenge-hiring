import Link from "next/link";
import ListaVagas from "@/components/ListaVagas";
import PageHeader from "@/components/PageHeader";
import { databaseQuery } from "@/lib/dbSearch";
import { supabaseServidor } from "@/lib/supabase/server";
import type { Vaga } from "@/lib/tipos";
import { loadTechDictionary } from "@/lib/technologies";
import { jobTrack, loadTrackRules } from "@/lib/tracks";
import { stackDaVaga } from "@/lib/vagas";

const CAMPOS =
  "id, perfil_id, coletada_em, url, titulo, empresa, tipo, localizacao, senioridade, requisitos, salario, plano_saude, beneficios, contrato, frente, origem, tipo_fonte, status, aderente, motivo, match_rule, match_score";

export default async function Inicio({ searchParams }: { searchParams: Promise<{ q?: string }> }) {
  const { q = "" } = await searchParams;
  const busca = databaseQuery(q);
  const supabase = await supabaseServidor();
  // the account's only profile (created with the account; RLS shows each person just their own)
  const { data: perfil } = await supabase.from("perfis").select("id, ativo").maybeSingle();
  if (!perfil) {
    return <PageHeader title="Vagas" context="Sua conta ainda não tem perfil. Peça a quem administra o site para conferir o seu acesso." />;
  }
  const perfilId = perfil.id;
  // the queries depend only on the profile: they go together
  const [{ data: vagas }, { data: execucao }, rules, dictionary] = await Promise.all([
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
    loadTechDictionary(supabase),
  ]);
  const jobs = ((vagas ?? []) as unknown as Vaga[]).map((v) => ({ ...v, track: jobTrack(v, rules, dictionary), stack: stackDaVaga(v, dictionary) }));

  return (
    <ListaVagas
      vagas={jobs}
      tracks={rules.labels}
      buscaInicial={q}
      contexto={
        perfil.ativo
          ? execucao &&
            `Última busca: ${new Date(execucao.iniciada_em).toLocaleString("pt-BR")} · ${execucao.novas} novas, ${execucao.descartadas} não aderentes, ${execucao.falhas} com erro`
          : "Seu perfil está pausado: preencha o Meu perfil e marque “Ativo” para o robô buscar vagas para você."
      }
      acao={
        <Link href="/adicionar" className="botao botao-primario">
          + Adicionar vaga
        </Link>
      }
    />
  );
}
