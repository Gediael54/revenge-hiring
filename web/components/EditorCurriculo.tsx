"use client";

import { useEffect, useRef, useState, useTransition } from "react";
import { salvarCurriculo } from "@/app/acoes";
import { baixar } from "@/components/AcoesVaga";
import { gerarPdf } from "@/components/CurriculoPdf";
import { limpar, mover, nomeArquivo, normalizar } from "@/lib/curriculo";
import type { Curriculo, Vaga } from "@/lib/tipos";

type Props = { vaga: Pick<Vaga, "id" | "empresa" | "titulo" | "idioma" | "curriculo" | "curriculo_editado"> };

function Campo({
  rotulo,
  valor,
  aoMudar,
  linhas,
}: {
  rotulo: string;
  valor: string;
  aoMudar: (v: string) => void;
  linhas?: number;
}) {
  return (
    <label className="block text-sm">
      <span className="suave">{rotulo}</span>
      {linhas ? (
        <textarea className="campo mt-0.5" rows={linhas} value={valor} onChange={(e) => aoMudar(e.target.value)} />
      ) : (
        <input className="campo mt-0.5" value={valor} onChange={(e) => aoMudar(e.target.value)} />
      )}
    </label>
  );
}

function BotoesItem({ i, total, aoMover, aoRemover }: { i: number; total: number; aoMover: (para: number) => void; aoRemover: () => void }) {
  return (
    <div className="flex gap-1">
      <button type="button" className="botao px-2 py-0.5 text-xs" disabled={i === 0} onClick={() => aoMover(i - 1)} aria-label="Subir">
        ↑
      </button>
      <button type="button" className="botao px-2 py-0.5 text-xs" disabled={i === total - 1} onClick={() => aoMover(i + 1)} aria-label="Descer">
        ↓
      </button>
      <button type="button" className="botao botao-perigo px-2 py-0.5 text-xs" onClick={aoRemover} aria-label="Remover">
        ✕
      </button>
    </div>
  );
}

function Secao({ titulo, aoAdicionar, children }: { titulo: string; aoAdicionar?: () => void; children: React.ReactNode }) {
  return (
    <details open className="painel-leve p-4">
      <summary className="cursor-pointer text-[15px] font-semibold">{titulo}</summary>
      <div className="mt-3 space-y-3">{children}</div>
      {aoAdicionar && (
        <button type="button" className="botao mt-3 text-sm" onClick={aoAdicionar}>
          + Adicionar
        </button>
      )}
    </details>
  );
}

/** Lista de textos simples (tópicos, idiomas, certificações). */
function ListaTextos({ itens, aoMudar, rotulo }: { itens: string[]; aoMudar: (l: string[]) => void; rotulo: string }) {
  return (
    <div className="space-y-2">
      {itens.map((t, i) => (
        <div key={i} className="flex items-start gap-2">
          <textarea
            className="campo text-sm"
            rows={2}
            value={t}
            aria-label={`${rotulo} ${i + 1}`}
            onChange={(e) => aoMudar(itens.map((x, j) => (j === i ? e.target.value : x)))}
          />
          <BotoesItem
            i={i}
            total={itens.length}
            aoMover={(para) => aoMudar(mover(itens, i, para))}
            aoRemover={() => aoMudar(itens.filter((_, j) => j !== i))}
          />
        </div>
      ))}
      <button type="button" className="botao text-xs" onClick={() => aoMudar([...itens, ""])}>
        + {rotulo}
      </button>
    </div>
  );
}

export default function EditorCurriculo({ vaga }: Props) {
  const original = normalizar(vaga.curriculo);
  const [cv, setCv] = useState<Curriculo>(normalizar(vaga.curriculo_editado ?? vaga.curriculo));
  const [editado, setEditado] = useState(Boolean(vaga.curriculo_editado));
  const [sujo, setSujo] = useState(false);
  const [previa, setPrevia] = useState<string>("");
  const [aviso, setAviso] = useState("");
  const [salvando, iniciar] = useTransition();
  const urlAnterior = useRef<string>("");

  // pré-visualização: gera o PDF 600 ms depois da última edição
  useEffect(() => {
    let cancelado = false;
    const t = setTimeout(async () => {
      const blob = await gerarPdf(limpar(cv), vaga.idioma);
      if (cancelado) return;
      const url = URL.createObjectURL(blob);
      if (urlAnterior.current) URL.revokeObjectURL(urlAnterior.current);
      urlAnterior.current = url;
      setPrevia(url);
    }, 600);
    return () => {
      cancelado = true;
      clearTimeout(t);
    };
  }, [cv, vaga.idioma]);

  function mudar(parcial: Partial<Curriculo>) {
    setCv((c) => ({ ...c, ...parcial }));
    setSujo(true);
    setAviso("");
  }

  function salvar() {
    iniciar(async () => {
      const r = await salvarCurriculo(vaga.id, cv);
      setAviso(r.erro ?? r.ok ?? "");
      if (!r.erro) {
        setSujo(false);
        setEditado(true);
      }
    });
  }

  function restaurar() {
    if (!confirm("Descartar as suas edições e voltar ao currículo gerado pelo robô?")) return;
    iniciar(async () => {
      const r = await salvarCurriculo(vaga.id, null);
      setAviso(r.erro ?? r.ok ?? "");
      if (!r.erro) {
        setCv(original);
        setSujo(false);
        setEditado(false);
      }
    });
  }

  async function baixarPdf() {
    const blob = await gerarPdf(limpar(cv), vaga.idioma);
    baixar(blob, nomeArquivo(vaga.empresa, vaga.titulo, new Date().toISOString()));
  }

  return (
    <section className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <h2 className="m-0 text-[26px] font-semibold">Currículo para esta vaga</h2>
        {editado && <span className="etiqueta etiqueta-verde">editado por você</span>}
        {sujo && <span className="etiqueta etiqueta-flor erro">alterações não salvas</span>}
        <div className="ml-auto flex flex-wrap gap-2">
          <button className="botao botao-primario" onClick={salvar} disabled={salvando || !sujo}>
            {salvando ? "Salvando…" : "Salvar edições"}
          </button>
          <button className="botao" onClick={baixarPdf}>
            Baixar PDF
          </button>
          {vaga.curriculo && (editado || sujo) && (
            <button className="botao" onClick={restaurar} disabled={salvando}>
              Restaurar original
            </button>
          )}
        </div>
      </div>
      {aviso && <p className="sucesso text-sm">{aviso}</p>}

      <div className="grid gap-4 lg:grid-cols-2">
        <div className="space-y-3">
          <Secao titulo="Cabeçalho">
            <Campo rotulo="Nome" valor={cv.nome} aoMudar={(nome) => mudar({ nome })} />
            <Campo rotulo="Subtítulo (foco da vaga)" valor={cv.subtitulo} aoMudar={(subtitulo) => mudar({ subtitulo })} />
            {cv.contatos.map((c, i) => (
              <div key={i} className="flex items-end gap-2">
                <div className="grid flex-1 gap-2 sm:grid-cols-2">
                  <Campo
                    rotulo="Contato"
                    valor={c.texto}
                    aoMudar={(texto) => mudar({ contatos: cv.contatos.map((x, j) => (j === i ? { ...x, texto } : x)) })}
                  />
                  <Campo
                    rotulo="Link (opcional)"
                    valor={c.url ?? ""}
                    aoMudar={(url) => mudar({ contatos: cv.contatos.map((x, j) => (j === i ? { ...x, url } : x)) })}
                  />
                </div>
                <BotoesItem
                  i={i}
                  total={cv.contatos.length}
                  aoMover={(p) => mudar({ contatos: mover(cv.contatos, i, p) })}
                  aoRemover={() => mudar({ contatos: cv.contatos.filter((_, j) => j !== i) })}
                />
              </div>
            ))}
            <button type="button" className="botao text-xs" onClick={() => mudar({ contatos: [...cv.contatos, { texto: "", url: "" }] })}>
              + Contato
            </button>
          </Secao>

          <Secao titulo="Resumo">
            <Campo rotulo="Resumo profissional" valor={cv.resumo} aoMudar={(resumo) => mudar({ resumo })} linhas={5} />
          </Secao>

          <Secao titulo="Competências" aoAdicionar={() => mudar({ competencias: [...cv.competencias, { categoria: "", itens: "" }] })}>
            {cv.competencias.map((c, i) => (
              <div key={i} className="flex items-end gap-2">
                <div className="grid flex-1 gap-2 sm:grid-cols-3">
                  <Campo
                    rotulo="Categoria"
                    valor={c.categoria}
                    aoMudar={(categoria) => mudar({ competencias: cv.competencias.map((x, j) => (j === i ? { ...x, categoria } : x)) })}
                  />
                  <div className="sm:col-span-2">
                    <Campo
                      rotulo="Itens"
                      valor={c.itens}
                      aoMudar={(itens) => mudar({ competencias: cv.competencias.map((x, j) => (j === i ? { ...x, itens } : x)) })}
                    />
                  </div>
                </div>
                <BotoesItem
                  i={i}
                  total={cv.competencias.length}
                  aoMover={(p) => mudar({ competencias: mover(cv.competencias, i, p) })}
                  aoRemover={() => mudar({ competencias: cv.competencias.filter((_, j) => j !== i) })}
                />
              </div>
            ))}
          </Secao>

          <Secao
            titulo="Experiências · tópicos no método XYZ"
            aoAdicionar={() => mudar({ experiencias: [...cv.experiencias, { cargo: "", empresa: "", periodo: "", local: "", topicos: [""] }] })}
          >
            <p className="m-0 text-xs font-semibold" style={{ color: "var(--rio)" }}>
              Conquistei [X], medido por [Y], fazendo [Z]
            </p>
            {cv.experiencias.map((e, i) => {
              const alterar = (parcial: Partial<typeof e>) =>
                mudar({ experiencias: cv.experiencias.map((x, j) => (j === i ? { ...x, ...parcial } : x)) });
              return (
                <div key={i} className="space-y-2 border-t pt-3 first:border-t-0 first:pt-0" style={{ borderColor: "var(--borda)" }}>
                  <div className="flex items-start justify-between gap-2">
                    <div className="grid flex-1 gap-2 sm:grid-cols-2">
                      <Campo rotulo="Cargo" valor={e.cargo} aoMudar={(cargo) => alterar({ cargo })} />
                      <Campo rotulo="Empresa" valor={e.empresa} aoMudar={(empresa) => alterar({ empresa })} />
                      <Campo rotulo="Período" valor={e.periodo} aoMudar={(periodo) => alterar({ periodo })} />
                      <Campo rotulo="Local" valor={e.local ?? ""} aoMudar={(local) => alterar({ local })} />
                    </div>
                    <BotoesItem
                      i={i}
                      total={cv.experiencias.length}
                      aoMover={(p) => mudar({ experiencias: mover(cv.experiencias, i, p) })}
                      aoRemover={() => mudar({ experiencias: cv.experiencias.filter((_, j) => j !== i) })}
                    />
                  </div>
                  <ListaTextos rotulo="Tópico" itens={e.topicos} aoMudar={(topicos) => alterar({ topicos })} />
                </div>
              );
            })}
          </Secao>

          <Secao titulo="Projetos" aoAdicionar={() => mudar({ projetos: [...(cv.projetos ?? []), { nome: "", descricao: "" }] })}>
            {(cv.projetos ?? []).map((p, i) => (
              <div key={i} className="flex items-start gap-2">
                <div className="flex-1 space-y-2">
                  <Campo
                    rotulo="Projeto"
                    valor={p.nome}
                    aoMudar={(nome) => mudar({ projetos: cv.projetos!.map((x, j) => (j === i ? { ...x, nome } : x)) })}
                  />
                  <Campo
                    rotulo="Descrição"
                    linhas={2}
                    valor={p.descricao}
                    aoMudar={(descricao) => mudar({ projetos: cv.projetos!.map((x, j) => (j === i ? { ...x, descricao } : x)) })}
                  />
                </div>
                <BotoesItem
                  i={i}
                  total={cv.projetos!.length}
                  aoMover={(para) => mudar({ projetos: mover(cv.projetos!, i, para) })}
                  aoRemover={() => mudar({ projetos: cv.projetos!.filter((_, j) => j !== i) })}
                />
              </div>
            ))}
          </Secao>

          <Secao titulo="Formação" aoAdicionar={() => mudar({ formacao: [...cv.formacao, { curso: "", instituicao: "", periodo: "" }] })}>
            {cv.formacao.map((f, i) => (
              <div key={i} className="flex items-end gap-2">
                <div className="grid flex-1 gap-2 sm:grid-cols-3">
                  <Campo
                    rotulo="Curso"
                    valor={f.curso}
                    aoMudar={(curso) => mudar({ formacao: cv.formacao.map((x, j) => (j === i ? { ...x, curso } : x)) })}
                  />
                  <Campo
                    rotulo="Instituição"
                    valor={f.instituicao}
                    aoMudar={(instituicao) => mudar({ formacao: cv.formacao.map((x, j) => (j === i ? { ...x, instituicao } : x)) })}
                  />
                  <Campo
                    rotulo="Período"
                    valor={f.periodo ?? ""}
                    aoMudar={(periodo) => mudar({ formacao: cv.formacao.map((x, j) => (j === i ? { ...x, periodo } : x)) })}
                  />
                </div>
                <BotoesItem
                  i={i}
                  total={cv.formacao.length}
                  aoMover={(p) => mudar({ formacao: mover(cv.formacao, i, p) })}
                  aoRemover={() => mudar({ formacao: cv.formacao.filter((_, j) => j !== i) })}
                />
              </div>
            ))}
          </Secao>

          <Secao titulo="Certificações e idiomas">
            <ListaTextos rotulo="Certificação" itens={cv.certificacoes ?? []} aoMudar={(certificacoes) => mudar({ certificacoes })} />
            <ListaTextos rotulo="Idioma" itens={cv.idiomas ?? []} aoMudar={(idiomas) => mudar({ idiomas })} />
          </Secao>
        </div>

        <div className="lg:sticky lg:top-4 lg:self-start">
          {previa ? (
            <iframe title="Pré-visualização do currículo" src={previa} className="h-[80vh] w-full rounded-md border-[3px] bg-white" style={{ borderColor: "var(--borda)", boxShadow: "8px 8px 0 var(--borda)" }} />
          ) : (
            <div className="painel suave flex h-[80vh] items-center justify-center text-sm">Gerando a pré-visualização…</div>
          )}
        </div>
      </div>
    </section>
  );
}
