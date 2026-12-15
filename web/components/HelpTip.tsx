"use client";

import { useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";

/**
 * Standard way to explain things on the site: a small ⓘ button that opens a floating card on top of the
 * content (it never pushes the layout). Closes on outside click or Escape.
 * The card is rendered in <body> with fixed position, so no sticky panel, animated card or overflow can cover
 * or clip it.
 */
const WIDTH = 320;
export default function HelpTip({
  label,
  children,
  align = "left",
}: {
  label: string;
  children: React.ReactNode;
  align?: "left" | "right";
}) {
  const [open, setOpen] = useState(false);
  const id = useId();
  const box = useRef<HTMLSpanElement>(null);
  const card = useRef<HTMLSpanElement>(null);
  const [pos, setPos] = useState<{ top: number; left: number } | null>(null);

  useLayoutEffect(() => {
    if (!open) return setPos(null);
    const place = () => {
      const r = box.current!.getBoundingClientRect();
      const width = Math.min(WIDTH, window.innerWidth - 16);
      const wanted = align === "right" ? r.right - width : r.left;
      setPos({ top: r.bottom + 8, left: Math.max(8, Math.min(wanted, window.innerWidth - width - 8)) });
    };
    place();
    window.addEventListener("resize", place);
    window.addEventListener("scroll", place, true);
    return () => {
      window.removeEventListener("resize", place);
      window.removeEventListener("scroll", place, true);
    };
  }, [open, align]);

  useEffect(() => {
    if (!open) return;
    const onClick = (e: MouseEvent) => {
      const t = e.target as Node;
      if (!box.current?.contains(t) && !card.current?.contains(t)) setOpen(false);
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
    <span ref={box} className="relative inline-flex align-middle">
      <button
        type="button"
        aria-label={`Ajuda: ${label}`}
        aria-expanded={open}
        aria-controls={id}
        onClick={() => setOpen((x) => !x)}
        className="inline-flex h-5 w-5 items-center justify-center rounded-full border-2 text-[11px] font-bold leading-none"
        style={{ borderColor: "var(--destaque)", color: "var(--destaque)", background: open ? "var(--musgo-claro)" : "#fff" }}
      >
        i
      </button>
      {open &&
        pos &&
        createPortal(
          <span
            ref={card}
            id={id}
            role="dialog"
            aria-label={label}
            className="painel fixed z-[1000] block p-3 text-left text-sm font-normal normal-case leading-relaxed tracking-normal"
            style={{ color: "var(--texto)", top: pos.top, left: pos.left, width: Math.min(WIDTH, window.innerWidth - 16) }}
          >
            <span className="mb-1 block font-semibold">{label}</span>
            {children}
          </span>,
          document.body,
        )}
    </span>
  );
}
