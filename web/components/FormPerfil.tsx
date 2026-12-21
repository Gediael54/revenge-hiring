"use client";

import Link from "next/link";
import Notice from "@/components/Notice";

import { useState } from "react";
import { salvarPerfil, type Retorno } from "@/app/acoes";
import EditorMeuPerfil from "@/components/EditorMeuPerfil";
import { useServerForm } from "@/components/useServerForm";
import { deTexto, normalizar } from "@/lib/perfil";
import HelpTip from "@/components/HelpTip";
import { type AffirmativeGroup, MODALIDADES, type Perfil } from "@/lib/tipos";

/** "Meu perfil": the account's only profile (created with the account, so there is nothing to create or delete here). */
type Props = { perfil: Perfil; groups?: AffirmativeGroup[] };

export default function FormPerfil({ perfil: p, groups = [] }: Props) {
  // useServerForm (issue #37); the fields are the profile itself, so they stay as saved
  const [estado, acao, pendente] = useServerForm<Retorno>(salvarPerfil, {}, { reset: false });
  // perfis antigos só têm o texto: o editor abre com o que deTexto conseguir ler dele
  const [meuPerfil] = useState(() => (p.perfil_estruturado ? normalizar(p.perfil_estruturado) : deTexto(p.perfil ?? "")));
  return (
    <div>
    <form onSubmit={acao} className="formulario space-y-5">
      <div className="page-head flex-row flex-wrap items-center gap-3">
        <h1 className="titulo-pagina">{p.nome}</h1>
        <div className="ml-auto flex gap-2">
          <button className="botao botao-primario" disabled={pendente}>
            {pendente ? "Salvando…" : "Salvar"}
          </button>
        </div>
      </div>
      {estado.erro && <Notice tone="error">{estado.erro}</Notice>}
      <input type="hidden" name="id" value={p.id} />

      <div className="painel grid gap-3 p-4 sm:grid-cols-2">
        <label className="text-sm">
          Nome do perfil
          <input name="nome" defaultValue={p.nome} required maxLength={80} className="campo mt-1" />
        </label>
        <label className="flex items-center gap-2 self-end text-sm">
          <input type="checkbox" name="ativo" defaultChecked={p.ativo} /> Ativo (o robô busca vagas para você)
        </label>
      </div>

      <div className="painel space-y-3 p-4">
        <h2 className="m-0 text-xl font-semibold">O que procura</h2>
        <div className="grid gap-4 lg:grid-cols-2">
<label className="block text-sm">
          <span className="flex flex-wrap items-center gap-1.5">Cargos <HelpTip label="Cargos">Ex.: Desenvolvedor backend Python, Engenheiro de Dados, AI Engineer. Pleno ou sênior.</HelpTip></span>
          <textarea name="cargos" defaultValue={p.cargos} className="campo mt-1" />
        </label>
        <label className="block text-sm">
          <span className="flex flex-wrap items-center gap-1.5">Não quero <HelpTip label="Não quero">O Claude evita estas vagas, mas sem rigidez: na dúvida, a vaga entra.</HelpTip></span>
          <textarea name="nao_quero" defaultValue={p.nao_quero} className="campo mt-1" />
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
        <label className="block text-sm">
          <span className="flex flex-wrap items-center gap-1.5">
            Cidades para presencial ou híbrido{" "}
            <HelpTip label="Cidades para presencial ou híbrido">
              Separe por vírgula. Vaga presencial ou híbrida em outra cidade é descartada. Vazio = qualquer cidade.
            </HelpTip>
          </span>
          <input name="cidades_aceitas" defaultValue={p.cidades_aceitas.join(", ")} placeholder="Ex.: Recife, Caruaru" className="campo mt-1" />
        </label>
        {groups.length > 0 && (
          <fieldset className="text-sm">
            <legend className="flex flex-wrap items-center gap-1.5">
              Vagas afirmativas (opcional){" "}
              <HelpTip label="Vagas afirmativas">
                Só você vê o que marcar aqui. Vaga reservada a um grupo que você não marcou é descartada; vaga que só dá
                preferência a um grupo continua entrando.
              </HelpTip>
            </legend>
            <div className="mt-1 flex flex-wrap gap-4">
              {groups.map((g) => (
                <label key={g.id} className="flex items-center gap-1.5">
                  <input type="checkbox" name="grupos_afirmativos" value={g.id} defaultChecked={p.grupos_afirmativos.includes(g.id)} />{" "}
                  {g.label}
                </label>
              ))}
            </div>
          </fieldset>
        )}
        <div className="grid gap-4 sm:grid-cols-3">
          <label className="text-sm">
            <span className="flex flex-wrap items-center gap-1.5">Salário mínimo (R$/mês) <HelpTip label="Salário mínimo (R$/mês)">Só descarta se a vaga informar valor menor. 0 = sem mínimo.</HelpTip></span>
            <input name="salario_minimo" type="number" min={0} defaultValue={p.salario_minimo} className="campo mt-1" />
          </label>
          <label className="text-sm sm:col-span-2">
            <span className="flex flex-wrap items-center gap-1.5">Benefícios desejados <HelpTip label="Benefícios desejados">Não elimina vaga: fica registrado e aparece no filtro.</HelpTip></span>
            <input name="beneficios_desejados" defaultValue={p.beneficios_desejados} className="campo mt-1" />
          </label>
        </div>
      </div>

      <div id="meu-perfil" className="painel space-y-3 p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="m-0 text-xl font-semibold">Meu Perfil</h2>
          <Link href="/perfil/base" className="botao botao-primario text-sm">
            Colar texto bruto na Minha base →
          </Link>
        </div>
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
            <span className="flex flex-wrap items-center gap-1.5">Termos de busca extras <HelpTip label="Termos de busca extras">Um por linha. Entram nas buscas do LinkedIn, Gupy, Solides, Workday e portais.</HelpTip></span>
            <textarea name="termos_busca" defaultValue={p.termos_busca.join("\n")} className="campo mt-1" />
          </label>
          <label className="text-sm">
            <span className="flex flex-wrap items-center gap-1.5">Vagas por dia (0 = sem limite) <HelpTip label="Vagas por dia (0 = sem limite)">Cada vaga é uma chamada ao Claude, na cota da assinatura. 0 traz todas; as mais recentes vêm primeiro.</HelpTip></span>
            <input name="max_vagas_dia" type="number" min={0} max={200} defaultValue={p.max_vagas_dia} className="campo mt-1" />
          </label>
          <label className="text-sm">
            <span className="flex flex-wrap items-center gap-1.5">Palavras que o título precisa ter <HelpTip label="Palavras que o título precisa ter">Vazio = lista padrão (toda a área de tecnologia).</HelpTip></span>
            <textarea name="palavras_incluir" defaultValue={p.palavras_incluir.join("\n")} className="campo mt-1" />
          </label>
          <label className="text-sm">
            <span className="flex flex-wrap items-center gap-1.5">Palavras que descartam pelo título <HelpTip label="Palavras que descartam pelo título">Vazio = lista padrão (estágio, vendas, banco de talentos…).</HelpTip></span>
            <textarea name="palavras_excluir" defaultValue={p.palavras_excluir.join("\n")} className="campo mt-1" />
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
          <Notice tone="error">{estado.erro}</Notice>
        ) : estado.ok ? (
          // in the bar that stays on screen: no navigation brings the page back to the top any more
          <Notice tone="success">{estado.ok}</Notice>
        ) : (
          <p className="suave m-0 text-sm">As mudanças só valem depois de salvar.</p>
        )}
        <button className="botao botao-primario ml-auto" disabled={pendente}>
          {pendente ? "Salvando…" : "Salvar"}
        </button>
      </div>
    </form>

    </div>
  );
}
