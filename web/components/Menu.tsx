"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

export const MENU = [
  { href: "/", rotulo: "Vagas" },
  { href: "/perfis", rotulo: "Perfis" },
  { href: "/publicacoes", rotulo: "Publicações do LinkedIn" },
  { href: "/sites", rotulo: "Sites de carreira" },
];

/** A vaga aberta (/vagas/123) conta como "Vagas"; o resto pelo começo do caminho. */
export function ativo(caminho: string, href: string): boolean {
  if (href === "/") return caminho === "/" || caminho.startsWith("/vagas");
  return caminho === href || caminho.startsWith(`${href}/`);
}

export default function Menu() {
  const caminho = usePathname();
  return (
    <>
      {MENU.map((m) => (
        <Link key={m.href} href={m.href} className={`placa ${ativo(caminho, m.href) ? "ativo" : ""}`} aria-current={ativo(caminho, m.href) ? "page" : undefined}>
          {m.rotulo}
        </Link>
      ))}
    </>
  );
}
