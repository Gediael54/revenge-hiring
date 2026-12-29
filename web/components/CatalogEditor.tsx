"use client";

import { useState } from "react";
import { checkCatalog, saveCatalog } from "@/app/acoes";
import { DraftPanel, JobChanges, useCheckedDraft } from "@/components/CheckedDraft";
import ConfirmButton from "@/components/ConfirmButton";
import HelpTip from "@/components/HelpTip";
import Notice from "@/components/Notice";
import PageHeader from "@/components/PageHeader";
import * as edit from "@/lib/catalog";
import type { AreaForm, CatalogCheck, CatalogForm, CatalogSet } from "@/lib/catalog";

const LINE = 26; // letters that fit in a line of the narrowest list, so the box never needs its own scrollbar

async function save(version: string, form: CatalogForm) {
  const { draft, ...answer } = await saveCatalog(version, edit.toCatalog(form));
  return { ...answer, draft: draft && edit.toForm(draft) };
}

/** The technologies the site recognizes in a text and the areas of the catalog, as a draft checked before it is saved. */
export default function CatalogEditor({ version, draft: stored, groups }: CatalogSet) {
  const [initial] = useState(() => ({ version, draft: edit.toForm(stored) }));
  const state = useCheckedDraft(initial, (form) => checkCatalog(edit.toCatalog(form)), save);
  const { draft, change, check } = state;

  return (
    <div className="space-y-4">
      <PageHeader
        title="Tecnologias e áreas"
        context="O que o site reconhece no texto das vagas e dos profiles."
        help={
          <HelpTip label="Como editar as listas">
            Cada linha é um item. Linhas vazias e repetidas saem sozinhas ao salvar. Confira antes: a tela mostra em quais vagas uma tecnologia passaria a ser encontrada, ou deixaria de ser.
          </HelpTip>
        }
      />

      <DraftPanel state={state} saveLabel="Salvar catálogo">
        {check && <CheckResult check={check} />}
      </DraftPanel>

      <section className="space-y-3">
        <h2 className="m-0 text-xl font-semibold">Áreas</h2>
        {draft.areas.map((a) => (
          <AreaCard key={a.id} area={a} groups={groups} onEdit={(c) => change(edit.editArea(draft, a.id, c))} onRemove={() => change(edit.removeArea(draft, a.id))} />
        ))}
        <NewArea onAdd={(name) => change(edit.addArea(draft, name, groups[0]))} />
      </section>

      <section className="painel-leve space-y-3 p-4 text-sm">
        <h2 className="m-0 text-xl font-semibold">Tecnologias</h2>
        <div className="grid grid-cols-[repeat(auto-fit,minmax(min(100%,16rem),1fr))] gap-4">
          <Lines label="Nomes iguais" hint="A mesma tecnologia, com o nome principal primeiro. Exemplo: kubernetes, k8s" value={draft.synonyms} onChange={(synonyms) => change({ ...draft, synonyms })} />
          <Lines label="O que também conta" hint="Quem sabe a primeira também sabe as outras. Exemplo: github actions: ci/cd" value={draft.implications} onChange={(implications) => change({ ...draft, implications })} />
          <Lines label="Só com a grafia exata" hint="Palavras comuns, que só contam com as maiúsculas certas: Go, e não go." value={draft.case_sensitive} onChange={(case_sensitive) => change({ ...draft, case_sensitive })} />
        </div>
      </section>
    </div>
  );
}

function Lines({ label, hint, value, onChange }: { label: string; hint: string; value: string; onChange: (value: string) => void }) {
  const rows = value.split("\n").reduce((sum, line) => sum + Math.max(1, Math.ceil(line.length / LINE)), 1);
  return (
    <label className="block min-w-0">
      <b>
        {label} ({edit.count(value)})
      </b>
      <span className="suave block">{hint}</span>
      <textarea className="campo mt-1 break-words" spellCheck={false} rows={Math.max(3, rows)} value={value} onChange={(e) => onChange(e.target.value)} />
    </label>
  );
}

function CheckResult({ check }: { check: CatalogCheck }) {
  return (
    <div className="space-y-2 text-sm">
      <Notice tone={check.changed ? "warning" : "success"}>
        {check.changed ? `${check.changed} das ${check.compared} vagas mais recentes mudariam.` : `Nenhuma das ${check.compared} vagas mais recentes muda.`}
      </Notice>
      <JobChanges changed={check.changed} changes={check.changes}>
        {(c) => (
          <span className="mt-1 flex flex-wrap gap-2">
            {c.before !== c.after && (
              <span className="etiqueta">
                área: {c.before} → {c.after}
              </span>
            )}
            {c.gained.length > 0 && <span className="etiqueta">passa a ter: {c.gained.join(", ")}</span>}
            {c.lost.length > 0 && <span className="etiqueta">deixa de ter: {c.lost.join(", ")}</span>}
          </span>
        )}
      </JobChanges>
    </div>
  );
}

function AreaCard({ area, groups, onEdit, onRemove }: { area: AreaForm; groups: string[]; onEdit: (change: Partial<AreaForm>) => void; onRemove: () => void }) {
  const input = (label: string, field: "label" | "resume_label_pt" | "resume_label_en" | "description", maxLength = 80) => (
    <label className="block min-w-0">
      {label}
      <input className="campo mt-1" value={area[field]} maxLength={maxLength} onChange={(e) => onEdit({ [field]: e.target.value })} />
    </label>
  );
  return (
    <details className="painel-leve p-3 text-sm">
      <summary className="cursor-pointer text-base font-semibold">
        {area.label} <span className="etiqueta">{edit.count(area.keywords)} tecnologias</span>
      </summary>
      <div className="mt-3 space-y-4">
        <div className="grid grid-cols-[repeat(auto-fit,minmax(min(100%,14rem),1fr))] gap-3">
          {input("Nome da área", "label")}
          {input("No currículo, em português", "resume_label_pt")}
          {input("No currículo, em inglês", "resume_label_en")}
        </div>
        {input("O que a área cobre (só para quem edita)", "description", 500)}
        <fieldset className="m-0 min-w-0 border-0 p-0">
          <legend className="mb-2 p-0">Grupo da área</legend>
          <div className="flex flex-wrap gap-2">
            {groups.map((g) => (
              <button key={g} type="button" aria-pressed={area.track_group === g} className={`pilula ${area.track_group === g ? "pilula-ativa" : ""}`} onClick={() => onEdit({ track_group: g })}>
                {g}
              </button>
            ))}
          </div>
        </fieldset>
        <div className="grid grid-cols-[repeat(auto-fit,minmax(min(100%,16rem),1fr))] gap-4">
          <Lines label="Cargos" hint="Títulos de vaga que são desta área." value={area.titles} onChange={(titles) => onEdit({ titles })} />
          <Lines label="Tecnologias e práticas" hint="O que as vagas da área pedem." value={area.keywords} onChange={(keywords) => onEdit({ keywords })} />
          <Lines label="Termos de busca" hint="O que o robô procura. Poucos: cada um custa buscas em todas as fontes." value={area.search_terms} onChange={(search_terms) => onEdit({ search_terms })} />
        </div>
        <ConfirmButton
          label="Remover área"
          title={`Remover ${area.label}?`}
          message="Os cargos, as tecnologias e os termos dela saem junto. Nada muda para valer até você salvar."
          confirmLabel="Remover"
          className="botao botao-perigo"
          danger
          onConfirm={onRemove}
        />
      </div>
    </details>
  );
}

function NewArea({ onAdd }: { onAdd: (name: string) => void }) {
  const [name, setName] = useState("");
  return (
    <form
      className="painel-leve flex flex-wrap items-end gap-3 p-3 text-sm"
      onSubmit={(e) => {
        e.preventDefault();
        onAdd(name.trim());
        setName("");
      }}
    >
      <label className="min-w-0 flex-[1_1_14rem]">
        Nova área
        <input className="campo mt-1" required pattern=".*\S.*" maxLength={80} value={name} onChange={(e) => setName(e.target.value)} />
      </label>
      <button className="botao">Adicionar área</button>
    </form>
  );
}
