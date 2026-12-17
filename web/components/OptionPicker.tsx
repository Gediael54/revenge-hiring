"use client";

import { useId, useState } from "react";

export type Option = { value: string; label: string; count?: number };

export const SHOWN = 6;

/**
 * The one list-of-options control of the site (docs/ui-rules.md, rule 10): title, how many are marked, a search
 * field, a drawn check mark, the count per option, the marked ones first, the first 6 and "Mostrar mais" (never
 * an inner scrollbar), and a footer with "Limpar" and "Ver N vagas" (or the given label). It only draws the list: the filter pill's
 * popover, the phone's bottom sheet and the "Todos os filtros" panel all hold this same component.
 */
export default function OptionPicker({
  title,
  options,
  selected,
  onToggle,
  onClear,
  onDone,
  resultCount = 0,
  doneLabel,
  single = false,
  note,
  extra,
  onClose,
  heading = "h2",
}: {
  title: string;
  options: Option[];
  selected: string[];
  onToggle: (value: string) => void;
  /** "Limpar"; left out where a choice is always needed (the carousel design) */
  onClear?: () => void;
  /** "Ver N vagas": closes whatever holds the list */
  onDone: () => void;
  resultCount?: number;
  /** the footer button's text when the list does not filter jobs ("Usar este design") */
  doneLabel?: string;
  /** one choice only (radio): "Publicada", "Ordenar" */
  single?: boolean;
  /** a short line above the options ("A vaga precisa pedir todas as marcadas.") */
  note?: string;
  /** extra controls above the options (companies: keep or hide the marked) */
  extra?: React.ReactNode;
  /** shows ✕ in the header */
  onClose?: () => void;
  heading?: "h2" | "h3";
}) {
  const id = useId();
  const [query, setQuery] = useState("");
  const [more, setMore] = useState(false);
  const Heading = heading;
  const q = query.trim().toLowerCase();
  const isOn = (o: Option) => selected.includes(o.value);
  // the options marked when the picker opened come first; marking or unmarking while it is open moves nothing, so
  // the option just clicked stays under the pointer (the order is taken again the next time it opens)
  const [markedAtOpen] = useState(() => new Set(selected));
  const first = (o: Option) => markedAtOpen.has(o.value);
  const ordered = [...options.filter(first), ...options.filter((o) => !first(o))];
  // the marked always show, whatever the search
  const found = ordered.filter((o) => isOn(o) || o.label.toLowerCase().includes(q));
  const shown = more ? found : found.slice(0, SHOWN);
  const hidden = found.length - shown.length;
  const marked = single ? 0 : selected.length;

  return (
    <div className="option-picker" role="group" aria-labelledby={`${id}-t`}>
      <div className="option-picker-head">
        <Heading id={`${id}-t`} className="option-picker-title">
          {title}
        </Heading>
        {!single && (
          <span className="suave text-[13px]">
            {marked} {marked === 1 ? "marcada" : "marcadas"}
          </span>
        )}
        {onClose && (
          <button type="button" className="botao-icone" aria-label={`Fechar ${title}`} onClick={onClose}>
            ✕
          </button>
        )}
      </div>
      {options.length > SHOWN && (
        <label className="campo-busca">
          <svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true">
            <circle cx="11" cy="11" r="7" fill="none" stroke="currentColor" strokeWidth="2.6" />
            <path d="M16.5 16.5L21 21" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" />
          </svg>
          <span className="sr-only">Procurar em {title}</span>
          <input type="search" placeholder="Procurar…" value={query} onChange={(e) => setQuery(e.target.value)} />
        </label>
      )}
      {note && <p className="suave m-0 text-[13px]">{note}</p>}
      {extra}
      <div className="flex flex-col gap-1">
        {shown.map((o) => (
          <label key={o.value} className={`opcao ${isOn(o) ? "opcao-marcada" : ""} ${o.count === 0 && !isOn(o) ? "opcao-vazia" : ""}`}>
            <input
              type={single ? "radio" : "checkbox"}
              name={single ? id : undefined}
              className="sr-only"
              checked={isOn(o)}
              onChange={() => onToggle(o.value)}
            />
            <span className={`marca-opcao ${single ? "marca-redonda" : ""}`} aria-hidden="true">
              <svg width="14" height="14" viewBox="0 0 16 16">
                <path d="M3 8.5l3.2 3L13 4.5" fill="none" stroke="currentColor" strokeWidth="2.8" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            </span>
            <span className="min-w-0 flex-1 break-words">{o.label}</span>
            {o.count !== undefined && <span className="contador">{o.count}</span>}
          </label>
        ))}
        {found.length === 0 && <p className="suave m-1 text-sm">Nenhuma opção com “{query.trim()}”.</p>}
        {found.length > SHOWN && (
          <button type="button" className="botao-mais" aria-expanded={more} onClick={() => setMore((m) => !m)}>
            {more ? "Mostrar menos" : `Mostrar mais ${hidden}`}
          </button>
        )}
      </div>
      <div className="option-picker-foot">
        {onClear && (
          <button type="button" className="botao-perigo-texto" onClick={onClear}>
            Limpar
          </button>
        )}
        <button type="button" className="botao botao-primario ml-auto" onClick={onDone}>
          {doneLabel ?? `Ver ${resultCount} ${resultCount === 1 ? "vaga" : "vagas"}`}
        </button>
      </div>
    </div>
  );
}
