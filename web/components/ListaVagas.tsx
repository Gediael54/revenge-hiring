"use client";

import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useEffect, useMemo, useRef, useState, useTransition } from "react";
import { mudarStatus } from "@/app/acoes";
import { AvatarVaga } from "@/components/Floresta";
import FilterPill from "@/components/FilterPill";
import HelpTip from "@/components/HelpTip";
import Etiqueta from "@/components/Etiqueta";
import MatchChips from "@/components/MatchChips";
import OptionPicker, { type Option } from "@/components/OptionPicker";
import PageHeader from "@/components/PageHeader";
import { beneficiosDaVaga, rotulo, TIPOS, type TipoBeneficio } from "@/lib/beneficios";
import { CONTRACTS, SALARY_BANDS, WORK_MODES, workMode } from "@/lib/jobFields";
import { STATUS, type Status, type Vaga } from "@/lib/tipos";
import {
  activeCount,
  contagem,
  contarPorStatus,
  dataBr,
  empresaDe,
  facetCounts,
  FACETS,
  FILTROS_PADRAO,
  filtrarVagas,
  NIVEIS,
  optionKey,
  ORDENS,
  plataforma,
  PUBLISHED,
  sortJobs,
  stackDaVaga,
  type FacetKey,
  type Filtros,
  type Ordem,
} from "@/lib/vagas";

const POR_PAGINA = 50;
type PickerKey = FacetKey | "publicada";
const NOTES: Partial<Record<FacetKey, string>> = {
  stack: "Lidas dos requisitos de cada vaga. A vaga precisa pedir todas as marcadas.",
  quero: "A vaga precisa ter todos os marcados.",
};
const plural = (n: number) => `${n} ${n === 1 ? "vaga" : "vagas"}`;

export default function ListaVagas({
  vagas: iniciais,
  contexto,
  acao,
  buscaInicial = "",
  tracks = [],
}: {
  vagas: Vaga[];
  /** track labels in rule order (lib/tracks.ts): the options of the track filter */
  tracks?: string[];
  /** the header's line of context and main action */
  contexto?: React.ReactNode;
  acao?: React.ReactNode;
  buscaInicial?: string;
}) {
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const [mostrar, setMostrar] = useState(POR_PAGINA);
  const [vagas, setVagas] = useState(iniciais);
  const [f, setF] = useState<Filtros>({ ...FILTROS_PADRAO, texto: buscaInicial });
  const [ordem, setOrdem] = useState<Ordem>("recentes");
  const [aberto, setAberto] = useState<PickerKey | "ordem" | null>(null);
  const [todos, setTodos] = useState(false);
  const painelTodos = useRef<HTMLElement>(null);
  // a new search comes back from the server with a new list
  useEffect(() => setVagas(iniciais), [iniciais]);
  // the search runs in the database (all jobs of the profile), 400 ms after the last key
  useEffect(() => {
    const t = setTimeout(() => {
      if ((params.get("q") ?? "") === f.texto) return;
      const next = new URLSearchParams(params.toString());
      if (f.texto) next.set("q", f.texto);
      else next.delete("q");
      router.replace(`${pathname}?${next.toString()}`, { scroll: false });
    }, 400);
    return () => clearTimeout(t);
  }, [f.texto, params, pathname, router]);

  // the order, the wanted benefits and the picked companies stay in this browser
  useEffect(() => {
    try {
      const savedOrder = localStorage.getItem("ordem-vagas");
      if (savedOrder && savedOrder in ORDENS) setOrdem(savedOrder as Ordem);
      const salvo = JSON.parse(localStorage.getItem("beneficios-quero") ?? "[]");
      if (Array.isArray(salvo) && salvo.length) setF((x) => ({ ...x, quero: salvo }));
      const emp = JSON.parse(localStorage.getItem("empresas-filtro") ?? "null");
      if (emp && Array.isArray(emp.lista) && emp.lista.length)
        setF((x) => ({ ...x, empresas: emp.lista, empresasModo: emp.modo === "sem" ? "sem" : "so" }));
    } catch {
      /* sem localStorage: segue sem preferência */
    }
  }, []);
  useEffect(() => {
    try {
      localStorage.setItem("beneficios-quero", JSON.stringify(f.quero));
      localStorage.setItem("empresas-filtro", JSON.stringify({ lista: f.empresas, modo: f.empresasModo }));
    } catch {
      /* ignora */
    }
  }, [f.quero, f.empresas, f.empresasModo]);
  function ordenar(o: Ordem) {
    setOrdem(o);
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

  const [, iniciar] = useTransition();
  const visiveis = useMemo(() => sortJobs(filtrarVagas(vagas, f), ordem), [vagas, f, ordem]);
  const porStatus = useMemo(() => contarPorStatus(vagas), [vagas]);
  const ativos = activeCount(f);

  // every option of each filter, from the whole list (counts come from facetCounts, with the other filters on)
  const opcoes = useMemo((): Record<PickerKey, Option[]> => {
    const fromData = (values: (v: Vaga) => string[]) => contagem(vagas, values).map((x) => ({ value: x.valor, label: x.valor }));
    const fixed = (xs: readonly string[]) => xs.map((x) => ({ value: x, label: x }));
    const seen = new Set(contagem(vagas, (v) => [v.track || "Não informada"]).map((x) => x.valor));
    return {
      frente: fixed([...tracks, "Não informada"].filter((t) => seen.has(t))),
      stack: fromData(stackDaVaga),
      nivel: fixed([...NIVEIS, "Não informado"]),
      modalidade: fixed(WORK_MODES),
      salario: fixed(SALARY_BANDS),
      contrato: fixed(CONTRACTS),
      quero: TIPOS.map((t) => ({ value: t.id, label: t.rotulo })),
      empresas: fromData((v) => [empresaDe(v)]),
      plataforma: fromData((v) => [plataforma(v)]),
      publicada: PUBLISHED.map((p) => ({ value: p.value, label: p.label })),
    };
  }, [vagas, tracks]);
  // counts only for the lists on screen, each once per change of the filters
  const contar = useMemo(() => {
    const cache = new Map<PickerKey, Map<string, number>>();
    return (k: PickerKey) => {
      if (!cache.has(k)) cache.set(k, facetCounts(vagas, f, k));
      return cache.get(k)!;
    };
  }, [vagas, f]);
  const comContagem = (k: PickerKey): Option[] => {
    const n = contar(k);
    return opcoes[k].map((o) => ({ ...o, count: n.get(k === "publicada" ? o.value : optionKey(o.value)) ?? 0 }));
  };

  const valores = (k: PickerKey): string[] => (k === "publicada" ? [f.publicada] : (f[k] as string[]));
  const alternar = (k: PickerKey, value: string) => {
    if (k === "publicada") return setF({ ...f, publicada: value });
    const now = f[k] as string[];
    setF({ ...f, [k]: now.includes(value) ? now.filter((x) => x !== value) : [...now, value] });
  };
  const limpar = (k: PickerKey) => setF({ ...f, [k]: k === "publicada" ? "" : [] });
  const limparTudo = () => setF({ ...FILTROS_PADRAO });
  const titulo = (k: PickerKey) => (k === "publicada" ? "Publicada" : FACETS.find((x) => x.key === k)!.label);
  const marcadas = (k: PickerKey) => (k === "publicada" ? (f.publicada ? 1 : 0) : f[k].length);
  const pickers: PickerKey[] = [...FACETS.map((x) => x.key), "publicada"];

  const picker = (k: PickerKey, fechar: () => void, inPanel = false) => (
    <OptionPicker
      title={titulo(k)}
      heading={inPanel ? "h3" : "h2"}
      options={comContagem(k)}
      selected={valores(k)}
      single={k === "publicada"}
      onToggle={(v) => alternar(k, v)}
      onClear={() => limpar(k)}
      onDone={fechar}
      onClose={inPanel ? undefined : fechar}
      resultCount={visiveis.length}
      note={NOTES[k as FacetKey]}
      extra={
        k === "empresas" ? (
          <div className="flex flex-wrap gap-2" role="radiogroup" aria-label="O que fazer com as marcadas">
            {(["so", "sem"] as const).map((m) => (
              <button key={m} type="button" role="radio" aria-checked={f.empresasModo === m} className={`pilula ${f.empresasModo === m ? "pilula-ativa" : ""}`} onClick={() => setF({ ...f, empresasModo: m })}>
                {m === "so" ? "Só as marcadas" : "Esconder as marcadas"}
              </button>
            ))}
          </div>
        ) : undefined
      }
    />
  );

  // the removable chips under the bar: one per marked option
  const optionLabel = (k: PickerKey, v: string) => opcoes[k].find((o) => o.value === v)?.label ?? v;
  const chips: { text: string; remove: () => void }[] = [
    ...(f.texto ? [{ text: `Busca: ${f.texto}`, remove: () => setF({ ...f, texto: "" }) }] : []),
    ...(f.status !== "Ativas" ? [{ text: `Status: ${f.status}`, remove: () => setF({ ...f, status: "Ativas" }) }] : []),
    ...FACETS.flatMap((x) =>
      (f[x.key] as string[]).map((v) => ({
        text: `${x.label}: ${x.key === "empresas" && f.empresasModo === "sem" ? "sem " : ""}${optionLabel(x.key, v)}`,
        remove: () => alternar(x.key, v),
      })),
    ),
    ...(f.publicada ? [{ text: `Publicada: ${optionLabel("publicada", f.publicada)}`, remove: () => limpar("publicada") }] : []),
  ];

  function trocarStatus(id: number, status: Status) {
    setVagas((vs) => vs.map((v) => (v.id === id ? { ...v, status } : v)));
    iniciar(() => void mudarStatus(id, status));
  }

  return (
    <div>
      <PageHeader title="Vagas" context={contexto} action={acao}>
        <div className="flex flex-wrap gap-2.5" role="group" aria-label="Resumo por status">
          {STATUS.map((st) => (
            <button
              key={st}
              type="button"
              onClick={() => setF({ ...f, status: f.status === st ? "Ativas" : st })}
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
              value={f.texto}
              onChange={(e) => setF({ ...f, texto: e.target.value })}
            />
          </label>
          <HelpTip label="Como buscar">
            <span className="block">Ex.: <code>python remoto sem estágio no itaú</code></span>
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
            {pickers.map((k) => (
              <FilterPill key={k} label={titulo(k)} count={marcadas(k)} open={aberto === k} onOpenChange={(o) => setAberto(o ? k : null)} className="max-md:hidden">
                {picker(k, () => setAberto(null))}
              </FilterPill>
            ))}
          </div>
          <FilterPill label="Ordenar" open={aberto === "ordem"} onOpenChange={(o) => setAberto(o ? "ordem" : null)}>
            <OptionPicker
              title="Ordenar por"
              single
              options={Object.entries(ORDENS).map(([value, label]) => ({ value, label }))}
              selected={[ordem]}
              onToggle={(v) => ordenar(v as Ordem)}
              onClear={() => ordenar("recentes")}
              onDone={() => setAberto(null)}
              onClose={() => setAberto(null)}
              resultCount={visiveis.length}
            />
          </FilterPill>
        </div>
        {chips.length > 0 && (
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="text-[13px] font-semibold">{plural(visiveis.length)} com:</span>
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
            {pickers.map((k) => (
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
              Ver {plural(visiveis.length)}
            </button>
          </div>
        </section>
      )}

      <p className="suave mb-0 mt-4 text-sm">{plural(visiveis.length)}</p>
      {visiveis.length === 0 && (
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
        className="grade mt-3 list-none p-0"
        // while a filter is open, fewer results must not shorten the page: that pulls the view up
        style={{ "--min": "420px", "--gap": "0.85rem", minHeight: todos || aberto ? "100dvh" : undefined } as React.CSSProperties}
      >
        {visiveis.slice(0, mostrar).map((v, i) => {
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
                  {[v.empresa, workMode(v.tipo), v.localizacao, dataBr(v.coletada_em), v.origem].filter(Boolean).join(" · ")}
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
                      <Etiqueta rotulo="Frente" valor={v.track ?? ""} cor="verde" />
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
      {visiveis.length > mostrar && (
        <button type="button" className="botao mx-auto mt-4 flex" onClick={() => setMostrar((n) => n + POR_PAGINA)}>
          Mostrar mais {Math.min(POR_PAGINA, visiveis.length - mostrar)} de {visiveis.length - mostrar} restantes
        </button>
      )}
    </div>
  );
}

/** Benefícios encontrados na vaga: os 3 primeiros e "+N". */
function EtiquetaBeneficios({ v }: { v: Vaga }) {
  const tem = beneficiosDaVaga(v);
  if (!tem.length) return null;
  const nomes = tem.map((b: TipoBeneficio) => rotulo(b));
  return (
    <span className="etiqueta etiqueta-flor" title={nomes.join(", ")}>
      <span className="suave text-[11px] font-semibold uppercase tracking-wide">Benefícios:</span>{" "}
      {nomes.slice(0, 3).join(", ")}
      {nomes.length > 3 ? ` +${nomes.length - 3}` : ""}
    </span>
  );
}
