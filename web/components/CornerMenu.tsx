"use client";

import { useEffect, useState } from "react";
import { usePathname } from "next/navigation";
import AccountRow from "@/components/AccountRow";
import { Folha } from "@/components/Floresta";
import Menu from "@/components/Menu";

/**
 * The menu square at the top-left corner (docs/ui-rules.md, rule 2): the brand, the trail signposts and the
 * account. The page flows beside and under it at full width. On phones it is the top bar; "Menu" opens the
 * signposts and the account right under it, in the flow (nothing on top of the page).
 */
export default function CornerMenu({ email, profileHref }: { email: string; profileHref: string }) {
  const [open, setOpen] = useState(false);
  const path = usePathname();
  useEffect(() => setOpen(false), [path]);

  return (
    <nav className="canto" aria-label="Menu principal">
      <div className="canto-topo">
        <span className="marca">
          <Folha tamanho={24} /> Revenge Hiring
        </span>
        <button type="button" className="botao-menu md:hidden" aria-expanded={open} aria-controls="canto-menu" onClick={() => setOpen((o) => !o)}>
          {open ? "✕ Fechar" : "☰ Menu"}
        </button>
      </div>
      <div id="canto-menu" className={`canto-corpo ${open ? "" : "max-md:hidden"}`}>
        <div className="trilha">
          <Menu />
        </div>
        <AccountRow email={email} profileHref={profileHref} />
      </div>
    </nav>
  );
}
