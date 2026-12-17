import Link from "next/link";
import { notFound } from "next/navigation";
import AcoesVaga from "@/components/AcoesVaga";
import EditorCurriculo from "@/components/EditorCurriculo";
import Interview from "@/components/Interview";
import ResumeFromStories from "@/components/ResumeFromStories";
import { loadInterviewData } from "@/app/interviewData";
import { jobQuestions } from "@/lib/interview";
import JobFacts from "@/components/JobFacts";
import MatchChips from "@/components/MatchChips";
import PageHeader from "@/components/PageHeader";
import { workMode } from "@/lib/jobFields";
import { supabaseServidor } from "@/lib/supabase/server";
import type { Vaga } from "@/lib/tipos";
import { beneficiosDaVaga, rotulo } from "@/lib/beneficios";
import { dataBr } from "@/lib/vagas";
import { jobTrack, loadTrackRules } from "@/lib/tracks";

function Bloco({ titulo, texto }: { titulo: string; texto: string }) {
  if (!texto) return null;
  return (
    <section>
      <h2 className="mb-1 text-lg font-semibold">{titulo}</h2>
      <p className="whitespace-pre-line text-sm leading-relaxed">{texto.replaceAll("; ", ";\n")}</p>
    </section>
  );
}

export default async function PaginaVaga({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const supabase = await supabaseServidor();
  const [{ data }, rules, interview] = await Promise.all([
    supabase.from("vagas").select("*").eq("id", Number(id)).maybeSingle(),
    loadTrackRules(supabase),
    loadInterviewData(supabase),
  ]);
  if (!data) notFound();
  const v = data as Vaga;
  // #16: the job's technologies the base lacks, asked the interview's way
  const questions = interview ? jobQuestions(v, interview.state, interview.rows, interview.dismissed) : [];
  const ben = beneficiosDaVaga(v);

  return (
    <div className="space-y-4">
      <PageHeader
        title={v.titulo}
        context={[v.empresa, workMode(v.tipo), v.localizacao, `coletada em ${dataBr(v.coletada_em)}`, v.origem].filter(Boolean).join(" · ")}
        action={
          <Link href="/" className="botao">
            ← Vagas
          </Link>
        }
      >
        <JobFacts
          facts={[
            { label: "Frente", value: jobTrack(v, rules), tone: "green" },
            { label: "Nível", value: v.senioridade || "—" },
            { label: "Modalidade", value: workMode(v.tipo) },
            { label: "Contrato", value: v.contrato || "Não informado" },
            { label: "Salário", value: v.salario || "Não informado" },
            {
              label: "Benefícios",
              value: ben.length ? ben.map(rotulo).slice(0, 3).join(", ") + (ben.length > 3 ? ` +${ben.length - 3}` : "") : "Não informados",
              tone: ben.length ? "flower" : "",
            },
          ]}
        />
        <div className="flex flex-wrap gap-2">
          <MatchChips vaga={v} />
        </div>
      </PageHeader>

      <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)]">
        <div className="painel space-y-3 p-4">
          <Bloco titulo="O que você vai fazer" texto={v.atividades} />
          <Bloco titulo="Requisitos e diferenciais" texto={v.requisitos} />
          <section>
            <h2 className="mb-1 text-lg font-semibold">Benefícios</h2>
            {ben.length > 0 && (
              <div className="mb-2 flex flex-wrap gap-1.5">
                {ben.map((b) => (
                  <span key={b} className="etiqueta etiqueta-flor">
                    {rotulo(b)}
                  </span>
                ))}
              </div>
            )}
            <p className="whitespace-pre-line text-sm leading-relaxed">{v.beneficios || "Não informado"}</p>
          </section>
        </div>
        <div className="space-y-4">
          <AcoesVaga vaga={v} />
          {interview && (
            <Interview
              perfilId={interview.perfilId}
              questions={questions}
              title="Termos da vaga que faltam na sua base"
              intro="Tecnologias que esta vaga pede e que não aparecem em nenhuma história ou skill sua. A resposta entra na Minha base e o currículo pode usá-la."
              done="A sua base já cobre as tecnologias que esta vaga pede."
            />
          )}
          {v.curriculo_link && (
            <p className="text-sm">
              Currículo antigo (planilha):{" "}
              <a href={v.curriculo_link} target="_blank" rel="noreferrer" className="underline">
                abrir no Drive
              </a>
            </p>
          )}
        </div>
      </div>

      {interview && <ResumeFromStories vagaId={v.id} replaces={Boolean(v.curriculo_editado)} />}
      {v.curriculo || v.curriculo_editado ? (
        // a new edited resume (e.g. assembled from the stories) starts the editor over
        <EditorCurriculo key={v.atualizada_em} vaga={v} />
      ) : (
        <p className="painel suave p-4 text-sm">
          Esta vaga não tem currículo gerado pelo robô{v.status === "Não aderente" ? " (foi considerada não aderente)" : ""}.
          Monte um das suas histórias acima ou, para o robô gerar, adicione o link em{" "}
          <Link href="/adicionar" className="underline">Adicionar vaga</Link>.
        </p>
      )}
    </div>
  );
}
