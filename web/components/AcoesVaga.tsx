"use client";

import Notice from "@/components/Notice";

import { useState, useTransition } from "react";
import { mudarStatus, salvarNotas } from "@/app/acoes";
import { gerarPdf } from "@/components/CurriculoPdf";
import { limpar, nomeArquivo, normalizar } from "@/lib/curriculo";
import { STATUS, type Status, type Vaga } from "@/lib/tipos";
import { curriculoEfetivo } from "@/lib/vagas";

export function baixar(blob: Blob, nome: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = nome;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}

export default function AcoesVaga({ vaga }: { vaga: Vaga }) {
  const [status, setStatus] = useState<Status>(vaga.status);
  const [notas, setNotas] = useState(vaga.notas);
  const [aviso, setAviso] = useState("");
  const [, iniciar] = useTransition();

  function trocar(s: Status) {
    setStatus(s);
    iniciar(() => void mudarStatus(vaga.id, s));
  }

  async function copiar() {
    await navigator.clipboard.writeText(vaga.sobre_mim);
    setAviso("Sobre Mim copiado.");
  }

  /** Abre a vaga, copia o Sobre Mim, baixa o PDF e marca como Candidatei. O envio é você quem faz. */
  async function candidatar() {
    window.open(vaga.url, "_blank", "noopener");
    if (vaga.sobre_mim) await navigator.clipboard.writeText(vaga.sobre_mim).catch(() => {});
    const cv = curriculoEfetivo(vaga);
    if (cv) {
      const blob = await gerarPdf(limpar(normalizar(cv)), vaga.idioma);
      baixar(blob, nomeArquivo(vaga.empresa, vaga.titulo, new Date().toISOString()));
    }
    trocar("Candidatei");
    setAviso("Abrimos o site da vaga em outra aba, copiamos o Sobre Mim e baixamos o currículo. Lá, cole o texto, anexe o PDF e envie.");
  }

  return (
    <div className="painel space-y-3 p-4">
      <div className="flex flex-wrap items-center gap-2">
        <button className="botao botao-primario min-h-10 px-4" onClick={candidatar}>
          Candidatar-me ↗
        </button>
        <a className="botao" href={vaga.url} target="_blank" rel="noreferrer">
          Ir para o site da vaga ↗
        </a>
        <label className="ml-auto text-sm">
          <span className="suave mr-2">Status</span>
          <select className="campo inline-block w-auto" value={status} onChange={(e) => trocar(e.target.value as Status)}>
            {STATUS.map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </label>
      </div>
      {aviso && <Notice tone="success">{aviso}</Notice>}

      {vaga.sobre_mim && (
        <div>
          <div className="mb-1 flex items-center justify-between">
            <h2 className="text-lg font-semibold">Sobre Mim</h2>
            <button className="botao botao-amarelo text-sm" onClick={copiar}>
              Copiar texto
            </button>
          </div>
          <p className="whitespace-pre-line text-sm leading-relaxed">{vaga.sobre_mim}</p>
          <p className="suave mt-1 text-xs">{vaga.sobre_mim.length} caracteres</p>
        </div>
      )}

      <label className="block text-sm">
        <span className="font-semibold">Notas</span>
        <textarea
          className="campo mt-1 min-h-20"
          value={notas}
          onChange={(e) => setNotas(e.target.value)}
          onBlur={() => iniciar(() => void salvarNotas(vaga.id, notas))}
          placeholder="Contato do recrutador, data da entrevista, respostas que você deu…"
        />
      </label>
    </div>
  );
}
