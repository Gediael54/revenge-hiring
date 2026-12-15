import type { Metadata } from "next";
import { Fraunces, Inter } from "next/font/google";
import "./globals.css";
import { CopaCabecalho, Folha } from "@/components/Floresta";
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
        {user && (
          <header className="cabecalho">
            <CopaCabecalho />
            <nav className="relative mx-auto flex max-w-6xl flex-wrap items-center gap-x-7 gap-y-2 px-8 pb-9 pt-5 text-[15px]">
              <span className="flex items-center gap-2.5 text-[22px] font-extrabold" style={{ fontFamily: "var(--fonte-titulo)" }}>
                <Folha /> Revenge Hiring
              </span>
              <Menu />
              <form action={sair} className="ml-auto flex items-center gap-3 text-sm">
                <span className="opacity-75">{user.email}</span>
                <button className="botao">Sair</button>
              </form>
            </nav>
          </header>
        )}
        <main className={user ? "mx-auto max-w-6xl px-8 py-8" : ""}>{children}</main>
      </body>
    </html>
  );
}
