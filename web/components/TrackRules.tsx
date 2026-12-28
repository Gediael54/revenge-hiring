"use client";

import { useState } from "react";
import { checkTrackRules, saveTrackRules } from "@/app/acoes";
import ConfirmButton from "@/components/ConfirmButton";
import HelpTip from "@/components/HelpTip";
import Notice from "@/components/Notice";
import PageHeader from "@/components/PageHeader";
import { SEND_FAILED } from "@/components/useServerForm";
import * as edit from "@/lib/trackRules";
import type { Track, TrackRuleSet, TrackRulesCheck, TrackRulesDraft } from "@/lib/trackRules";

const FIRST = 6; // docs/ui-rules.md, rule 1: a long list shows 6 items and "Mostrar mais"
const CLOSENESS = { none: "não liga", serves: "atende", related: "próxima" } as const;

type Answer = { erro?: string; ok?: string };
type Change = (next: TrackRulesDraft) => void;

/**
 * The rules that place a job in an area by its title. Everything is a draft on this screen: "Conferir" asks the API
 * what is wrong and which jobs would change area, and only a checked draft can be saved.
 */
export default function TrackRules({ version, draft: stored }: TrackRuleSet) {
  const [saved, setSaved] = useState({ version, draft: stored });
  const [draft, setDraft] = useState(stored);
  const [title, setTitle] = useState("");
  const [check, setCheck] = useState<TrackRulesCheck>();
  const [answer, setAnswer] = useState<Answer>({});
  const [busy, setBusy] = useState(false);
  const label = Object.fromEntries(draft.tracks.map((t) => [t.id, t.label]));
  const edited = draft !== saved.draft;

  const change: Change = (next) => {
    setDraft(next);
    setCheck(undefined);
    setAnswer({});
  };

  async function runCheck() {
    setBusy(true);
    const r = await checkTrackRules(draft, title).catch(() => ({ erro: SEND_FAILED, check: undefined }));
    setBusy(false);
    setCheck(r.check);
    setAnswer({ erro: r.erro });
  }

  async function save() {
    setBusy(true);
    const r = await saveTrackRules(saved.version, draft).catch(() => ({ erro: SEND_FAILED, ok: undefined, version: undefined }));
    setBusy(false);
    setAnswer(r);
    if (r.version) {
      setSaved({ version: r.version, draft });
      setCheck(undefined);
    }
  }

  return (
    <div className="space-y-4">
      <PageHeader
        title="Regras das áreas"
        context="Decidem a área de cada vaga pelo título. A primeira regra que combina vence."
        help={
          <HelpTip label="Como escrever uma regra">
            Cada regra é uma expressão regular, em minúsculas e sem acento: <code>data engineer|engenh\w* de dados</code> combina com qualquer um dos dois. Use <code>\b</code> para palavra inteira. Confira antes de
            salvar: a tela mostra quais vagas mudariam de área.
          </HelpTip>
        }
      />

      <section className="painel space-y-3 p-4" aria-label="Conferir e salvar">
        <div className="flex flex-wrap items-end gap-3">
          <label className="min-w-0 flex-[1_1_16rem] text-sm">
            Testar um título (opcional)
            <input className="campo mt-1" value={title} placeholder="Engenheiro de Dados Pleno" onChange={(e) => setTitle(e.target.value)} />
          </label>
          <button type="button" className="botao" onClick={runCheck} disabled={busy}>
            {busy ? "Aguarde…" : "Conferir"}
          </button>
          <button type="button" className="botao botao-primario" onClick={save} disabled={busy || !edited || !check}>
            Salvar regras
          </button>
        </div>
        {edited && !check && !answer.erro && <p className="suave m-0 text-sm">Há alterações não salvas. Confira antes de salvar.</p>}
        {answer.erro && <Notice tone="error">{answer.erro}</Notice>}
        {answer.ok && <Notice tone="success">{answer.ok}</Notice>}
        {check && <CheckResult check={check} />}
      </section>

      <section className="space-y-3">
        <h2 className="m-0 text-xl font-semibold">Regras, na ordem em que são testadas</h2>
        <ol className="m-0 list-none space-y-3 p-0">
          {draft.rules.map((r, i) => {
            const name = `regra ${i + 1}, ${label[r.track_id]}`;
            const sameKind = (at: number) => draft.rules[at]?.kind === r.kind;
            return (
              <li key={i} className="painel-leve space-y-2 p-3 text-sm">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-semibold">
                    {i + 1}. {label[r.track_id]}
                  </span>
                  {r.kind === "generic" && <span className="etiqueta">só quando nenhuma outra decide</span>}
                </div>
                <Pattern label={`Expressão da ${name}`} value={r.pattern} onChange={(pattern) => change(edit.editRule(draft, i, { pattern }))} />
                <div className="flex flex-wrap items-center gap-2">
                  <label className="flex min-h-10 items-center gap-2">
                    <input type="checkbox" checked={r.exclusive} onChange={(e) => change(edit.editRule(draft, i, { exclusive: e.target.checked }))} />
                    Exclui as outras áreas
                  </label>
                  <button type="button" className="botao text-xs" aria-label={`Subir a ${name}`} disabled={!sameKind(i - 1)} onClick={() => change(edit.moveRule(draft, i, -1))}>
                    ↑ Subir
                  </button>
                  <button type="button" className="botao text-xs" aria-label={`Descer a ${name}`} disabled={!sameKind(i + 1)} onClick={() => change(edit.moveRule(draft, i, 1))}>
                    ↓ Descer
                  </button>
                  <button type="button" className="botao botao-perigo text-xs" aria-label={`Remover a ${name}`} onClick={() => change(edit.removeRule(draft, i))}>
                    Remover
                  </button>
                </div>
              </li>
            );
          })}
        </ol>
      </section>

      <section className="space-y-3">
        <h2 className="m-0 text-xl font-semibold">Áreas</h2>
        {draft.tracks.map((t) => (
          <TrackCard key={t.id} track={t} draft={draft} label={label} change={change} />
        ))}
        <NewTrack onAdd={(name) => change(edit.addTrack(draft, name))} />
      </section>

      <section className="painel-leve space-y-3 p-4 text-sm">
        <h2 className="m-0 text-xl font-semibold">Ajustes gerais</h2>
        <Pattern
          label="Cargos de tecnologia (um título com um deles ignora as regras que excluem as outras áreas)"
          visible
          value={draft.tech_role_pattern}
          onChange={(tech_role_pattern) => change({ ...draft, tech_role_pattern })}
        />
        <label className="block">
          Pontos que uma vaga de área próxima perde (0 a 100)
          <input
            type="number"
            min={0}
            max={100}
            className="campo mt-1 max-w-32"
            value={draft.related_penalty}
            onChange={(e) => change({ ...draft, related_penalty: Math.min(100, Math.max(0, Math.trunc(Number(e.target.value)))) })}
          />
        </label>
      </section>
    </div>
  );
}

function Pattern({ label, value, onChange, visible = false }: { label: string; value: string; onChange: (value: string) => void; visible?: boolean }) {
  return (
    <label className="block min-w-0">
      <span className={visible ? "" : "sr-only"}>{label}</span>
      <textarea
        className="campo mt-1 break-all"
        spellCheck={false}
        rows={Math.max(2, Math.ceil(value.length / 40))}
        value={value}
        onChange={(e) => onChange(e.target.value)}
      />
    </label>
  );
}

function CheckResult({ check }: { check: TrackRulesCheck }) {
  const [all, setAll] = useState(false);
  const shown = all ? check.changes : check.changes.slice(0, FIRST);
  return (
    <div className="space-y-2 text-sm">
      {check.title_track !== null && (
        <Notice tone="info">
          O título testado vai para: <b>{check.title_track}</b>.
        </Notice>
      )}
      <Notice tone={check.changed ? "warning" : "success"}>
        {check.changed ? `${check.changed} das ${check.compared} vagas mais recentes mudariam de área.` : `Nenhuma das ${check.compared} vagas mais recentes muda de área.`}
      </Notice>
      {shown.length > 0 && (
        <ul className="m-0 list-none space-y-1 p-0">
          {shown.map((c, i) => (
            <li key={i} className="break-words">
              <b>{c.title}</b>
              {c.company && ` (${c.company})`}: {c.before} → {c.after}
            </li>
          ))}
        </ul>
      )}
      {shown.length < check.changes.length && (
        <button type="button" className="botao text-xs" onClick={() => setAll(true)}>
          Mostrar mais
        </button>
      )}
      {all && check.changes.length < check.changed && <p className="suave m-0">Mostrando as {check.changes.length} primeiras.</p>}
    </div>
  );
}

function TrackCard({ track, draft, label, change }: { track: Track; draft: TrackRulesDraft; label: Record<string, string>; change: Change }) {
  const others = draft.tracks.filter((t) => t.id !== track.id);
  const promotions = draft.promotions.map((p, at) => ({ ...p, at })).filter((p) => p.from_track_id === track.id);
  const count = draft.rules.filter((r) => r.track_id === track.id).length;
  return (
    <details className="painel-leve p-3 text-sm">
      <summary className="cursor-pointer text-base font-semibold">
        {track.label} <span className="etiqueta">{count === 1 ? "1 regra" : `${count} regras`}</span>
      </summary>
      <div className="mt-3 space-y-4">
        <div className="flex flex-wrap items-end gap-3">
          <label className="min-w-0 flex-[1_1_14rem]">
            Nome da área
            <input className="campo mt-1" value={track.label} maxLength={80} onChange={(e) => change(edit.renameTrack(draft, track.id, e.target.value))} />
          </label>
          <button type="button" className="botao" onClick={() => change(edit.addRule(draft, track.id))}>
            Adicionar regra
          </button>
          {track.is_fallback ? (
            <span className="etiqueta">recebe as vagas sem regra</span>
          ) : (
            <ConfirmButton
              label="Remover área"
              title={`Remover ${track.label}?`}
              message="As regras e as ligações dela saem junto. Nada muda para valer até você salvar."
              confirmLabel="Remover"
              className="botao botao-perigo"
              danger
              onConfirm={() => change(edit.removeTrack(draft, track.id))}
            />
          )}
        </div>
        <fieldset className="m-0 min-w-0 border-0 p-0">
          <legend className="mb-2 p-0">
            Quem procura outra área também recebe estas vagas? Clique para alternar: <b>atende</b> (conta como a área procurada) ou <b>próxima</b> (aparece, com menos pontos).
          </legend>
          <div className="flex flex-wrap gap-2">
            {others.map((o) => {
              const closeness = edit.closenessOf(draft, track.id, o.id);
              return (
                <button
                  key={o.id}
                  type="button"
                  className={`pilula whitespace-normal text-left ${closeness ? "pilula-ativa" : ""}`}
                  aria-label={`${o.label}: ${CLOSENESS[closeness ?? "none"]}`}
                  onClick={() => change(edit.cycleNeighbor(draft, track.id, o.id))}
                >
                  {o.label}
                  {closeness && `: ${CLOSENESS[closeness]}`}
                </button>
              );
            })}
          </div>
        </fieldset>
        <div className="space-y-2">
          <p className="m-0">Quando o título também combina com outra expressão, a vaga passa para:</p>
          {promotions.map((p) => {
            const name = `troca de ${track.label} para ${label[p.to_track_id]}`;
            return (
              <div key={p.to_track_id} className="space-y-2">
                <b>{label[p.to_track_id]}</b>
                <Pattern label={`Expressão da ${name}`} value={p.pattern} onChange={(pattern) => change(edit.editPromotion(draft, p.at, pattern))} />
                <button type="button" className="botao botao-perigo text-xs" aria-label={`Remover a ${name}`} onClick={() => change(edit.removePromotion(draft, p.at))}>
                  Remover
                </button>
              </div>
            );
          })}
          <div className="flex flex-wrap gap-2">
            {others
              .filter((o) => !promotions.some((p) => p.to_track_id === o.id))
              .map((o) => (
                <button key={o.id} type="button" className="pilula whitespace-normal text-left" aria-label={`Passar de ${track.label} para ${o.label}`} onClick={() => change(edit.addPromotion(draft, track.id, o.id))}>
                  + {o.label}
                </button>
              ))}
          </div>
        </div>
      </div>
    </details>
  );
}

function NewTrack({ onAdd }: { onAdd: (name: string) => void }) {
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
