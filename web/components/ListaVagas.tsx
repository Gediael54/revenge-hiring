"use client";

import Link from "next/link";
import { useEffect, useMemo, useState, useTransition } from "react";
import { mudarStatus } from "@/app/acoes";
import { AvatarVaga } from "@/components/Floresta";
import { nivelBeneficios, ROTULO_NIVEL, TIPOS, type TipoBeneficio } from "@/lib/beneficios";
import { STATUS, type Status, type Vaga } from "@/lib/tipos";
import { contarPorStatus, dataBr, FILTROS_PADRAO, filtrarVagas, opcoes, type Filtros } from "@/lib/vagas";

export default function ListaVagas({ vagas: iniciais }: { vagas: Vaga[] }) {
  const [vagas, setVagas] = useState(iniciais);
  const [f, setF] = useState<Filtros>(FILTROS_PADRAO);

  // benefícios marcados ficam guardados neste navegador
  useEffect(() => {
    try {
      const salvo = JSON.parse(localStorage.getItem("beneficios-quero") ?? "[]");
      if (Array.isArray(salvo) && salvo.length) setF((x) => ({ ...x, quero: salvo }));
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
  const [, iniciar] = useTransition();
  const visiveis = useMemo(() => filtrarVagas(vagas, f), [vagas, f]);
  const contagem = useMemo(() => contarPorStatus(vagas), [vagas]);

  function trocarStatus(id: number, status: Status) {
    setVagas((vs) => vs.map((v) => (v.id === id ? { ...v, status } : v)));
    iniciar(() => void mudarStatus(id, status));
  }

  return (
    <div className="space-y-3">
      <div className="painel flex flex-wrap gap-2.5 p-3.5">
        <input
          className="campo flex-[1_1_100%]"
          aria-label="Buscar"
          placeholder='Buscar: python OR go -estágio empresa:itaú "engenheiro de dados"'
          title='Operadores: AND (implícito), OR/OU, -termo ou NOT, "frase exata", (parênteses), campo:valor (titulo, empresa, local, fonte, requisitos, frente, contrato, salario, senioridade)'
          value={f.texto}
          onChange={(e) => setF({ ...f, texto: e.target.value })}
        />
        <select className="campo w-auto flex-[1_1_11rem]" value={f.status} onChange={(e) => setF({ ...f, status: e.target.value as Filtros["status"] })} aria-label="Status">
          <option value="Ativas">Status: ativas</option>
          <option value="Todas">Status: todas ({vagas.length})</option>
          {STATUS.map((s) => (
            <option key={s} value={s}>
              {s} ({contagem[s] ?? 0})
            </option>
          ))}
        </select>
        <select className="campo w-auto flex-[1_1_11rem]" value={f.tipo} onChange={(e) => setF({ ...f, tipo: e.target.value })} aria-label="Modalidade">
          <option value="">Qualquer modalidade</option>
          {opcoes(vagas, "tipo").map((t) => (
            <option key={t}>{t}</option>
          ))}
        </select>
        <select className="campo w-auto flex-[1_1_11rem]" value={f.frente} onChange={(e) => setF({ ...f, frente: e.target.value })} aria-label="Frente">
          <option value="">Qualquer frente</option>
          {opcoes(vagas, "frente").map((t) => (
            <option key={t}>{t}</option>
          ))}
        </select>
        <select
          className="campo w-auto flex-[1_1_13rem]"
          value={f.beneficios}
          onChange={(e) => setF({ ...f, beneficios: e.target.value as Filtros["beneficios"] })}
          aria-label="Benefícios"
          title="Nível 3: plano de saúde + alimentação + 2 extras · Nível 2: plano de saúde + alimentação ou + 1 extra · Nível 1: algum benefício"
        >
          <option value="">Qualquer benefício</option>
          <option value="3">Benefícios nível 3</option>
          <option value="2">Nível 2 ou mais</option>
          <option value="1">Nível 1 ou mais</option>
          <option value="0">Não informados</option>
        </select>
        <fieldset className="flex flex-[1_1_100%] flex-wrap items-center gap-1.5 border-0 p-0">
          <legend className="suave mb-1 text-sm">Benefícios que você quer (a vaga precisa ter todos):</legend>
          {TIPOS.map((t) => {
            const marcado = f.quero.includes(t.id);
            return (
              <button
                key={t.id}
                type="button"
                aria-pressed={marcado}
                onClick={() => alternar(t.id)}
                className={marcado ? "etiqueta etiqueta-flor font-semibold" : "etiqueta"}
                style={{ cursor: "pointer" }}
              >
                {marcado ? "✓ " : ""}
                {t.rotulo}
              </button>
            );
          })}
        </fieldset>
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
                    <EtiquetaBeneficios v={v} />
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

/** Florzinhas = nível de benefícios (1 a 3). */
function EtiquetaBeneficios({ v }: { v: Vaga }) {
  const { nivel, tem } = nivelBeneficios(v);
  const saude = tem.has("saude");
  if (!nivel) return null;
  return (
    <span className="etiqueta etiqueta-flor inline-flex items-center gap-1" title={ROTULO_NIVEL[nivel] + (saude ? " · com plano de saúde" : "")}>
      {Array.from({ length: nivel }, (_, i) => (
        <svg key={i} width="12" height="12" viewBox="0 0 12 12" aria-hidden="true">
          <circle cx="6" cy="6" r="5" fill="#f28482" stroke="#1b2a1e" strokeWidth="1.5" />
          <circle cx="6" cy="6" r="1.8" fill="#fbfaf3" />
        </svg>
      ))}
      <span>Benefícios N{nivel}</span>
    </span>
  );
}
