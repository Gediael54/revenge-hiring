"use client";

import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useEffect, useMemo, useState, useTransition } from "react";
import { createPortal } from "react-dom";
import { mudarStatus } from "@/app/acoes";
import { AvatarVaga } from "@/components/Floresta";
import HelpTip from "@/components/HelpTip";
import Etiqueta from "@/components/Etiqueta";
import { beneficiosDaVaga, rotulo, TIPOS, type TipoBeneficio } from "@/lib/beneficios";
import { STATUS, type Status, type Vaga } from "@/lib/tipos";
import { contagem as contarOpcoes, contarPorStatus, dataBr, empresaDe, FILTROS_PADRAO, filtrarVagas, NIVEIS, niveis, opcoes, ORDENS, plataforma, sortJobs, stackDaVaga, type Filtros, type Ordem } from "@/lib/vagas";

const POR_PAGINA = 50;

export default function ListaVagas({
  vagas: iniciais,
  topo,
  buscaInicial = "",
  tracks = [],
}: {
  vagas: Vaga[];
  /** track labels in rule order (lib/tracks.ts): the options of the track filter */
  tracks?: string[];
  topo?: React.ReactNode;
  buscaInicial?: string;
}) {
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const [mostrar, setMostrar] = useState(POR_PAGINA);
  const [vagas, setVagas] = useState(iniciais);
  const [f, setF] = useState<Filtros>({ ...FILTROS_PADRAO, texto: buscaInicial });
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

  // benefícios marcados e a ordem ficam guardados neste navegador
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
  function alternar(b: TipoBeneficio) {
    setF((x) => {
      const quero = x.quero.includes(b) ? x.quero.filter((y) => y !== b) : [...x.quero, b];
      try {
        localStorage.setItem("beneficios-quero", JSON.stringify(quero));
      } catch {
        /* ignora */
      }
      return { ...x, quero };
    });
  }
  // the picked companies stay in this browser, like the benefits
  useEffect(() => {
    try {
      localStorage.setItem("empresas-filtro", JSON.stringify({ lista: f.empresas, modo: f.empresasModo }));
    } catch {
      /* ignora */
    }
  }, [f.empresas, f.empresasModo]);
  // from 768 px up the filters live in the site's sidebar (one column of controls, not two)
  const [lateral, setLateral] = useState<HTMLElement | null>(null);
  useEffect(() => {
    if (typeof window.matchMedia !== "function") return; // old browsers and the test DOM: filters stay in the page
    const mq = window.matchMedia("(min-width: 768px)");
    const atualizar = () => setLateral(mq.matches ? document.getElementById("filtros-lateral") : null);
    atualizar();
    mq.addEventListener("change", atualizar);
    return () => mq.removeEventListener("change", atualizar);
  }, []);
  const [, iniciar] = useTransition();
  const [ordem, setOrdem] = useState<Ordem>("recentes");
  const visiveis = useMemo(() => sortJobs(filtrarVagas(vagas, f), ordem), [vagas, f, ordem]);
  const contagem = useMemo(() => contarPorStatus(vagas), [vagas]);
  const [filtrosAbertos, setFiltrosAbertos] = useState(false);
  const ativos =
    [f.texto, f.status !== "Ativas", f.tipo, f.track, f.plataforma, f.nivel].filter(Boolean).length + f.quero.length + f.stack.length + f.empresas.length;
  const trackCounts = useMemo(() => new Map(contarOpcoes(vagas, (v) => (v.track ? [v.track] : [])).map((x) => [x.valor, x.n])), [vagas]);
  const empresas = useMemo(() => contarOpcoes(vagas, (v) => [empresaDe(v)]), [vagas]);
  const [buscaEmpresa, setBuscaEmpresa] = useState("");
  const alternarEmpresa = (e: string) =>
    setF({ ...f, empresas: f.empresas.includes(e) ? f.empresas.filter((x) => x !== e) : [...f.empresas, e] });
  const plataformas = useMemo(() => contarOpcoes(vagas, (v) => [plataforma(v)]), [vagas]);
  const porNivel = useMemo(() => new Map(contarOpcoes(vagas, niveis).map((x) => [x.valor, x.n])), [vagas]);
  const stacks = useMemo(() => contarOpcoes(vagas, stackDaVaga), [vagas]);
  const [buscaStack, setBuscaStack] = useState("");
  const alternarStack = (t: string) => setF({ ...f, stack: f.stack.includes(t) ? f.stack.filter((x) => x !== t) : [...f.stack, t] });

  const tituloFiltros = (
    <h2 className="m-0 text-lg font-semibold">
      Filtros{ativos > 0 && <span className="etiqueta etiqueta-flor ml-2 align-middle">{ativos} ativo{ativos > 1 ? "s" : ""}</span>}
    </h2>
  );
  const painel = (
      <section className={lateral ? "filtros-lateral flex flex-col gap-3" : "painel z-10 flex flex-col gap-3 p-4"} aria-label="Filtros">
      {/* in the sidebar (768 px and up) the filters are always open: a heading, not a toggle */}
      {lateral ? (
        tituloFiltros
      ) : (
        // below 768 px the filters start closed, so the jobs show on the first screen
        <button
          type="button"
          className="flex items-center justify-between text-left"
          aria-expanded={filtrosAbertos}
          aria-controls="filtros-campos"
          onClick={() => setFiltrosAbertos((x) => !x)}
        >
          {tituloFiltros}
          <span className="text-sm font-semibold" style={{ color: "var(--destaque)" }} aria-hidden="true">
            {filtrosAbertos ? "Fechar ▲" : "Abrir ▼"}
          </span>
        </button>
      )}
      <div id="filtros-campos" className={`${filtrosAbertos || lateral ? "flex" : "hidden"} flex-col gap-3`}>
      <input
        className="campo"
        aria-label="Buscar"
        type="search"
        placeholder="Buscar vagas…"
        title='Operadores: AND (implícito), OR/OU, -termo ou NOT, "frase exata", (parênteses), campo:valor (titulo, empresa, local, fonte, requisitos, frente, contrato, salario, senioridade)'
        value={f.texto}
        onChange={(e) => setF({ ...f, texto: e.target.value })}
      />
      <div className="-mt-1 flex items-center gap-1.5 text-xs">
        <span className="suave">Escreva do seu jeito ou com operadores</span>
        <HelpTip label="Como buscar">
          <span className="block">Ex.: <code>python remoto sem estágio no itaú</code></span>
          <span className="mt-1 block">Ou com operadores: <code>python OR go</code>, <code>-estágio</code>, <code>&quot;engenheiro de dados&quot;</code>, <code>empresa:itaú</code>, <code>titulo:sênior</code>, <code>local:remoto</code>.</span>
          <span className="suave mt-1 block">Procura em todas as vagas do perfil, no banco.</span>
        </HelpTip>
      </div>
      <select className="campo" value={f.status} onChange={(e) => setF({ ...f, status: e.target.value as Filtros["status"] })} aria-label="Status">
        <option value="Ativas">Status: ativas</option>
        <option value="Todas">Status: todas ({vagas.length})</option>
        {STATUS.map((s) => (
          <option key={s} value={s}>
            {s} ({contagem[s] ?? 0})
          </option>
        ))}
      </select>
      <select className="campo" value={f.tipo} onChange={(e) => setF({ ...f, tipo: e.target.value })} aria-label="Modalidade">
        <option value="">Qualquer modalidade</option>
        {opcoes(vagas, "tipo").map((t) => (
          <option key={t}>{t}</option>
        ))}
      </select>
      <select className="campo" value={f.track} onChange={(e) => setF({ ...f, track: e.target.value })} aria-label="Frente">
        <option value="">Qualquer frente</option>
        {tracks.filter((x) => trackCounts.get(x)).map((x) => (
          <option key={x} value={x}>
            {x} ({trackCounts.get(x)})
          </option>
        ))}
      </select>
      <div className="flex flex-col gap-2">
        <span className="text-sm font-semibold">Empresas</span>
        <details className="campo p-0">
          <summary>
            {f.empresas.length
              ? `${f.empresasModo === "so" ? "Só" : "Sem"} ${f.empresas.length} empresa${f.empresas.length > 1 ? "s" : ""}`
              : "Escolher empresas…"}
          </summary>
          <fieldset className="m-0 flex max-h-64 flex-col gap-1 overflow-y-auto overscroll-contain border-0 px-3 pb-3 pt-1">
            <legend className="sr-only">Empresas</legend>
            <div className="mb-1 flex gap-1" role="radiogroup" aria-label="O que fazer com as marcadas">
              {(["so", "sem"] as const).map((m) => (
                <label key={m} className="flex flex-1 items-center gap-1 text-xs">
                  <input type="radio" name="empresas-modo" checked={f.empresasModo === m} onChange={() => setF({ ...f, empresasModo: m })} />
                  {m === "so" ? "Só as marcadas" : "Esconder as marcadas"}
                </label>
              ))}
            </div>
            <input
              className="campo mb-1 py-1 text-sm"
              type="search"
              placeholder="Procurar empresa…"
              aria-label="Procurar empresa"
              value={buscaEmpresa}
              onChange={(e) => setBuscaEmpresa(e.target.value)}
            />
            {empresas
              .filter((x) => f.empresas.includes(x.valor) || x.valor.toLowerCase().includes(buscaEmpresa.trim().toLowerCase()))
              .slice(0, 80)
              .map((x) => (
                <label key={x.valor} className="flex items-center gap-2 text-sm">
                  <input type="checkbox" checked={f.empresas.includes(x.valor)} onChange={() => alternarEmpresa(x.valor)} />
                  <span className="min-w-0 flex-1 break-words">{x.valor}</span>
                  <span className="suave text-xs">{x.n}</span>
                </label>
              ))}
          </fieldset>
        </details>
        {f.empresas.length > 0 && (
          <div className="flex flex-wrap gap-1">
            {f.empresas.map((e) => (
              <button key={e} type="button" className="etiqueta" onClick={() => alternarEmpresa(e)} aria-label={`Tirar ${e}`}>
                {f.empresasModo === "sem" ? "sem " : ""}
                {e} ✕
              </button>
            ))}
          </div>
        )}
      </div>
      <select className="campo" value={f.plataforma} onChange={(e) => setF({ ...f, plataforma: e.target.value })} aria-label="Plataforma de contratação">
        <option value="">Qualquer plataforma</option>
        {plataformas.map((x) => (
          <option key={x.valor} value={x.valor}>
            {x.valor} ({x.n})
          </option>
        ))}
      </select>
      <select className="campo" value={f.nivel} onChange={(e) => setF({ ...f, nivel: e.target.value })} aria-label="Senioridade">
        <option value="">Qualquer senioridade</option>
        {[...NIVEIS, "Não informado"].filter((n) => porNivel.get(n)).map((n) => (
          <option key={n} value={n}>
            {n} ({porNivel.get(n)})
          </option>
        ))}
      </select>
      <div className="flex flex-col gap-2">
        <span className="text-sm font-semibold">Stack</span>
        <details className="campo p-0">
          <summary>{f.stack.length ? `Stack escolhida (${f.stack.length})` : "Escolher tecnologias…"}</summary>
          <fieldset className="m-0 flex max-h-64 flex-col gap-1 overflow-y-auto overscroll-contain border-0 px-3 pb-3 pt-1">
            <legend className="sr-only">Tecnologias que a vaga pede (precisa pedir todas as marcadas)</legend>
            <input
              className="campo mb-1 py-1 text-sm"
              type="search"
              placeholder="Procurar: python, kafka…"
              aria-label="Procurar tecnologia"
              value={buscaStack}
              onChange={(e) => setBuscaStack(e.target.value)}
            />
            <p className="suave m-0 mb-1 text-xs">Lidas dos requisitos de cada vaga. A vaga precisa pedir todas as marcadas.</p>
            {stacks
              .filter((x) => f.stack.includes(x.valor) || x.valor.toLowerCase().includes(buscaStack.trim().toLowerCase()))
              .slice(0, 60)
              .map((x) => (
                <label key={x.valor} className="flex items-center gap-2 text-sm">
                  <input type="checkbox" checked={f.stack.includes(x.valor)} onChange={() => alternarStack(x.valor)} />
                  <span className="min-w-0 flex-1 break-words">{x.valor}</span>
                  <span className="suave text-xs">{x.n}</span>
                </label>
              ))}
          </fieldset>
        </details>
        {f.stack.length > 0 && (
          <div className="flex flex-wrap gap-1">
            {f.stack.map((t) => (
              <button key={t} type="button" className="etiqueta etiqueta-verde" onClick={() => alternarStack(t)} aria-label={`Tirar ${t}`}>
                {t} ✕
              </button>
            ))}
          </div>
        )}
      </div>
      <div className="flex flex-col gap-2">
        <span className="text-sm font-semibold">Benefícios</span>
        <details className="campo p-0">
          <summary>
            {f.quero.length ? `Benefícios escolhidos (${f.quero.length})` : "Escolher benefícios…"}
          </summary>
          <fieldset className="m-0 flex max-h-64 flex-col gap-1 overflow-y-auto overscroll-contain border-0 px-3 pb-3 pt-1">
            <legend className="sr-only">Benefícios que você quer (a vaga precisa ter todos)</legend>
            <p className="suave m-0 mb-1 text-xs">A vaga precisa ter todos os marcados.</p>
            {TIPOS.map((t) => (
              <label key={t.id} className="flex items-center gap-2 text-sm">
                <input type="checkbox" checked={f.quero.includes(t.id)} onChange={() => alternar(t.id)} />
                {t.rotulo}
              </label>
            ))}
          </fieldset>
        </details>
        {f.quero.length > 0 && (
          <div className="flex flex-wrap gap-1">
            {f.quero.map((b) => (
              <button key={b} type="button" className="etiqueta etiqueta-flor" onClick={() => alternar(b)} aria-label={`Tirar ${TIPOS.find((t) => t.id === b)?.rotulo}`}>
                {TIPOS.find((t) => t.id === b)?.rotulo} ✕
              </button>
            ))}
          </div>
        )}
      </div>
      {ativos > 0 && (
        <button type="button" className="botao text-sm" onClick={() => setF({ ...FILTROS_PADRAO, quero: [], stack: [], empresas: [] })}>
          Limpar filtros
        </button>
      )}
      </div>
    </section>
  );

  function trocarStatus(id: number, status: Status) {
    setVagas((vs) => vs.map((v) => (v.id === id ? { ...v, status } : v)));
    iniciar(() => void mudarStatus(id, status));
  }

  return (
    <div className="grid items-start gap-6">
      {lateral ? createPortal(painel, lateral) : painel}

      <section className="min-w-0 space-y-4">
        {topo}
        <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-3 2xl:grid-cols-6" role="group" aria-label="Resumo por status">
          {(["Nova", "Candidatei", "Entrevista", "Proposta", "Arquivada", "Não aderente"] as Status[]).map((st) => (
            // one tile = the filter button and, beside it in the same box, the ⓘ (in the flow, never on top of the text)
            <div key={st} className={`painel-leve flex items-start ${f.status === st ? "etiqueta-flor" : ""}`}>
              <button
                type="button"
                onClick={() => setF({ ...f, status: f.status === st ? "Ativas" : st })}
                aria-pressed={f.status === st}
                className="flex min-w-0 flex-1 flex-col items-start rounded-[10px] px-3 py-2 text-left"
              >
                <span className="text-xl font-extrabold leading-none" style={{ fontFamily: "var(--fonte-titulo)" }}>
                  {contagem[st] ?? 0}
                </span>
                <span className="suave whitespace-nowrap text-xs">{st}</span>
              </button>
              {st === "Não aderente" && (
                <span className="shrink-0 pr-2 pt-2">
                  <HelpTip label="Não aderente" align="right">
                    Vagas que o robô encontrou mas avaliou como fora do que o perfil procura (outra área, modalidade não
                    aceita, salário abaixo do mínimo). Não ganham currículo. Clique para ver; cada uma tem o motivo e o botão
                    “Trazer de volta”.
                  </HelpTip>
                </span>
              )}
              {st === "Arquivada" && (
                <span className="shrink-0 pr-2 pt-2">
                  <HelpTip label="Arquivada" align="right">
                    Vagas “Nova” com mais de 21 dias sem você mexer. Saem da lista padrão, mas continuam aqui.
                  </HelpTip>
                </span>
              )}
            </div>
          ))}
        </div>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="suave m-0 text-sm">{visiveis.length} {visiveis.length === 1 ? "vaga" : "vagas"}</p>
        <label className="flex items-center gap-2 text-sm">
          <span className="suave whitespace-nowrap">Ordenar por</span>
          <select
            className="campo w-auto"
            value={ordem}
            onChange={(e) => {
              const o = e.target.value as Ordem;
              setOrdem(o);
              try {
                localStorage.setItem("ordem-vagas", o);
              } catch {
                /* ignore */
              }
            }}
          >
            {Object.entries(ORDENS).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
          </select>
        </label>
      </div>

      <ul className="grid grid-cols-1 gap-3 xl:grid-cols-2">
        {visiveis.slice(0, mostrar).map((v, i) => {
          const fora = v.status === "Não aderente";
          // cartões surgem em sequência (até 12 de atraso, para listas longas não demorarem)
          const entrada = { animationDelay: `${Math.min(i, 12) * 45}ms` };
          return (
            <li
              key={v.id}
              className={fora ? "surge flex min-w-0 items-start gap-3.5 rounded-2xl border-[3px] border-dashed p-3.5" : "surge painel cartao-vaga flex min-w-0 items-start gap-3.5 p-3.5"}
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
                <div className="suave text-sm">
                  {[v.empresa, v.tipo || "?", v.localizacao, dataBr(v.coletada_em), v.origem].filter(Boolean).join(" · ")}
                </div>
                {fora ? (
                  <p className="suave mt-1.5 text-[13px]">
                    O robô descartou{v.motivo ? `: ${v.motivo}` : "."}{" "}
                    <button type="button" className="underline" onClick={() => trocarStatus(v.id, "Nova")}>
                      Trazer de volta
                    </button>
                  </p>
                ) : (
                  <>
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      <Etiqueta rotulo="Frente" valor={v.track ?? ""} cor="verde" />
                      {v.senioridade && <Etiqueta rotulo="Nível" valor={v.senioridade} />}
                      {v.salario && v.salario !== "Não informado" && <Etiqueta rotulo="Salário" valor={v.salario} />}
                      {v.contrato && v.contrato !== "Não informado" && <Etiqueta rotulo="Contrato" valor={v.contrato} />}
                      <EtiquetaBeneficios v={v} />
                    </div>
                    <div className="mt-3 flex flex-wrap gap-1.5">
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
        <button type="button" className="botao mx-auto flex" onClick={() => setMostrar((n) => n + POR_PAGINA)}>
          Mostrar mais {Math.min(POR_PAGINA, visiveis.length - mostrar)} de {visiveis.length - mostrar} restantes
        </button>
      )}
      </section>
    </div>
  );
}

/** Benefícios encontrados na vaga: os 3 primeiros e "+N". */
function EtiquetaBeneficios({ v }: { v: Vaga }) {
  const tem = beneficiosDaVaga(v);
  if (!tem.length) return null;
  const nomes = tem.map(rotulo);
  return (
    <span className="etiqueta etiqueta-flor" title={nomes.join(", ")}>
      <span className="suave text-[11px] font-semibold uppercase tracking-wide">Benefícios:</span>{" "}
      {nomes.slice(0, 3).join(", ")}
      {nomes.length > 3 ? ` +${nomes.length - 3}` : ""}
    </span>
  );
}
