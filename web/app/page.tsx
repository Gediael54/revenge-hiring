import Link from "next/link";
import ListaVagas from "@/components/ListaVagas";
import PageHeader from "@/components/PageHeader";
import { callApi } from "@/lib/api";
import type { JobOptions, Vaga } from "@/lib/tipos";

type JobList = {
  active: boolean;
  last_run: { iniciada_em: string; novas: number; descartadas: number; falhas: number } | null;
  jobs: Vaga[];
  options: JobOptions;
};

/** The account's jobs with their labels, from the API (GET /jobs: search, track, filters' options). */
export default async function Inicio({ searchParams }: { searchParams: Promise<{ q?: string }> }) {
  const { q = "" } = await searchParams;
  const r = await callApi<JobList>(`/jobs?q=${encodeURIComponent(q)}`);
  if (r.erro !== undefined) return <PageHeader title="Vagas" context={r.erro} />;
  const { active, last_run: execucao, jobs, options } = r.data;

  return (
    <ListaVagas
      vagas={jobs}
      options={options}
      buscaInicial={q}
      contexto={
        active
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
