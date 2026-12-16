import type { Metadata } from "next";
import { Fraunces, Inter } from "next/font/google";
import "./globals.css";
import BarraLateral from "@/components/BarraLateral";
import { supabaseServidor } from "@/lib/supabase/server";

export const metadata: Metadata = { title: "Revenge Hiring", description: "Busca diária de vagas com currículo por vaga" };

const titulo = Fraunces({ subsets: ["latin"], variable: "--fonte-titulo", weight: ["600", "800"] });
const texto = Inter({ subsets: ["latin"], variable: "--fonte-texto" });

export default async function Layout({ children }: { children: React.ReactNode }) {
  const supabase = await supabaseServidor();
  const { data } = await supabase.auth.getClaims();
  const user = data?.claims ? { id: String(data.claims.sub), email: String(data.claims.email ?? "") } : null;
  // the account's own profile, for "Meu perfil" in the account menu
  const { data: profile } = user
    ? await supabase.from("perfis").select("id").eq("dono", user.id).order("criado_em").limit(1).maybeSingle()
    : { data: null };
  return (
    <html lang="pt-BR" className={`${titulo.variable} ${texto.variable}`} data-commit={process.env.NEXT_PUBLIC_COMMIT}>
      <body>
        {user ? (
          <div className="min-h-screen md:grid md:grid-cols-[248px_minmax(0,1fr)]">
            <BarraLateral email={user.email} profileHref={profile ? `/perfis/${profile.id}` : "/perfis/novo"} />
            <main className="min-w-0 px-4 py-4 md:px-6 md:py-5">{children}</main>
          </div>
        ) : (
          <main>{children}</main>
        )}
      </body>
    </html>
  );
}
