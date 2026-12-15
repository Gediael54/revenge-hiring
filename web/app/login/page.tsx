import FormLogin from "@/components/FormLogin";
import { CenaLogin } from "@/components/Floresta";

export default function Login() {
  return (
    <div className="flex min-h-screen">
      <div className="relative flex-1 overflow-hidden" style={{ background: "#163b2b", minHeight: 560 }}>
        <CenaLogin />
        <div className="absolute inset-x-10 top-10" style={{ color: "#f2f0e4" }}>
          <p className="m-0 text-[13px] font-semibold tracking-[0.18em]" style={{ color: "var(--sol)" }}>
            REVENGE HIRING
          </p>
          <p className="mt-2.5 max-w-sm text-[34px] font-extrabold leading-tight" style={{ fontFamily: "var(--fonte-titulo)" }}>
            A floresta trabalha enquanto você dorme.
          </p>
        </div>
      </div>
      <div className="flex flex-1 items-center justify-center px-6 py-12">
        <div className="flex w-full max-w-sm flex-col gap-4">
          <h1 className="titulo-pagina text-[44px]">Entrar</h1>
          <p className="suave m-0 leading-relaxed">
            Mandamos um link de acesso para o seu e-mail. Sem senha, sem cadastro aberto: só quem foi convidado entra.
          </p>
          <FormLogin />
          <p className="suave m-0 text-[13px]">Ainda não foi convidado? Peça para quem administra o Revenge Hiring.</p>
        </div>
      </div>
    </div>
  );
}
