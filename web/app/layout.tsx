import type { Metadata } from "next";
import { Fraunces, Inter } from "next/font/google";
import Link from "next/link";
import "./globals.css";
import { supabaseServidor } from "@/lib/supabase/server";
import { sair } from "./acoes";

export const metadata: Metadata = { title: "Revenge Hiring", description: "Busca diária de vagas com currículo por vaga" };

const titulo = Fraunces({ subsets: ["latin"], variable: "--fonte-titulo", weight: ["600"] });
const texto = Inter({ subsets: ["latin"], variable: "--fonte-texto" });

function Folha() {
  return (
    <svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true" fill="none">
      <path d="M20 4C11 4 5 9 5 16c0 1.4.3 2.7.9 3.9C8 14 12 10.5 17 8.5c-4 2.6-7.4 6.4-9.3 11.1 1 .3 2 .4 3 .4 7 0 9.3-7.2 9.3-16Z" fill="#7cc48f" />
    </svg>
  );
}

const MENU = [
  { href: "/", rotulo: "Vagas" },
  { href: "/adicionar", rotulo: "Adicionar vaga" },
  { href: "/perfis", rotulo: "Perfis" },
  { href: "/sites", rotulo: "Sites de carreira" },
];

export default async function Layout({ children }: { children: React.ReactNode }) {
  const supabase = await supabaseServidor();
  const {
    data: { user },
  } = await supabase.auth.getUser();
  return (
    <html lang="pt-BR" className={`${titulo.variable} ${texto.variable}`}>
      <body>
        {user && (
          <header className="cabecalho">
            <nav className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-5 gap-y-2 px-4 py-3 text-sm">
              <span className="flex items-center gap-2 text-base font-semibold" style={{ fontFamily: "var(--fonte-titulo)" }}>
                <Folha /> Revenge Hiring
              </span>
              {MENU.map((m) => (
                <Link key={m.href} href={m.href} className="hover:underline">
                  {m.rotulo}
                </Link>
              ))}
              <form action={sair} className="ml-auto flex items-center gap-3">
                <span className="hidden opacity-75 sm:inline">{user.email}</span>
                <button className="botao">Sair</button>
              </form>
            </nav>
          </header>
        )}
        <main className="mx-auto max-w-6xl px-4 py-6">{children}</main>
      </body>
    </html>
  );
}
