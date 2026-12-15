import type { Metadata } from "next";
import { Fraunces, Inter } from "next/font/google";
import "./globals.css";
import { Canteiro, Folha } from "@/components/Floresta";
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
            <aside className="barra-lateral sticky top-0 flex h-screen flex-col overflow-hidden">
              <div className="flex items-center gap-2.5 px-4 pb-5 pt-5 text-[19px] font-extrabold" style={{ fontFamily: "var(--fonte-titulo)" }}>
                <Folha /> Revenge Hiring
              </div>
              <nav className="flex flex-col gap-1 px-3 text-[15px]" aria-label="Menu principal">
                <Menu />
              </nav>
              <div className="mt-auto">
                <div className="px-5 pb-3 text-xs">
                  <div className="mb-2 truncate opacity-75" title={user.email}>
                    {user.email}
                  </div>
                  <form action={sair}>
                    <button className="botao w-full justify-center text-sm">Sair</button>
                  </form>
                </div>
                <div className="flex h-[150px] items-end overflow-hidden" aria-hidden="true">
                  <Canteiro />
                </div>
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
