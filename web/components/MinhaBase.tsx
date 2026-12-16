"use client";

import Link from "next/link";
import { useActionState, useEffect, useRef, useState } from "react";
import { apagarEntrada, lerArquivo, organizarBase, type RetornoBase } from "@/app/acoes";
import ConfirmButton from "@/components/ConfirmButton";
import HelpTip from "@/components/HelpTip";
import Notice from "@/components/Notice";
import { marcaResposta, type Pergunta, type Relatorio } from "@/lib/organizar";
import { ehHistoria, linhaXYZ, type PerfilEstruturado } from "@/lib/perfil";

type Entrada = { id: number; texto: string; relatorio: Partial<Relatorio>; criado_em: string };

/** "1 história", "2 histórias". */
const n = (q: number, um: string, varios: string) => `${q} ${q === 1 ? um : varios}`;

const CAMPO: Record<Pergunta["campo"], string> = {
  metrica: "número",
  contexto: "contexto",
  tecnologias: "tecnologias",
  resultado: "resultado",
  periodo: "período",
  cargo: "cargo",
};

/**
 * "Minha base": one box for any raw text about your work. The rules in lib/organizar.ts turn it into stories,
 * experiences and skills of the profile right away (no AI, no robot), and ask about what is missing.
 */
export default function MinhaBase({
  perfilId,
  nome,
  base,
  perguntas,
  entradas,
}: {
  perfilId: string;
  nome: string;
  base: PerfilEstruturado;
  perguntas: Pergunta[];
  entradas: Entrada[];
}) {
  const [estado, enviar, enviando] = useActionState<RetornoBase, FormData>(organizarBase, {});
  const [respondendo, setRespondendo] = useState<Pergunta | null>(null);
  const [destino, setDestino] = useState("");
  const caixa = useRef<HTMLTextAreaElement>(null);
  const form = useRef<HTMLFormElement>(null);
  const [lendo, setLendo] = useState(false);
  const [avisoArquivo, setAvisoArquivo] = useState<{ ok: boolean; texto: string } | null>(null);

  // a resume file becomes text in the box, to review and edit before organizing
  async function escolherArquivo(arquivo: File | undefined) {
    if (!arquivo) return;
    setLendo(true);
    setAvisoArquivo(null);
    const fd = new FormData();
    fd.set("arquivo", arquivo);
    const r = await lerArquivo(fd);
    setLendo(false);
    if (r.erro || !r.texto) return setAvisoArquivo({ ok: false, texto: r.erro ?? "Não consegui ler o arquivo." });
    setRespondendo(null);
    if (caixa.current) caixa.current.value = r.texto;
    setAvisoArquivo({ ok: true, texto: `Texto de “${arquivo.name}” na caixa abaixo. Revise se quiser e clique em Organizar.` });
    caixa.current?.focus();
  }

  // after a successful send: clear the box and the question being answered
  useEffect(() => {
    if (estado.em && !estado.erro) {
      form.current?.reset();
      setRespondendo(null);
      setAvisoArquivo(null);
    }
  }, [estado.em, estado.erro]);

  // after a failed send: React has already cleared the form, so the typed text goes back into the box
  useEffect(() => {
    if (estado.erro && estado.texto && caixa.current) caixa.current.value = estado.texto;
  }, [estado]);

  const historias = base.experiencias.flatMap((e) => e.conquistas.filter(ehHistoria));
  const semNumero = historias.filter((h) => !/\d/.test(`${h.resultado} ${h.metrica} ${h.acao}`)).length;
  const abertas = estado.relatorio?.perguntas ?? perguntas;

  function responder(q: Pergunta) {
    setRespondendo(q);
    caixa.current?.focus();
    caixa.current?.scrollIntoView({ block: "center", behavior: "smooth" });
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="suave m-0 text-sm">
            <Link href={`/perfis/${perfilId}`} className="underline">
              {nome}
            </Link>{" "}
            › Minha base
          </p>
          <h1 className="titulo-pagina flex items-center gap-2">
            Minha base
            <HelpTip label="Minha base">
              Cole aqui qualquer coisa sobre o seu trabalho: currículo antigo, anotações, um post, um áudio transcrito. As
              regras separam experiências, histórias (situação, o que você fez, o resultado e o número, as tecnologias) e
              skills, e somam ao seu perfil sem apagar nada. Sem IA: o mesmo texto sempre dá o mesmo resultado. O currículo de
              cada vaga escolhe dessas histórias as que combinam com ela.
            </HelpTip>
          </h1>
        </div>
        <Link href={`/perfis/${perfilId}#meu-perfil`} className="botao">
          Revisar e editar no Meu Perfil →
        </Link>
      </div>

      <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4" aria-label="Resumo da base">
        {[
          [base.experiencias.length, "experiências"],
          [historias.length, "histórias"],
          [semNumero, "histórias sem número"],
          [base.skills.reduce((n, g) => n + g.itens.split(",").filter((x) => x.trim()).length, 0), "skills"],
        ].map(([n, rotulo]) => (
          <div key={String(rotulo)} className="painel-leve px-3 py-2">
            <span className="block text-xl font-extrabold leading-none" style={{ fontFamily: "var(--fonte-titulo)" }}>
              {n}
            </span>
            <span className="suave text-xs">{rotulo}</span>
          </div>
        ))}
      </div>

      <form ref={form} action={enviar} className="painel space-y-3 p-4">
        <input type="hidden" name="perfil_id" value={perfilId} />
        <input type="hidden" name="resposta" value={respondendo ? marcaResposta(respondendo) : ""} />
        {respondendo ? (
          <div className="flex flex-wrap items-start justify-between gap-2 rounded-lg p-2.5 text-sm" style={{ background: "var(--musgo-claro)" }}>
            <span>
              <b>Respondendo:</b> {respondendo.texto}
            </span>
            <button type="button" className="underline" onClick={() => setRespondendo(null)}>
              Cancelar
            </button>
          </div>
        ) : (
          <label className="block text-sm">
            <span className="suave">Isto é sobre</span>
            <select name="destino" className="campo mt-0.5" value={destino} onChange={(e) => setDestino(e.target.value)}>
              <option value="">O texto diz (cabeçalho como “Empresa — Cargo” ou o nome da empresa)</option>
              {base.experiencias.map((e, i) => (
                <option key={i} value={`exp:${i}`}>
                  {[e.empresa, e.cargo].filter(Boolean).join(" — ") || `Experiência ${i + 1}`}
                </option>
              ))}
              <option value="nova">Uma experiência nova…</option>
            </select>
          </label>
        )}
        {!respondendo && destino === "nova" && (
          <div className="grid gap-2 sm:grid-cols-3">
            <input name="nova_empresa" className="campo" placeholder="Empresa" aria-label="Empresa da experiência nova" />
            <input name="nova_cargo" className="campo" placeholder="Cargo" aria-label="Cargo da experiência nova" />
            <input name="nova_periodo" className="campo" placeholder="Período (ex.: 2023 – atual)" aria-label="Período da experiência nova" />
          </div>
        )}
        {!respondendo && (
          <div className="flex flex-wrap items-center gap-2 text-sm">
            <label className="botao cursor-pointer">
              {lendo ? "Lendo o arquivo…" : "Enviar currículo ou documento"}
              <input
                type="file"
                className="sr-only"
                accept=".docx,.pdf,.txt,.md"
                disabled={lendo}
                onChange={(e) => {
                  void escolherArquivo(e.target.files?.[0]);
                  e.target.value = "";
                }}
              />
            </label>
            <span className="suave text-xs">.docx, .pdf, .txt ou .md. Um currículo inteiro vai para as partes certas: contatos, resumo, experiências, formação, idiomas…</span>
          </div>
        )}
        {avisoArquivo && <Notice tone={avisoArquivo.ok ? "success" : "error"}>{avisoArquivo.texto}</Notice>}
        <label className="block text-sm">
          <span className="suave">{respondendo ? "Sua resposta" : "Texto bruto"}</span>
          <textarea
            ref={caixa}
            name="texto"
            className="campo mt-0.5 min-h-40"
            placeholder={
              respondendo
                ? "Escreva do seu jeito."
                : "Ex.: Unimed Caruaru — Engenheiro de Software (mai/2026 – atual)\nA autorização de guias ficou parada meses.\nLevantei 46.654 atendimentos represados com SQL distribuído no Oracle."
            }
          />
        </label>
        <div className="flex flex-wrap items-center gap-3">
          <button className="botao botao-primario" disabled={enviando}>
            {enviando ? "Organizando…" : respondendo ? "Responder" : "Organizar na minha base"}
          </button>
          <span className="suave text-xs">Uma história por frase ou por linha ajuda. Números contam muito no currículo.</span>
        </div>
        {estado.erro && <Notice tone="error">{estado.erro}</Notice>}
      </form>

      {estado.relatorio && <RelatorioVista r={estado.relatorio} />}

      {abertas.length > 0 && (
        <section className="painel space-y-2 p-4" aria-label="Perguntas">
          <h2 className="m-0 text-lg font-semibold">Perguntas sobre o que falta</h2>
          <p className="suave m-0 text-sm">Clique numa pergunta e responda no campo acima: a resposta completa aquela história.</p>
          <ul className="m-0 list-none space-y-1.5 p-0">
            {abertas.map((q, i) => (
              <li key={i}>
                <button type="button" className="painel-leve w-full px-3 py-2 text-left text-sm hover:underline" onClick={() => responder(q)}>
                  <span className="etiqueta etiqueta-verde mr-2">{CAMPO[q.campo]}</span>
                  {q.texto}
                  <span className="suave block text-xs">{q.experiencia}</span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}

      {entradas.length > 0 && (
        <section className="space-y-2" aria-label="Textos enviados">
          <h2 className="m-0 text-lg font-semibold">Textos enviados</h2>
          <ul className="m-0 list-none space-y-2 p-0">
            {entradas.map((e) => (
              <li key={e.id} className="painel-leve flex flex-wrap items-start gap-3 p-3 text-sm">
                <div className="min-w-0 flex-1">
                  <div className="suave text-xs">
                    {new Date(e.criado_em).toLocaleString("pt-BR")} · {n(e.relatorio.historias?.length ?? 0, "história", "histórias")},{" "}
                    {n(e.relatorio.completadas?.length ?? 0, "completada", "completadas")}, {n(e.relatorio.skillsNovas?.length ?? 0, "skill", "skills")}
                  </div>
                  <p className="m-0 line-clamp-3 whitespace-pre-line break-words">{e.texto.replace(/^\[#\S+\s+\w+\]\s*/, "↳ ")}</p>
                </div>
                <ConfirmButton
                  className="botao botao-perigo text-xs"
                  label="Apagar texto"
                  danger
                  title="Apagar este texto?"
                  message="Só o texto guardado some. O que ele já adicionou ao perfil continua lá (edite no Meu Perfil)."
                  confirmLabel="Apagar"
                  onConfirm={() => apagarEntrada(perfilId, e.id)}
                />
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}

function RelatorioVista({ r }: { r: Relatorio }) {
  const nada = !r.historias.length && !r.completadas.length && !r.experienciasNovas.length && !r.skillsNovas.length && !r.preenchidos?.length;
  return (
    <section className="painel space-y-3 p-4" aria-label="O que foi organizado" aria-live="polite">
      <h2 className="m-0 text-lg font-semibold">{nada ? "Nada novo neste texto" : "Adicionado à sua base"}</h2>
      {(r.preenchidos?.length ?? 0) > 0 && <p className="m-0 text-sm">Preenchido: {r.preenchidos!.join("; ")}</p>}
      {r.historias.length > 0 && (
        <div>
          <p className="m-0 text-sm font-semibold">{n(r.historias.length, "história nova", "histórias novas")}</p>
          <ul className="m-0 mt-1 space-y-1 pl-5 text-sm">
            {r.historias.map(({ experiencia, historia }) => (
              <li key={historia.id}>
                {linhaXYZ(historia)} <span className="suave text-xs">· {experiencia}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
      {r.completadas.length > 0 && (
        <div>
          <p className="m-0 text-sm font-semibold">Histórias completadas</p>
          <ul className="m-0 mt-1 space-y-1 pl-5 text-sm">
            {r.completadas.map(({ historia, campo }, i) => (
              <li key={i}>
                <span className="etiqueta etiqueta-verde mr-1.5">{CAMPO[campo]}</span>
                {linhaXYZ(historia)}
              </li>
            ))}
          </ul>
        </div>
      )}
      {r.experienciasNovas.length > 0 && <p className="m-0 text-sm">Experiências novas: {r.experienciasNovas.join("; ")}</p>}
      {r.skillsNovas.length > 0 && <p className="m-0 text-sm">Skills novas: {r.skillsNovas.join(", ")}</p>}
      {r.repetidas > 0 && <p className="suave m-0 text-sm">{r.repetidas === 1 ? "1 já estava na base e foi pulada." : `${r.repetidas} já estavam na base e foram puladas.`}</p>}
      {r.naoEntendidas.length > 0 && (
        <details className="text-sm">
          <summary className="cursor-pointer">{n(r.naoEntendidas.length, "trecho não virou história", "trechos não viraram história")} (fica guardado no texto enviado)</summary>
          <ul className="m-0 mt-1 pl-5">
            {r.naoEntendidas.map((t, i) => (
              <li key={i} className="suave">
                {t}
              </li>
            ))}
          </ul>
        </details>
      )}
    </section>
  );
}
