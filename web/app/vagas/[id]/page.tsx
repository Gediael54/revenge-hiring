import Link from "next/link";
import { notFound } from "next/navigation";
import AcoesVaga from "@/components/AcoesVaga";
import EditorCurriculo from "@/components/EditorCurriculo";
import { supabaseServidor } from "@/lib/supabase/server";
import type { Vaga } from "@/lib/tipos";
import { nivelBeneficios, rotulo, ROTULO_NIVEL } from "@/lib/beneficios";
import { dataBr } from "@/lib/vagas";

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
  const { data } = await supabase.from("vagas").select("*").eq("id", Number(id)).maybeSingle();
  if (!data) notFound();
  const v = data as Vaga;
  const ben = nivelBeneficios(v);

  return (
    <div className="space-y-5">
      <Link href={`/?perfil=${v.perfil_id}`} className="suave text-sm hover:underline">
        ← Vagas
      </Link>
      <header className="space-y-1">
        <h1 className="titulo-pagina text-[38px]">{v.titulo}</h1>
        <p className="suave">
          {v.empresa} · {v.tipo} {v.localizacao && `· ${v.localizacao}`} · coletada em {dataBr(v.coletada_em)} ·{" "}
          {v.origem}
        </p>
        <div className="flex flex-wrap gap-1.5">
          {[v.frente, v.senioridade, v.contrato, v.salario && `Salário: ${v.salario}`, ROTULO_NIVEL[ben.nivel]]
            .filter(Boolean)
            .map((t) => (
              <span key={t} className={t === ROTULO_NIVEL[ben.nivel] && ben.nivel ? "etiqueta etiqueta-flor" : t === v.frente ? "etiqueta etiqueta-verde" : "etiqueta"}>
                {t}
              </span>
            ))}
        </div>
        {v.status === "Não aderente" && v.motivo && <p className="suave text-sm">Por que o robô descartou: {v.motivo}</p>}
      </header>

      <AcoesVaga vaga={v} />

      <div className="grid gap-5 lg:grid-cols-2">
        <div className="painel space-y-4 p-5">
          <Bloco titulo="O que você vai fazer" texto={v.atividades} />
          <Bloco titulo="Requisitos e diferenciais" texto={v.requisitos} />
          <section>
            <h2 className="mb-1 text-lg font-semibold">Benefícios</h2>
            {ben.tem.size > 0 && (
              <div className="mb-2 flex flex-wrap gap-1.5">
                {[...ben.tem].map((b) => (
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

      {v.curriculo || v.curriculo_editado ? (
        <EditorCurriculo vaga={v} />
      ) : (
        <p className="painel suave p-4 text-sm">
          Esta vaga não tem currículo gerado pelo robô{v.status === "Não aderente" ? " (foi considerada não aderente)" : ""}.
          Para gerar, adicione o link em <Link href="/adicionar" className="underline">Adicionar vaga</Link>.
        </p>
      )}
    </div>
  );
}
