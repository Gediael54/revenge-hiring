"use client";

import { useActionState, useState } from "react";
import { apagarPerfil, salvarPerfil, type Retorno } from "@/app/acoes";
import EditorMeuPerfil from "@/components/EditorMeuPerfil";
import { Canteiro } from "@/components/Floresta";
import { deTexto, normalizar } from "@/lib/perfil";
import { MODALIDADES, type Perfil } from "@/lib/tipos";

type Props = { perfil: Omit<Perfil, "id"> & { id?: string }; salvo?: boolean };

function Ajuda({ children }: { children: React.ReactNode }) {
  return <span className="suave mt-0.5 block text-xs">{children}</span>;
}

export default function FormPerfil({ perfil: p, salvo }: Props) {
  const [estado, acao, pendente] = useActionState<Retorno, FormData>(salvarPerfil, {});
  // perfis antigos só têm o texto: o editor abre com o que deTexto conseguir ler dele
  const [meuPerfil] = useState(() => (p.perfil_estruturado ? normalizar(p.perfil_estruturado) : deTexto(p.perfil ?? "")));
  return (
    <div className="grid items-start gap-7 lg:grid-cols-[minmax(0,1fr)_300px]">
    <form action={acao} className="space-y-5">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="titulo-pagina">{p.id ? p.nome : "Novo perfil"}</h1>
        <div className="ml-auto flex gap-2">
          {p.id && (
            <button
              type="button"
              className="botao botao-perigo"
              onClick={() => {
                if (confirm(`Apagar o perfil ${p.nome} e todas as vagas dele?`)) void apagarPerfil(p.id!);
              }}
            >
              Apagar
            </button>
          )}
          <button className="botao botao-primario" disabled={pendente}>
            {pendente ? "Salvando…" : "Salvar"}
          </button>
        </div>
      </div>
      {estado.erro && <p className="erro text-sm">{estado.erro}</p>}
      {salvo && !estado.erro && <p className="sucesso text-sm">Perfil salvo.</p>}
      {p.id && <input type="hidden" name="id" value={p.id} />}

      <div className="painel grid gap-3 p-4 sm:grid-cols-2">
        <label className="text-sm">
          Nome do perfil
          <input name="nome" defaultValue={p.nome} required maxLength={80} className="campo mt-1" />
        </label>
        <label className="flex items-center gap-2 self-end text-sm">
          <input type="checkbox" name="ativo" defaultChecked={p.ativo} /> Ativo (o robô busca vagas para este perfil)
        </label>
      </div>

      <div className="painel space-y-3 p-4">
        <h2 className="m-0 text-xl font-semibold">O que procura</h2>
        <div className="grid gap-4 lg:grid-cols-2">
<label className="block text-sm">
          Cargos
          <textarea name="cargos" defaultValue={p.cargos} className="campo mt-1" />
          <Ajuda>Ex.: Desenvolvedor backend Python, Engenheiro de Dados, AI Engineer. Pleno ou sênior.</Ajuda>
        </label>
        <label className="block text-sm">
          Não quero
          <textarea name="nao_quero" defaultValue={p.nao_quero} className="campo mt-1" />
          <Ajuda>O Claude evita estas vagas, mas sem rigidez: na dúvida, a vaga entra.</Ajuda>
        </label>
        </div>
        <fieldset className="text-sm">
          <legend>Modalidade</legend>
          <div className="mt-1 flex flex-wrap gap-4">
            {MODALIDADES.map((m) => (
              <label key={m} className="flex items-center gap-1.5">
                <input type="checkbox" name="modalidades" value={m} defaultChecked={p.modalidades.includes(m)} /> {m}
              </label>
            ))}
          </div>
        </fieldset>
        <div className="grid gap-4 sm:grid-cols-3">
          <label className="text-sm">
            Salário mínimo (R$/mês)
            <input name="salario_minimo" type="number" min={0} defaultValue={p.salario_minimo} className="campo mt-1" />
            <Ajuda>Só descarta se a vaga informar valor menor. 0 = sem mínimo.</Ajuda>
          </label>
          <label className="text-sm sm:col-span-2">
            Benefícios desejados
            <input name="beneficios_desejados" defaultValue={p.beneficios_desejados} className="campo mt-1" />
            <Ajuda>Não elimina vaga: fica registrado e aparece no filtro.</Ajuda>
          </label>
        </div>
      </div>

      <div className="painel space-y-3 p-5">
        <h2 className="m-0 text-xl font-semibold">Meu Perfil</h2>
        <p className="suave text-sm">
          Contatos, resumo, skills, experiências com resultados, formação, idiomas e projetos. É daqui que saem o currículo
          e o Sobre Mim de cada vaga: o robô nunca inventa nada além do que estiver aqui.
        </p>
        <EditorMeuPerfil inicial={meuPerfil} />
      </div>

      <details className="painel-leve p-5">
        <summary className="cursor-pointer text-lg font-semibold" style={{ fontFamily: "var(--fonte-titulo)" }}>Busca avançada</summary>
        <div className="mt-3 grid gap-4 sm:grid-cols-2">
          <label className="text-sm">
            Termos de busca extras
            <textarea name="termos_busca" defaultValue={p.termos_busca.join("\n")} className="campo mt-1" />
            <Ajuda>Um por linha. Entram nas buscas do LinkedIn, Gupy, Solides, Workday e portais.</Ajuda>
          </label>
          <label className="text-sm">
            Vagas por dia (0 = sem limite)
            <input name="max_vagas_dia" type="number" min={0} max={200} defaultValue={p.max_vagas_dia} className="campo mt-1" />
            <Ajuda>Cada vaga é uma chamada ao Claude, na cota da assinatura. 0 traz todas; as mais recentes vêm primeiro.</Ajuda>
          </label>
          <label className="text-sm">
            Palavras que o título precisa ter
            <textarea name="palavras_incluir" defaultValue={p.palavras_incluir.join("\n")} className="campo mt-1" />
            <Ajuda>Vazio = lista padrão (toda a área de tecnologia).</Ajuda>
          </label>
          <label className="text-sm">
            Palavras que descartam pelo título
            <textarea name="palavras_excluir" defaultValue={p.palavras_excluir.join("\n")} className="campo mt-1" />
            <Ajuda>Vazio = lista padrão (estágio, vendas, banco de talentos…).</Ajuda>
          </label>
        </div>
      </details>

      {/* barra de salvar que acompanha a rolagem: o formulário é longo */}
      <div
        className="painel sticky bottom-3 z-10 flex flex-wrap items-center gap-3 px-4 py-3"
        role="region"
        aria-label="Salvar perfil"
      >
        {estado.erro ? (
          <p className="erro m-0 text-sm">{estado.erro}</p>
        ) : (
          <p className="suave m-0 text-sm">As mudanças só valem depois de salvar.</p>
        )}
        <button className="botao botao-primario ml-auto" disabled={pendente}>
          {pendente ? "Salvando…" : "Salvar"}
        </button>
      </div>
    </form>
    <aside className="overflow-hidden rounded-[18px] border-[3px] lg:sticky lg:top-6" style={{ borderColor: "var(--borda)", background: "var(--copa)" }}>
      <Canteiro />
      <div className="px-5 pb-5 pt-4 text-sm leading-relaxed" style={{ color: "#f2f0e4" }}>
        <p className="m-0 mb-1.5 text-lg font-semibold" style={{ fontFamily: "var(--fonte-titulo)", color: "var(--sol)" }}>
          Método XYZ
        </p>
        <p className="m-0">
          Conquistei <b>[X]</b>, medido por <b>[Y]</b>, fazendo <b>[Z]</b>. Escreva as conquistas do Meu Perfil assim, com os
          números reais: o robô monta cada currículo a partir delas e coloca as palavras-chave da vaga no Z.
        </p>
      </div>
    </aside>
    </div>
  );
}
