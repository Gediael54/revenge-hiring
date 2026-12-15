import Notice from "@/components/Notice";
import FormLogin from "@/components/FormLogin";
import { entrarComGoogle } from "@/app/acoes";
import { CenaLogin } from "@/components/Floresta";

const ERROS: Record<string, string> = {
  convite: "Esse e-mail ainda não foi convidado. Peça para quem administra o Revenge Hiring.",
  link: "O link de acesso expirou ou já foi usado. Peça um novo.",
  google: "Não foi possível entrar com o Google agora. Tente de novo ou use o link por e-mail.",
};

export default async function Login({ searchParams }: { searchParams: Promise<{ erro?: string }> }) {
  const { erro } = await searchParams;
  // o botão só aparece depois de configurar o Google no Supabase (issue #3)
  const google = process.env.NEXT_PUBLIC_LOGIN_GOOGLE === "1";
  return (
    <div className="flex min-h-screen flex-col md:flex-row">
      {/* título em cima, cena embaixo: a cena só ocupa o espaço que sobra e nunca fica atrás do texto */}
      <div className="flex min-h-[260px] flex-col overflow-hidden md:min-h-[560px] md:flex-1" style={{ background: "#1d3b3a" }}>
        <div className="px-6 pt-6 md:px-10 md:pt-10" style={{ color: "#f2f0e4" }}>
          <p className="m-0 text-[13px] font-semibold tracking-[0.18em]" style={{ color: "var(--sol)" }}>
            REVENGE HIRING
          </p>
          <p className="mt-2.5 max-w-sm text-[26px] font-extrabold md:text-[34px] leading-tight" style={{ fontFamily: "var(--fonte-titulo)" }}>
            A floresta trabalha enquanto você dorme.
          </p>
        </div>
        <div className="relative min-h-0 flex-1" data-decoracao>
          <CenaLogin />
        </div>
      </div>
      <div className="flex flex-1 items-center justify-center px-6 py-12">
        <div className="flex w-full max-w-sm flex-col gap-4">
          <h1 className="titulo-pagina text-[34px]">Entrar</h1>
          <p className="suave m-0 leading-relaxed">
            Mandamos um link de acesso para o seu e-mail. Sem senha, sem cadastro aberto: só quem foi convidado entra.
          </p>
          {erro && ERROS[erro] && <Notice tone="error">{ERROS[erro]}</Notice>}
          {google && (
            <form action={entrarComGoogle}>
              <button className="botao min-h-12 w-full justify-center bg-white text-base font-semibold">
                <svg width="18" height="18" viewBox="0 0 48 48" aria-hidden="true">
                  <path fill="#EA4335" d="M24 9.5c3.5 0 6.6 1.2 9 3.6l6.7-6.7C35.6 2.4 30.2 0 24 0 14.6 0 6.6 5.4 2.6 13.3l7.8 6C12.3 13.6 17.7 9.5 24 9.5z" />
                  <path fill="#4285F4" d="M46.5 24.5c0-1.6-.1-3.1-.4-4.5H24v9h12.7c-.6 3-2.3 5.5-4.8 7.2l7.5 5.8c4.4-4 7.1-10 7.1-17.5z" />
                  <path fill="#FBBC05" d="M10.4 28.7c-.5-1.4-.8-3-.8-4.7s.3-3.2.8-4.7l-7.8-6C.9 16.6 0 20.2 0 24s.9 7.4 2.6 10.7l7.8-6z" />
                  <path fill="#34A853" d="M24 48c6.5 0 11.9-2.1 15.9-5.8l-7.5-5.8c-2.1 1.4-4.8 2.3-8.4 2.3-6.3 0-11.7-4.1-13.6-9.8l-7.8 6C6.6 42.6 14.6 48 24 48z" />
                </svg>
                Entrar com Google
              </button>
            </form>
          )}
          {google && <p className="suave m-0 text-center text-xs">ou receba um link por e-mail</p>}
          <FormLogin />
          <p className="suave m-0 text-[13px]">Ainda não foi convidado? Peça para quem administra o Revenge Hiring.</p>
        </div>
      </div>
    </div>
  );
}
