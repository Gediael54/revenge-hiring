import type { Metadata } from "next";
import { Fraunces, Inter } from "next/font/google";
import "./globals.css";
import { Folha, SidebarForest } from "@/components/Floresta";
import Menu from "@/components/Menu";
import { supabaseServidor } from "@/lib/supabase/server";
import { sair } from "./acoes";

export const metadata: Metadata = { title: "Revenge Hiring", description: "Busca diária de vagas com currículo por vaga" };

const titulo = Fraunces({ subsets: ["latin"], variable: "--fonte-titulo", weight: ["600", "800"] });
const texto = Inter({ subsets: ["latin"], variable: "--fonte-texto" });

export default async function Layout({ children }: { children: React.ReactNode }) {
  const supabase = await supabaseServidor();
  const { data } = await supabase.auth.getClaims();
  const user = data?.claims ? { email: String(data.claims.email ?? "") } : null;
  return (
    <html lang="pt-BR" className={`${titulo.variable} ${texto.variable}`}>
      <body>
        {user ? (
          <div className="grid min-h-screen grid-cols-[208px_minmax(0,1fr)]">
            {/* barra lateral fixa: marca, menu e conta; a copa com flores fica no pé */}
            {/* barra lateral: marca e menu no alto, a floresta só no vão entre o menu e a conta (nunca atrás do texto) */}
            <aside className="barra-lateral sticky top-0 flex h-screen flex-col overflow-hidden">
              <div className="flex items-center gap-2.5 px-4 pb-4 pt-5 text-[19px] font-extrabold" style={{ fontFamily: "var(--fonte-titulo)" }}>
                <Folha /> Revenge Hiring
              </div>
              {/* trail signpost: a wooden pole with the menu as signs */}
              <nav className="trilha relative z-10 flex flex-col gap-2.5 py-2 pl-3 pr-4" aria-label="Menu principal">
                <Menu />
              </nav>
              <div className="relative min-h-0 flex-1" data-decoracao>
                <SidebarForest />
              </div>
              <div className="rodape-lateral">
                <div className="truncate px-4 pb-1.5 pt-2 text-[11px] opacity-80" title={user.email}>
                  {user.email}
                </div>
                <form action={sair}>
                  <button className="sair w-full">Sair</button>
                </form>
              </div>
            </aside>
            <main className="min-w-0 px-6 py-5">{children}</main>
          </div>
        ) : (
          <main>{children}</main>
        )}
      </body>
    </html>
  );
}
