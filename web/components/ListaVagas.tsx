"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { mudarStatus } from "@/app/acoes";
import { AvatarVaga } from "@/components/Floresta";
import FilterPill from "@/components/FilterPill";
import HelpTip from "@/components/HelpTip";
import Etiqueta from "@/components/Etiqueta";
import MatchChips from "@/components/MatchChips";
import Notice from "@/components/Notice";
import OptionPicker, { type Option } from "@/components/OptionPicker";
import PageHeader from "@/components/PageHeader";
import { TYPING_MS, useJobList } from "@/components/useJobList";
import { API_DOWN } from "@/lib/messages";
import { type FacetKey, type JobCard, type JobList, STATUS, type Status } from "@/lib/tipos";
import { activeCount, dataBr, FACETS, type JobFilters, listQuery, NO_FILTERS, publishedLabel, type Sort, SORTS } from "@/lib/vagas";

const MAX_SEARCH = 200; // the API reads no more than this
const NOTES: Partial<Record<FacetKey, string>> = {
  stack: "Lidas dos requisitos de cada vaga. A vaga precisa pedir todas as marcadas.",
  benefit: "A vaga precisa ter todos os marcados.",
};
const PICKERS: FacetKey[] = [...FACETS.map((x) => x.key), "published"];
const titulo = (k: FacetKey) => (k === "published" ? "Publicada" : FACETS.find((x) => x.key === k)!.label);
const plural = (n: number) => `${n} ${n === 1 ? "vaga" : "vagas"}`;

/** The jobs screen: what is marked here goes to the API, which answers the jobs, the counts and the options. */
export default function ListaVagas({
  initial,
  contexto,
  acao,
  buscaInicial = "",
}: {
  /** the first page of the list, for `buscaInicial` and no filter */
  initial: JobList;
  /** the header's line of context and main action */
  contexto?: React.ReactNode;
  acao?: React.ReactNode;
  buscaInicial?: string;
}) {
  const [f, setFilters] = useState<JobFilters>({ ...NO_FILTERS, text: buscaInicial });
  const [ordem, setOrdem] = useState<Sort>("recent");
  const [limit, setLimit] = useState(0);
  const [aberto, setAberto] = useState<FacetKey | "ordem" | null>(null);
  const [todos, setTodos] = useState(false);
  const painelTodos = useRef<HTMLElement>(null);
  const [statusError, setStatusError] = useState("");
  const [typing, setTyping] = useState(false);
  const { list, busy, error, refresh, showStatus } = useJobList(
    initial,
    listQuery({ ...NO_FILTERS, text: buscaInicial }),
    listQuery(f, ordem, limit),
    typing,
  );
  // another choice starts again from the first page
  const setF = (next: JobFilters, isTyping = false) => {
    setFilters(next);
    setLimit(0);
    setTyping(isTyping);
  };
  // the search stays in the address (to share it, or to come back to it), without asking the server for the page
  useEffect(() => {
    const t = setTimeout(() => {
      const url = new URL(window.location.href);
      if ((url.searchParams.get("q") ?? "") === f.text) return;
      if (f.text) url.searchParams.set("q", f.text);
      else url.searchParams.delete("q");
      window.history.replaceState(null, "", url);
    }, TYPING_MS);
    return () => clearTimeout(t);
  }, [f.text]);

  // the order, the wanted benefits and the picked companies stay in this browser
  useEffect(() => {
    try {
      const savedOrder = localStorage.getItem("ordem-vagas");
      if (savedOrder && savedOrder in SORTS) setOrdem(savedOrder as Sort);
      const salvo = JSON.parse(localStorage.getItem("beneficios-quero") ?? "[]");
      if (Array.isArray(salvo) && salvo.length) setFilters((x) => ({ ...x, benefit: salvo }));
      const emp = JSON.parse(localStorage.getItem("empresas-filtro") ?? "null");
      if (emp && Array.isArray(emp.lista) && emp.lista.length)
        setFilters((x) => ({ ...x, company: emp.lista, company_mode: emp.modo === "sem" ? "hide" : "only" }));
    } catch {
      /* sem localStorage: segue sem preferência */
    }
  }, []);
  useEffect(() => {
    try {
      localStorage.setItem("beneficios-quero", JSON.stringify(f.benefit));
      localStorage.setItem("empresas-filtro", JSON.stringify({ lista: f.company, modo: f.company_mode === "hide" ? "sem" : "so" }));
    } catch {
      /* ignora */
    }
  }, [f.benefit, f.company, f.company_mode]);
  function ordenar(o: Sort) {
    setOrdem(o);
    setLimit(0);
    setTyping(false);
    try {
      localStorage.setItem("ordem-vagas", o);
    } catch {
      /* ignore */
    }
  }
  // "Todos os filtros" opens in the page, under the bar: bring it into view
  useEffect(() => {
    if (todos) painelTodos.current?.scrollIntoView?.({ block: "nearest" });
  }, [todos]);

  const { jobs, total, page_size: pageSize, status_counts: porStatus } = list;
  const ativos = activeCount(f);
  const opcoes = (k: FacetKey): Option[] =>
    k === "published" ? list.options[k].map((o) => ({ ...o, label: publishedLabel(o.value) })) : list.options[k];
  const valores = (k: FacetKey): string[] => (k === "published" ? [f.published] : f[k]);
  const alternar = (k: FacetKey, value: string) => {
    if (k === "published") return setF({ ...f, published: value });
    setF({ ...f, [k]: f[k].includes(value) ? f[k].filter((x) => x !== value) : [...f[k], value] });
  };
  const limpar = (k: FacetKey) => setF({ ...f, [k]: k === "published" ? "0" : [] });
  const limparTudo = () => setF({ ...NO_FILTERS });
  const marcadas = (k: FacetKey) => (k === "published" ? (f.published !== "0" ? 1 : 0) : f[k].length);

  const picker = (k: FacetKey, fechar: () => void, inPanel = false) => (
    <OptionPicker
      title={titulo(k)}
      heading={inPanel ? "h3" : "h2"}
      options={opcoes(k)}
      selected={valores(k)}
      single={k === "published"}
      onToggle={(v) => alternar(k, v)}
      onClear={() => limpar(k)}
      onDone={fechar}
      onClose={inPanel ? undefined : fechar}
      resultCount={total}
      note={NOTES[k]}
      extra={
        k === "company" ? (
          <div className="flex flex-wrap gap-2" role="radiogroup" aria-label="O que fazer com as marcadas">
            {(["only", "hide"] as const).map((m) => (
              <button key={m} type="button" role="radio" aria-checked={f.company_mode === m} className={`pilula ${f.company_mode === m ? "pilula-ativa" : ""}`} onClick={() => setF({ ...f, company_mode: m })}>
                {m === "only" ? "Só as marcadas" : "Esconder as marcadas"}
              </button>
            ))}
          </div>
        ) : undefined
      }
    />
  );

  // the removable chips under the bar: one per marked option
  const optionLabel = (k: FacetKey, v: string) => opcoes(k).find((o) => o.value === v)?.label ?? v;
  const chips: { text: string; remove: () => void }[] = [
    ...(f.text ? [{ text: `Busca: ${f.text}`, remove: () => setF({ ...f, text: "" }) }] : []),
    ...(f.status !== "active" ? [{ text: `Status: ${f.status}`, remove: () => setF({ ...f, status: "active" }) }] : []),
    ...FACETS.flatMap((x) =>
      f[x.key].map((v) => ({
        text: `${x.label}: ${x.key === "company" && f.company_mode === "hide" ? "sem " : ""}${optionLabel(x.key, v)}`,
        remove: () => alternar(x.key, v),
      })),
    ),
    ...(f.published !== "0" ? [{ text: `Publicada: ${publishedLabel(f.published)}`, remove: () => limpar("published") }] : []),
  ];

  async function trocarStatus(id: number, status: Status) {
    showStatus(id, status);
    const { erro = "" } = await mudarStatus(id, status).catch(() => ({ erro: API_DOWN }));
    setStatusError(erro);
    refresh(); // the job may leave the list; after an error, its real status comes back
  }

  return (
    <div>
      <PageHeader title="Vagas" context={contexto} action={acao}>
        <div className="flex flex-wrap gap-2.5" role="group" aria-label="Resumo por status">
          {STATUS.map((st) => (
            <button
              key={st}
              type="button"
              onClick={() => setF({ ...f, status: f.status === st ? "active" : st })}
              aria-pressed={f.status === st}
              className={`painel-leve flex min-w-0 flex-[1_1_7rem] flex-col items-start px-3 py-2 text-left ${f.status === st ? "pilula-ativa" : ""}`}
            >
              <span className="text-xl font-extrabold leading-none" style={{ fontFamily: "var(--fonte-titulo)" }}>
                {porStatus[st] ?? 0}
              </span>
              <span className="suave whitespace-nowrap text-xs">{st}</span>
            </button>
          ))}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <label className="campo-busca min-w-0 flex-[1_1_18rem]">
            <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true">
              <circle cx="11" cy="11" r="7" fill="none" stroke="currentColor" strokeWidth="2.6" />
              <path d="M16.5 16.5L21 21" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" />
            </svg>
            <input
              aria-label="Buscar"
              type="search"
              placeholder="Buscar por título, empresa ou tecnologia"
              maxLength={MAX_SEARCH}
              value={f.text}
              onChange={(e) => setF({ ...f, text: e.target.value }, true)}
            />
          </label>
          <HelpTip label="Como buscar">
            <span className="block">Escreva como falaria: <code>python remoto sem estágio no itaú</code>. Nível, modalidade e contrato valem como filtro; “sem” tira da lista; “ou” aceita qualquer uma das duas.</span>
            <span className="mt-1 block">Ou com operadores: <code>python OR go</code>, <code>-estágio</code>, <code>&quot;engenheiro de dados&quot;</code>, <code>empresa:itaú</code>, <code>titulo:sênior</code>, <code>local:remoto</code>.</span>
            <span className="suave mt-1 block">Procura em todas as vagas do perfil, no banco. Status: “Não aderente” são as vagas que o robô descartou (cada uma diz por quê); “Arquivada” são as “Nova” com mais de 21 dias sem você mexer.</span>
          </HelpTip>
        </div>
      </PageHeader>

      <div className="barra-filtros" role="region" aria-label="Filtros">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex min-w-0 flex-1 flex-wrap items-center gap-2">
            <button type="button" className="pilula pilula-principal" aria-expanded={todos} aria-controls="todos-filtros" onClick={() => setTodos((x) => !x)}>
              <svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true">
                <path d="M3 6h18M6 12h12M10 18h4" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" />
              </svg>
              Todos os filtros · {ativos}
            </button>
            {PICKERS.map((k) => (
              <FilterPill key={k} label={titulo(k)} count={marcadas(k)} open={aberto === k} onOpenChange={(o) => setAberto(o ? k : null)} className="max-md:hidden">
                {picker(k, () => setAberto(null))}
              </FilterPill>
            ))}
          </div>
          <FilterPill label="Ordenar" open={aberto === "ordem"} onOpenChange={(o) => setAberto(o ? "ordem" : null)}>
            <OptionPicker
              title="Ordenar por"
              single
              options={Object.entries(SORTS).map(([value, label]) => ({ value, label }))}
              selected={[ordem]}
              onToggle={(v) => ordenar(v as Sort)}
              onClear={() => ordenar("recent")}
              onDone={() => setAberto(null)}
              onClose={() => setAberto(null)}
              resultCount={total}
            />
          </FilterPill>
        </div>
        {chips.length > 0 && (
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="text-[13px] font-semibold">{plural(total)} com:</span>
            {chips.map((c) => (
              <button key={c.text} type="button" className="chip-filtro" aria-label={`Tirar ${c.text}`} onClick={c.remove}>
                {c.text} ✕
              </button>
            ))}
            <button type="button" className="botao-perigo-texto text-[13px]" onClick={limparTudo}>
              Limpar tudo
            </button>
          </div>
        )}
      </div>

      {todos && (
        // the panel fits the screen: the filters scroll inside it (the one exception to "one scroll only",
        // docs/ui-rules.md rule 1), the title and the buttons stay in view
        <section
          ref={painelTodos}
          id="todos-filtros"
          aria-label="Todos os filtros"
          className="painel mt-4 flex max-h-[calc(100dvh-2rem)] flex-col gap-4 p-4"
        >
          <div className="flex items-center justify-between gap-2">
            <h2 className="m-0 text-[22px]">Todos os filtros</h2>
            <button type="button" className="botao-icone" aria-label="Fechar todos os filtros" onClick={() => setTodos(false)}>
              ✕
            </button>
          </div>
          <div
            className="grade min-h-0 flex-1 overflow-y-auto overscroll-contain pr-1"
            data-own-scroll
            style={{ "--min": "17rem" } as React.CSSProperties}
          >
            {PICKERS.map((k) => (
              <div key={k} className="cartao-filtro">
                {picker(k, () => setTodos(false), true)}
              </div>
            ))}
          </div>
          <div className="option-picker-foot">
            <button type="button" className="botao-perigo-texto" onClick={limparTudo}>
              Limpar tudo
            </button>
            <button type="button" className="botao botao-primario" onClick={() => setTodos(false)}>
              Ver {plural(total)}
            </button>
          </div>
        </section>
      )}

      {statusError && (
        <div className="mt-4">
          <Notice tone="error">{statusError}</Notice>
        </div>
      )}
      {error && (
        <div className="mt-4 flex flex-wrap items-center gap-2">
          <Notice tone="error">{error}</Notice>
          <button type="button" className="botao" onClick={refresh}>
            Tentar de novo
          </button>
        </div>
      )}
      <p className="suave mb-0 mt-4 text-sm">{plural(total)}</p>
      {total === 0 && !busy && (
        <div className="painel mt-3 flex flex-col items-start gap-3 p-5">
          <h2 className="m-0 text-lg">Nenhuma vaga com todos esses filtros</h2>
          {ativos > 0 && (
            <button type="button" className="botao botao-amarelo" onClick={limparTudo}>
              Limpar tudo
            </button>
          )}
        </div>
      )}
      <ul
        className={`grade mt-3 list-none p-0 transition-opacity ${busy ? "opacity-60" : ""}`}
        aria-busy={busy}
        // while a filter is open, fewer results must not shorten the page: that pulls the view up
        style={{ "--min": "420px", "--gap": "0.85rem", minHeight: todos || aberto ? "100dvh" : undefined } as React.CSSProperties}
      >
        {jobs.map((v, i) => {
          const fora = v.status === "Não aderente";
          // cartões surgem em sequência (até 12 de atraso, para listas longas não demorarem)
          const entrada = { animationDelay: `${Math.min(i, 12) * 45}ms` };
          return (
            <li
              key={v.id}
              className={fora ? "surge flex min-w-0 items-start gap-3.5 rounded-[14px] border-[2.5px] border-dashed p-3.5" : "surge painel cartao-vaga flex min-w-0 items-start gap-3.5 p-3.5"}
              style={fora ? { ...entrada, borderColor: "#7a8a7c", background: "#efeddf" } : entrada}
            >
              <AvatarVaga id={v.id} apagado={fora} />
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <Link href={`/vagas/${v.id}`} className="min-w-0 flex-[1_1_12rem] break-words text-[17px] font-semibold leading-snug hover:underline" style={fora ? { color: "#5a6b5c" } : undefined}>
                    {v.titulo}
                  </Link>
                  <select
                    className="campo w-auto shrink-0 py-1 text-sm"
                    value={v.status}
                    onChange={(e) => trocarStatus(v.id, e.target.value as Status)}
                    aria-label={`Status de ${v.titulo}`}
                  >
                    {STATUS.map((s) => (
                      <option key={s}>{s}</option>
                    ))}
                  </select>
                </div>
                <div className="suave break-words text-sm">
                  {[v.empresa, v.work_mode, v.localizacao, dataBr(v.coletada_em), v.origem].filter(Boolean).join(" · ")}
                </div>
                {fora ? (
                  <div className="mt-2 flex flex-wrap items-center gap-2">
                    <MatchChips vaga={v} />
                    <button type="button" className="botao px-2.5 py-1 text-xs" onClick={() => trocarStatus(v.id, "Nova")}>
                      Trazer de volta
                    </button>
                  </div>
                ) : (
                  <>
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      <MatchChips vaga={v} />
                      <Etiqueta rotulo="Frente" valor={v.track} cor="verde" />
                      {v.senioridade && <Etiqueta rotulo="Nível" valor={v.senioridade} />}
                      {v.salario && v.salario !== "Não informado" && <Etiqueta rotulo="Salário" valor={v.salario} />}
                      {v.contrato && v.contrato !== "Não informado" && <Etiqueta rotulo="Contrato" valor={v.contrato} />}
                      <EtiquetaBeneficios v={v} />
                    </div>
                    <div className="mt-3 flex flex-wrap gap-2">
                      <Link href={`/vagas/${v.id}`} className="botao botao-primario px-2.5 py-1 text-xs">
                        Currículo e candidatura →
                      </Link>
                      <a href={v.url} target="_blank" rel="noreferrer" className="botao px-2.5 py-1 text-xs">
                        Site da vaga ↗
                      </a>
                    </div>
                  </>
                )}
              </div>
            </li>
          );
        })}
      </ul>
      {total > jobs.length && (
        <button type="button" className="botao mx-auto mt-4 flex" disabled={busy} onClick={() => setLimit(jobs.length + pageSize)}>
          Mostrar mais {Math.min(pageSize, total - jobs.length)} de {total - jobs.length} restantes
        </button>
      )}
    </div>
  );
}

/** Benefícios encontrados na vaga: os 3 primeiros e "+N". */
function EtiquetaBeneficios({ v }: { v: JobCard }) {
  const nomes = v.benefit_labels;
  if (!nomes.length) return null;
  return (
    <span className="etiqueta etiqueta-flor" title={nomes.join(", ")}>
      <span className="suave text-[11px] font-semibold uppercase tracking-wide">Benefícios:</span>{" "}
      {nomes.slice(0, 3).join(", ")}
      {nomes.length > 3 ? ` +${nomes.length - 3}` : ""}
    </span>
  );
}
