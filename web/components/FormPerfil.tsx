"use client";

import { useActionState } from "react";
import { apagarPerfil, salvarPerfil, type Retorno } from "@/app/acoes";
import { MODALIDADES, type Perfil } from "@/lib/tipos";

type Props = { perfil: Omit<Perfil, "id"> & { id?: string }; salvo?: boolean };

function Ajuda({ children }: { children: React.ReactNode }) {
  return <span className="suave mt-0.5 block text-xs">{children}</span>;
}

export default function FormPerfil({ perfil: p, salvo }: Props) {
  const [estado, acao, pendente] = useActionState<Retorno, FormData>(salvarPerfil, {});
  return (
    <form action={acao} className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-2xl font-semibold">{p.id ? p.nome : "Novo perfil"}</h1>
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

      <div className="painel grid gap-4 p-4 sm:grid-cols-2">
        <label className="text-sm">
          Nome do perfil
          <input name="nome" defaultValue={p.nome} required maxLength={80} className="campo mt-1" />
        </label>
        <label className="flex items-center gap-2 self-end text-sm">
          <input type="checkbox" name="ativo" defaultChecked={p.ativo} /> Ativo (o robô busca vagas para este perfil)
        </label>
      </div>

      <div className="painel space-y-4 p-4">
        <h2 className="font-semibold">O que procura</h2>
        <label className="block text-sm">
          Cargos
          <textarea name="cargos" defaultValue={p.cargos} rows={3} className="campo mt-1" />
          <Ajuda>Ex.: Desenvolvedor backend Python, Engenheiro de Dados, AI Engineer. Pleno ou sênior.</Ajuda>
        </label>
        <label className="block text-sm">
          Não quero
          <textarea name="nao_quero" defaultValue={p.nao_quero} rows={2} className="campo mt-1" />
          <Ajuda>O Claude evita estas vagas, mas sem rigidez: na dúvida, a vaga entra.</Ajuda>
        </label>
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

      <div className="painel space-y-2 p-4">
        <h2 className="font-semibold">Meu Perfil</h2>
        <p className="suave text-sm">
          Contatos, resumo, skills, experiências com resultados, formação, idiomas e projetos. É daqui que saem o currículo
          e o Sobre Mim de cada vaga: o robô nunca inventa nada além do que estiver aqui.
        </p>
        <textarea name="perfil" defaultValue={p.perfil} rows={18} className="campo font-mono text-sm" />
      </div>

      <details className="painel p-4">
        <summary className="cursor-pointer font-semibold">Busca avançada</summary>
        <div className="mt-3 grid gap-4 sm:grid-cols-2">
          <label className="text-sm">
            Termos de busca extras
            <textarea name="termos_busca" defaultValue={p.termos_busca.join("\n")} rows={4} className="campo mt-1" />
            <Ajuda>Um por linha. Entram nas buscas do LinkedIn, Gupy, Solides, Workday e portais.</Ajuda>
          </label>
          <label className="text-sm">
            Vagas por dia (máximo)
            <input name="max_vagas_dia" type="number" min={0} max={200} defaultValue={p.max_vagas_dia} className="campo mt-1" />
            <Ajuda>Cada vaga é uma chamada ao Claude. As mais recentes vêm primeiro.</Ajuda>
          </label>
          <label className="text-sm">
            Palavras que o título precisa ter
            <textarea name="palavras_incluir" defaultValue={p.palavras_incluir.join("\n")} rows={4} className="campo mt-1" />
            <Ajuda>Vazio = lista padrão (toda a área de tecnologia).</Ajuda>
          </label>
          <label className="text-sm">
            Palavras que descartam pelo título
            <textarea name="palavras_excluir" defaultValue={p.palavras_excluir.join("\n")} rows={4} className="campo mt-1" />
            <Ajuda>Vazio = lista padrão (estágio, vendas, banco de talentos…).</Ajuda>
          </label>
        </div>
      </details>
    </form>
  );
}
