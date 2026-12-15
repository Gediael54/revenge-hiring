"use client";

import Link from "next/link";
import { useMemo, useState, useTransition } from "react";
import { mudarStatus } from "@/app/acoes";
import { AvatarVaga } from "@/components/Floresta";
import { STATUS, type Status, type Vaga } from "@/lib/tipos";
import { contarPorStatus, dataBr, FILTROS_PADRAO, filtrarVagas, opcoes, type Filtros } from "@/lib/vagas";

export default function ListaVagas({ vagas: iniciais }: { vagas: Vaga[] }) {
  const [vagas, setVagas] = useState(iniciais);
  const [f, setF] = useState<Filtros>(FILTROS_PADRAO);
  const [, iniciar] = useTransition();
  const visiveis = useMemo(() => filtrarVagas(vagas, f), [vagas, f]);
  const contagem = useMemo(() => contarPorStatus(vagas), [vagas]);

  function trocarStatus(id: number, status: Status) {
    setVagas((vs) => vs.map((v) => (v.id === id ? { ...v, status } : v)));
    iniciar(() => void mudarStatus(id, status));
  }

  return (
    <div className="space-y-3">
      <div className="painel grid gap-2.5 p-3.5 sm:grid-cols-2 lg:grid-cols-6">
        <input
          className="campo lg:col-span-2"
          placeholder="Buscar por cargo, empresa, tecnologia…"
          value={f.texto}
          onChange={(e) => setF({ ...f, texto: e.target.value })}
        />
        <select className="campo" value={f.status} onChange={(e) => setF({ ...f, status: e.target.value as Filtros["status"] })}>
          <option value="Ativas">Ativas</option>
          <option value="Todas">Todas ({vagas.length})</option>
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
        <select className="campo" value={f.frente} onChange={(e) => setF({ ...f, frente: e.target.value })} aria-label="Frente">
          <option value="">Qualquer frente</option>
          {opcoes(vagas, "frente").map((t) => (
            <option key={t}>{t}</option>
          ))}
        </select>
        <select
          className="campo"
          value={f.planoSaude}
          onChange={(e) => setF({ ...f, planoSaude: e.target.value as Filtros["planoSaude"] })}
          aria-label="Plano de saúde"
        >
          <option value="">Plano de saúde: tanto faz</option>
          <option value="Sim">Com plano de saúde</option>
          <option value="Não">Sem plano de saúde</option>
          <option value="Não informado">Não informado</option>
        </select>
      </div>

      <p className="suave text-sm">{visiveis.length} vagas</p>

      <ul className="space-y-3.5">
        {visiveis.map((v, i) => {
          const fora = v.status === "Não aderente";
          // cartões surgem em sequência (até 12 de atraso, para listas longas não demorarem)
          const entrada = { animationDelay: `${Math.min(i, 12) * 45}ms` };
          return (
            <li
              key={v.id}
              className={fora ? "surge flex flex-wrap items-center gap-4 rounded-2xl border-[3px] border-dashed p-4" : "surge painel cartao-vaga flex flex-wrap items-center gap-4 p-4"}
              style={fora ? { ...entrada, borderColor: "#7a8a7c", background: "#efeddf" } : entrada}
            >
              <AvatarVaga id={v.id} apagado={fora} />
              <div className="min-w-0 flex-1">
                <Link href={`/vagas/${v.id}`} className="text-lg font-semibold hover:underline" style={fora ? { color: "#5a6b5c" } : undefined}>
                  {v.titulo}
                </Link>
                <div className="suave text-sm">
                  {v.empresa} · {v.tipo || "?"} {v.localizacao && `· ${v.localizacao}`} · {dataBr(v.coletada_em)} · {v.origem}
                </div>
                {fora ? (
                  <p className="suave mt-1.5 text-[13px]">
                    O robô descartou{v.motivo ? `: ${v.motivo}` : "."}{" "}
                    <button type="button" className="underline" onClick={() => trocarStatus(v.id, "Nova")}>
                      Trazer de volta
                    </button>
                  </p>
                ) : (
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {v.frente && <span className="etiqueta etiqueta-verde">{v.frente}</span>}
                    {v.senioridade && <span className="etiqueta">{v.senioridade}</span>}
                    {v.salario && v.salario !== "Não informado" && <span className="etiqueta">{v.salario}</span>}
                    {v.plano_saude === "Sim" && <span className="etiqueta etiqueta-flor">Plano de saúde</span>}
                    {v.contrato && v.contrato !== "Não informado" && <span className="etiqueta">{v.contrato}</span>}
                  </div>
                )}
              </div>
              <select
                className="campo w-auto text-sm"
                value={v.status}
                onChange={(e) => trocarStatus(v.id, e.target.value as Status)}
                aria-label={`Status de ${v.titulo}`}
              >
                {STATUS.map((s) => (
                  <option key={s}>{s}</option>
                ))}
              </select>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
