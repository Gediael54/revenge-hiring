"use client";

import { useEffect, useId, useRef, useState } from "react";

/**
 * Standard way to explain things on the site: a small ⓘ button that opens a floating card on top of the
 * content (it never pushes the layout). Closes on outside click or Escape.
 */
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

  useEffect(() => {
    if (!open) return;
    const onClick = (e: MouseEvent) => {
      if (box.current && !box.current.contains(e.target as Node)) setOpen(false);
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
      {open && (
        <span
          id={id}
          role="dialog"
          aria-label={label}
          className={`painel absolute top-7 z-50 block w-80 p-3 text-left text-sm font-normal normal-case leading-relaxed tracking-normal ${
            align === "right" ? "right-0" : "left-0"
          }`}
          style={{ color: "var(--texto)" }}
        >
          <span className="mb-1 block font-semibold">{label}</span>
          {children}
        </span>
      )}
    </span>
  );
}
