import { NextResponse, type NextRequest } from "next/server";
import { supabaseServidor } from "@/lib/supabase/server";

/** Volta do link mágico: troca o código pela sessão e entra no site. */
export async function GET(req: NextRequest) {
  const codigo = req.nextUrl.searchParams.get("code");
  if (codigo) {
    const supabase = await supabaseServidor();
    const { error } = await supabase.auth.exchangeCodeForSession(codigo);
    if (!error) return NextResponse.redirect(new URL("/", req.url));
  }
  return NextResponse.redirect(new URL("/login?erro=link", req.url));
}
