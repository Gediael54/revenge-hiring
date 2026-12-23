import Link from "next/link";
import ListaVagas from "@/components/ListaVagas";
import PageHeader from "@/components/PageHeader";
import { callApi } from "@/lib/api";
import type { JobList } from "@/lib/tipos";

/** The first page of the account's jobs, from the API (GET /jobs); the filters then go through app/api/jobs. */
export default async function Inicio({ searchParams }: { searchParams: Promise<{ q?: string }> }) {
  const { q = "" } = await searchParams;
  const r = await callApi<JobList>(`/jobs?q=${encodeURIComponent(q)}`);
  if (r.erro !== undefined) return <PageHeader title="Vagas" context={r.erro} />;
  const { active, last_run: execucao } = r.data;

  return (
    <ListaVagas
      initial={r.data}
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
