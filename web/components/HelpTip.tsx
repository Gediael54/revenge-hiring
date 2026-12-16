"use client";

import { useEffect, useId, useRef, useState } from "react";

/**
 * Standard way to explain things on the site: a small ⓘ button that opens a card in the flow, right after it,
 * pushing what is below (docs/ui-rules.md, rule 5): it never floats over other text. Put it in a row that wraps
 * (`flex flex-wrap`): the card takes the whole next line. Closes on the button, Escape or a click outside.
 */
export default function HelpTip({ label, children }: { label: string; children: React.ReactNode }) {
  const [open, setOpen] = useState(false);
  const id = useId();
  const button = useRef<HTMLButtonElement>(null);
  const card = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    if (!open) return;
    const onClick = (e: MouseEvent) => {
      const t = e.target as Node;
      if (!button.current?.contains(t) && !card.current?.contains(t)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", onClick);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onClick);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  return (
    <>
      <button
        ref={button}
        type="button"
        aria-label={`Ajuda: ${label}`}
        aria-expanded={open}
        aria-controls={id}
        onClick={() => setOpen((x) => !x)}
        className={`ajuda-botao ${open ? "ajuda-aberta" : ""}`}
      >
        i
      </button>
      {open && (
        <span ref={card} id={id} role="note" aria-label={label} className="ajuda-cartao">
          <span className="mb-1 block font-semibold">{label}</span>
          {children}
        </span>
      )}
    </>
  );
}
