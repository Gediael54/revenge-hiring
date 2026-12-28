import type { Metadata } from "next";
import localFont from "next/font/local";
import "./globals.css";
import CornerMenu from "@/components/CornerMenu";
import { supabaseServidor } from "@/lib/supabase/server";

export const metadata: Metadata = { title: "Revenge Hiring", description: "Busca diária de vagas com currículo por vaga" };

// Fraunces and Inter (SIL Open Font License), latin subset, kept in the repo: next/font/google downloads them at
// build time, and Google answers GitHub's runners with URLs Turbopack cannot read, which broke the build on main
const titulo = localFont({
  src: [
    { path: "./fonts/fraunces-600.woff2", weight: "600" },
    { path: "./fonts/fraunces-800.woff2", weight: "800" },
  ],
  variable: "--fonte-titulo",
  fallback: ["Georgia", "serif"],
});
const texto = localFont({
  src: "./fonts/inter-latin.woff2",
  weight: "100 900",
  variable: "--fonte-texto",
  fallback: ["ui-sans-serif", "system-ui", "sans-serif"],
});

export default async function Layout({ children }: { children: React.ReactNode }) {
  const supabase = await supabaseServidor();
  const { data } = await supabase.auth.getClaims();
  const user = data?.claims ? { email: String(data.claims.email ?? ""), admin: data.claims.app_metadata?.role === "admin" } : null;
  return (
    <html lang="pt-BR" className={`${titulo.variable} ${texto.variable}`} data-commit={process.env.NEXT_PUBLIC_COMMIT}>
      <body>
        {user ? (
          // the menu square floats at the top-left corner; the page's header flows beside it, the rest under it
          <div className="casca">
            <CornerMenu email={user.email} admin={user.admin} />
            <main className="pagina">{children}</main>
          </div>
        ) : (
          <main>{children}</main>
        )}
      </body>
    </html>
  );
}
