import FormLogin from "@/components/FormLogin";

export default function Login() {
  return (
    <div className="mx-auto mt-16 max-w-sm">
      <p className="mb-2 text-sm tracking-wide" style={{ color: "var(--rio)" }}>REVENGE HIRING</p>
      <h1 className="mb-1 text-3xl font-semibold">Entrar</h1>
      <p className="suave mb-6 text-sm">Enviamos um link de acesso para o seu e-mail. Sem senha.</p>
      <FormLogin />
    </div>
  );
}
