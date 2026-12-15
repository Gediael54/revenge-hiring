"use client";

import { useEffect, useState } from "react";
import { usePathname } from "next/navigation";
import { sair } from "@/app/acoes";
import { Folha, SidebarForest } from "@/components/Floresta";
import Menu from "@/components/Menu";

/**
 * Sidebar with the menu, the forest and the account. From 768 px up it is a fixed column; below that it becomes
 * a top bar with a "Menu" button that slides the same sidebar in as a drawer.
 */
export default function BarraLateral({ email }: { email: string }) {
  const [aberta, setAberta] = useState(false);
  const caminho = usePathname();
  useEffect(() => setAberta(false), [caminho]);
  useEffect(() => {
    if (!aberta) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setAberta(false);
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [aberta]);

  const marca = (
    <span className="flex items-center gap-2.5 text-[19px] font-extrabold" style={{ fontFamily: "var(--fonte-titulo)" }}>
      <Folha /> Revenge Hiring
    </span>
  );

  return (
    <>
      {/* top bar, phones and small tablets only */}
      <header className="barra-lateral sticky top-0 z-30 flex items-center justify-between px-4 py-2.5 md:hidden">
        {marca}
        <button
          type="button"
          className="botao-menu"
          aria-expanded={aberta}
          aria-controls="barra-lateral"
          onClick={() => setAberta(true)}
        >
          ☰ Menu
        </button>
      </header>
      {aberta && <div className="fixed inset-0 z-40 bg-black/50 md:hidden" onClick={() => setAberta(false)} aria-hidden="true" />}

      <aside
        id="barra-lateral"
        className={`barra-lateral fixed inset-y-0 left-0 z-50 flex h-dvh w-[240px] flex-col overflow-y-auto transition-transform duration-200 md:sticky md:top-0 md:z-auto md:w-auto md:translate-x-0 ${
          aberta ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex items-center justify-between px-4 pb-4 pt-5">
          {marca}
          <button type="button" className="botao-menu md:hidden" aria-label="Fechar menu" onClick={() => setAberta(false)}>
            ✕
          </button>
        </div>
        {/* trail signpost: a wooden pole with the menu as signs */}
        <nav className="trilha relative z-10 flex flex-col gap-2.5 py-2 pl-3 pr-4" aria-label="Menu principal">
          <Menu />
        </nav>
        {/* the jobs page puts its filters here (portal from ListaVagas), so the page has one column of controls */}
        <div id="filtros-lateral" className="relative z-10 empty:hidden" />
        {/* the forest only fills the gap between the menu and the account, never behind text */}
        <div className="relative min-h-[24px] flex-1" data-decoracao>
          <SidebarForest />
        </div>
        <div className="rodape-lateral">
          {/* account on a light card: readable whatever the forest behind it */}
          <div className="conta" title={email}>
            <span className="conta-inicial" aria-hidden="true">
              {(email[0] ?? "?").toUpperCase()}
            </span>
            <span className="min-w-0">
              <span className="block text-[10px] font-semibold uppercase tracking-wider opacity-70">Conectado como</span>
              <span className="block truncate text-[13px] font-semibold">{email}</span>
            </span>
          </div>
          <form action={sair}>
            <button className="sair w-full">Sair</button>
          </form>
        </div>
      </aside>
    </>
  );
}
