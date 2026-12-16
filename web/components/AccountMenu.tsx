"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useId, useRef, useState } from "react";
import { sair } from "@/app/acoes";

/**
 * The signed-in account as a round profile icon. Clicking it opens a small menu with the e-mail, "Meu perfil"
 * (the account's own profile) and "Sair". Closes on Escape, on a click outside and on navigation.
 * `opensUp` for the sidebar footer, where there is no room below.
 */
export default function AccountMenu({ email, profileHref, opensUp = false }: { email: string; profileHref: string; opensUp?: boolean }) {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  const menuId = useId();
  const path = usePathname();
  useEffect(() => setOpen(false), [path]);
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    const onClick = (e: MouseEvent) => box.current && !box.current.contains(e.target as Node) && setOpen(false);
    document.addEventListener("keydown", onKey);
    document.addEventListener("mousedown", onClick);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.removeEventListener("mousedown", onClick);
    };
  }, [open]);

  return (
    <div ref={box} className="relative">
      <button
        type="button"
        className="account-button"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={menuId}
        aria-label={`Conta: ${email}`}
        title={email}
        onClick={() => setOpen((o) => !o)}
      >
        <span className="account-initial" aria-hidden="true">
          {(email[0] ?? "?").toUpperCase()}
        </span>
      </button>
      {open && (
        <div id={menuId} role="menu" className={`account-menu ${opensUp ? "bottom-full mb-2" : "top-full mt-2"} left-0`}>
          <p className="truncate px-3 pb-2 pt-1 text-[12px] opacity-70">{email}</p>
          <Link role="menuitem" href={profileHref} className="account-item">
            Meu perfil
          </Link>
          <form action={sair}>
            <button role="menuitem" className="account-item account-sign-out">
              Sair
            </button>
          </form>
        </div>
      )}
    </div>
  );
}
