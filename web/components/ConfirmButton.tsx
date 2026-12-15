"use client";

import { useEffect, useRef } from "react";

/** A button that asks for confirmation in a styled dialog (instead of the browser's confirm()). */
export default function ConfirmButton({
  label,
  title,
  message,
  confirmLabel,
  onConfirm,
  className = "botao",
  disabled,
  danger = false,
}: {
  label: React.ReactNode;
  title: string;
  message: React.ReactNode;
  confirmLabel: string;
  onConfirm: () => void;
  className?: string;
  disabled?: boolean;
  danger?: boolean;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = dialog.current;
    const close = (e: MouseEvent) => {
      if (e.target === d) d?.close(); // click on the backdrop
    };
    d?.addEventListener("click", close);
    return () => d?.removeEventListener("click", close);
  }, []);

  return (
    <>
      <button type="button" className={className} disabled={disabled} onClick={() => dialog.current?.showModal()}>
        {label}
      </button>
      <dialog ref={dialog} className="dialogo painel p-0" aria-label={title}>
        <div className="space-y-3 p-5">
          <h2 className="m-0 text-xl font-semibold">{title}</h2>
          <div className="text-sm leading-relaxed">{message}</div>
          <div className="flex justify-end gap-2 pt-1">
            <button type="button" className="botao" onClick={() => dialog.current?.close()}>
              Cancelar
            </button>
            <button
              type="button"
              className={danger ? "botao botao-primario" : "botao botao-primario"}
              style={danger ? { background: "var(--perigo)", borderColor: "var(--borda)" } : undefined}
              onClick={() => {
                dialog.current?.close();
                onConfirm();
              }}
            >
              {confirmLabel}
            </button>
          </div>
        </div>
      </dialog>
    </>
  );
}
