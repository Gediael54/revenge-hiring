import Link from "next/link";
import { sair } from "@/app/acoes";

/** The signed-in account at the foot of the menu square: round avatar, "Meu perfil" and "Sair", always in view. */
export default function AccountRow({ email, profileHref }: { email: string; profileHref: string }) {
  return (
    <div className="conta">
      <span className="account-initial" title={email} aria-hidden="true">
        {(email[0] ?? "?").toUpperCase()}
      </span>
      <span className="sr-only">Conta: {email}</span>
      <Link href={profileHref} className="conta-link">
        Meu perfil
      </Link>
      <form action={sair}>
        <button className="conta-link conta-sair">Sair</button>
      </form>
    </div>
  );
}
